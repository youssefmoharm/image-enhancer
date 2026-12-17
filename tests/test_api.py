import io
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api.index import app  # noqa: E402
from enhancer.processing import TECHNIQUES  # noqa: E402


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def png_bytes(size=(64, 48)):
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    arr[10:30, 10:40] = 180
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def post(client, technique, data):
    return client.post(
        "/api/enhance",
        data={"technique": technique, "image": (io.BytesIO(data), "x.png")},
        content_type="multipart/form-data",
    )


def test_health_and_techniques(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}
    keys = [t["key"] for t in client.get("/api/techniques").get_json()]
    assert keys == list(TECHNIQUES)


@pytest.mark.parametrize("key", list(TECHNIQUES))
def test_every_technique_returns_png_same_size(client, key):
    res = post(client, key, png_bytes())
    assert res.status_code == 200
    assert res.mimetype == "image/png"
    assert Image.open(io.BytesIO(res.data)).size == (64, 48)


def test_large_images_are_downscaled(client):
    res = post(client, "sharpen", png_bytes((2400, 1200)))
    assert max(Image.open(io.BytesIO(res.data)).size) == 1600


def test_rejects_bad_input(client):
    assert post(client, "nope", png_bytes()).status_code == 400
    assert post(client, "clahe", b"not an image").status_code == 400
    assert client.post("/api/enhance", data={"technique": "clahe"}).status_code == 400


def test_rejects_oversized_upload(client):
    res = post(client, "clahe", b"\0" * (5 * 1024 * 1024))
    assert res.status_code == 413


def test_index_served_locally(client):
    assert b"Lightbox" in client.get("/").data
