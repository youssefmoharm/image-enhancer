"""Pure image-processing functions.

Every function takes and returns an RGB ``uint8`` array of shape (H, W, 3).
Keeping one colour order everywhere fixes the original app, which mixed BGR
and RGB and showed histogram-equalized images with red and blue swapped.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np


def _check(rgb: np.ndarray) -> np.ndarray:
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("Expected an RGB uint8 image with shape (H, W, 3)")
    return rgb


def histogram_equalization(rgb: np.ndarray) -> np.ndarray:
    """Equalize luminance (Y) only, so hues are preserved."""
    yuv = cv2.cvtColor(_check(rgb), cv2.COLOR_RGB2YUV)
    yuv[:, :, 0] = cv2.equalizeHist(yuv[:, :, 0])
    return cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB)


def clahe(rgb: np.ndarray, clip_limit: float = 2.0, tiles: int = 8) -> np.ndarray:
    """Contrast Limited Adaptive Histogram Equalization, standard for X-ray and MRI."""
    lab = cv2.cvtColor(_check(rgb), cv2.COLOR_RGB2LAB)
    eq = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tiles, tiles))
    lab[:, :, 0] = eq.apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)


def gaussian_blur(rgb: np.ndarray) -> np.ndarray:
    return cv2.GaussianBlur(_check(rgb), (5, 5), 0)


def sharpen(rgb: np.ndarray) -> np.ndarray:
    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
    return cv2.filter2D(_check(rgb), -1, kernel)


def edge_detection(rgb: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(_check(rgb), cv2.COLOR_RGB2GRAY)
    return cv2.cvtColor(cv2.Canny(gray, 100, 200), cv2.COLOR_GRAY2RGB)


def complement(rgb: np.ndarray) -> np.ndarray:
    """Invert intensities (keeps colour, unlike the original grayscale-only version)."""
    return cv2.bitwise_not(_check(rgb))


def salt_and_pepper(rgb: np.ndarray, amount: float = 0.05, seed: int | None = None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = _check(rgb).copy()
    mask = rng.random(rgb.shape[:2])
    out[mask < amount / 2] = 0
    out[mask > 1 - amount / 2] = 255
    return out


def median_denoise(rgb: np.ndarray) -> np.ndarray:
    """3x3 median filter: removes salt-and-pepper noise while keeping edges."""
    return cv2.medianBlur(_check(rgb), 3)


def nl_means_denoise(rgb: np.ndarray) -> np.ndarray:
    """Non-local means: removes Gaussian-like sensor noise."""
    return cv2.fastNlMeansDenoisingColored(_check(rgb), None, 10, 10, 7, 21)


@dataclass(frozen=True)
class Technique:
    key: str
    label: str
    description: str
    fn: Callable[[np.ndarray], np.ndarray]


TECHNIQUES: dict[str, Technique] = {
    t.key: t
    for t in [
        Technique("histogram", "Histogram equalization", "Spreads brightness across the full range to raise global contrast.", histogram_equalization),
        Technique("clahe", "CLAHE (adaptive contrast)", "Local contrast boost with a clip limit, so noise is not over-amplified.", clahe),
        Technique("gaussian", "Gaussian blur", "Smooths fine noise with a 5×5 Gaussian kernel.", gaussian_blur),
        Technique("sharpen", "Sharpening", "Emphasises edges and fine detail.", sharpen),
        Technique("edges", "Edge detection (Canny)", "Outlines structures and boundaries.", edge_detection),
        Technique("complement", "Complement (invert)", "Inverts intensities, a common way to read X-rays.", complement),
        Technique("noise", "Add salt-and-pepper noise", "Simulates impulse noise, to test the denoisers.", salt_and_pepper),
        Technique("median", "Median denoise", "Removes salt-and-pepper noise.", median_denoise),
        Technique("nlmeans", "Non-local means denoise", "Removes grainy sensor noise while keeping texture.", nl_means_denoise),
    ]
}


def apply(key: str, rgb: np.ndarray) -> np.ndarray:
    if key not in TECHNIQUES:
        raise KeyError(f"Unknown technique: {key}")
    return TECHNIQUES[key].fn(rgb)


def to_rgb(image) -> np.ndarray:
    """Convert a PIL image (any mode) to an RGB uint8 array."""
    return np.asarray(image.convert("RGB"), dtype=np.uint8)
