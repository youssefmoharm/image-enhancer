import numpy as np
import pytest
from PIL import Image

from enhancer.processing import TECHNIQUES, apply, complement, edge_detection, histogram_equalization, median_denoise, salt_and_pepper, to_rgb


@pytest.fixture
def low_contrast():
    rng = np.random.default_rng(0)
    g = rng.integers(100, 140, (64, 64), dtype=np.uint8)
    return np.stack([g] * 3, -1)


@pytest.mark.parametrize("key", list(TECHNIQUES))
def test_every_technique_returns_rgb_uint8_same_shape(key, low_contrast):
    out = apply(key, low_contrast)
    assert out.shape == low_contrast.shape and out.dtype == np.uint8


def test_histogram_equalization_preserves_colour_order():
    # Regression: the original converted BGR->YUV->RGB, swapping red and blue.
    img = np.zeros((32, 32, 3), np.uint8)
    img[:, :, 0] = np.linspace(60, 120, 32, dtype=np.uint8)  # reddish gradient
    img[:, :, 2] = 10
    out = histogram_equalization(img)
    assert out[:, :, 0].mean() > out[:, :, 2].mean()


@pytest.mark.parametrize("key", ["histogram", "clahe"])
def test_contrast_methods_widen_range(key, low_contrast):
    assert np.ptp(apply(key, low_contrast)) > np.ptp(low_contrast)


def test_edges_on_square():
    img = np.zeros((50, 50, 3), np.uint8)
    img[15:35, 15:35] = 255
    e = edge_detection(img)[:, :, 0]
    assert e[25, 25] == 0 and e[2, 2] == 0 and e[15:35, 14:16].any()


def test_complement_keeps_colour():
    px = np.array([[[10, 200, 30]]], np.uint8)
    assert complement(px).tolist() == [[[245, 55, 225]]]


def test_median_removes_salt_and_pepper():
    clean = np.full((80, 80, 3), 120, np.uint8)
    noisy = salt_and_pepper(clean, seed=1)
    err = lambda a: np.abs(a.astype(int) - clean).mean()  # noqa: E731
    assert err(median_denoise(noisy)) < err(noisy) / 5


def test_rejects_wrong_input():
    with pytest.raises(ValueError):
        apply("sharpen", np.zeros((10, 10), np.uint8))
    with pytest.raises(KeyError):
        apply("magic", np.zeros((10, 10, 3), np.uint8))


@pytest.mark.parametrize("mode", ["L", "RGBA", "P", "I;16"])
def test_to_rgb_handles_modes(mode):
    img = Image.new(mode, (8, 8))
    assert to_rgb(img).shape == (8, 8, 3)
