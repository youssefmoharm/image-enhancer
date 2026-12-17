"""HTTP API for the web version (deployed as a Vercel Python function).

POST /api/enhance   multipart form: image=<file>, technique=<key>  -> image/png
GET  /api/techniques                                              -> JSON list
GET  /api/health                                                  -> {"status": "ok"}
"""
from __future__ import annotations

import io
import os
import sys

from flask import Flask, jsonify, request, send_file, send_from_directory
from PIL import Image, UnidentifiedImageError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from enhancer.processing import TECHNIQUES, apply, to_rgb  # noqa: E402

MAX_UPLOAD_BYTES = 4 * 1024 * 1024  # Vercel request bodies are capped at 4.5 MB
MAX_SIDE = 1600                     # keeps processing well inside the function time limit

PUBLIC_DIR = os.path.join(os.path.dirname(__file__), "..", "public")

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES + 64 * 1024


def error(message: str, status: int):
    return jsonify({"error": message}), status


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/techniques")
def techniques():
    return jsonify([
        {"key": t.key, "label": t.label, "description": t.description}
        for t in TECHNIQUES.values()
    ])


@app.post("/api/enhance")
def enhance():
    key = request.form.get("technique", "")
    if key not in TECHNIQUES:
        return error("Unknown technique.", 400)
    upload = request.files.get("image")
    if upload is None:
        return error("No image was uploaded.", 400)
    try:
        image = Image.open(upload.stream)
        image.load()
    except (UnidentifiedImageError, OSError):
        return error("That file is not an image we can read.", 400)

    image.thumbnail((MAX_SIDE, MAX_SIDE))
    result = apply(key, to_rgb(image))

    buf = io.BytesIO()
    Image.fromarray(result).save(buf, format="PNG", optimize=False)
    buf.seek(0)
    response = send_file(buf, mimetype="image/png")
    response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(413)
def too_large(_):
    return error("Image is too large (4 MB max).", 413)


@app.errorhandler(500)
def server_error(_):
    return error("Processing failed on the server.", 500)


# Local development only: on Vercel, files in public/ are served by the CDN
# and only /api/* reaches this function.
@app.get("/")
def index():
    return send_from_directory(PUBLIC_DIR, "index.html")


@app.get("/<path:name>")
def static_files(name):
    return send_from_directory(PUBLIC_DIR, name)


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "5173")))
