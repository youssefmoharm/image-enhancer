"""Medical Image Enhancer: Streamlit interface.

Run with:  streamlit run app.py
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image, UnidentifiedImageError

from enhancer.processing import TECHNIQUES, apply, to_rgb

SAMPLE = Path(__file__).parent / "assets" / "sample-phantom.png"
MAX_SIDE = 2048  # keep processing fast on free hosting
Image.MAX_IMAGE_PIXELS = 50_000_000

st.set_page_config(page_title="Medical Image Enhancer", page_icon="🩻", layout="wide")

for key, default in {"original": None, "source": None, "result": None, "result_key": None, "history": []}.items():
    st.session_state.setdefault(key, default)


def load_image(data, name: str) -> None:
    try:
        with Image.open(data) as img:
            img.load()
            rgb = to_rgb(img)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        st.error("Could not read that file. Use PNG, JPEG, BMP or TIFF.")
        return
    h, w = rgb.shape[:2]
    if max(h, w) > MAX_SIDE:
        scale = MAX_SIDE / max(h, w)
        rgb = np.asarray(Image.fromarray(rgb).resize((int(w * scale), int(h * scale)), Image.LANCZOS))
        st.info(f"Large image resized from {w}×{h} to {rgb.shape[1]}×{rgb.shape[0]} for processing.")
    st.session_state.original, st.session_state.source = rgb, name
    st.session_state.result = st.session_state.result_key = None


def encode(rgb: np.ndarray, fmt: str) -> bytes:
    buf = BytesIO()
    Image.fromarray(rgb).save(buf, format=fmt, **({"quality": 92} if fmt in ("JPEG", "WEBP") else {}))
    return buf.getvalue()


# --------------------------------------------------------------------------- #
st.title("🩻 Medical Image Enhancer")
st.caption("Classic OpenCV techniques for making X-rays, scans and microscopy images easier to read. Educational project, not for diagnosis.")

page = st.sidebar.radio("Navigate", ["Enhance", "Session activity", "About the techniques"])
st.sidebar.markdown("---\n[Source on GitHub](https://github.com/youssefmoharm/image-enhancer)")

if page == "Enhance":
    left, right = st.columns([3, 2])
    with left:
        uploaded = st.file_uploader("Upload an image", type=["png", "jpg", "jpeg", "bmp", "tif", "tiff", "webp"])
        if uploaded is not None and st.session_state.source != uploaded.name:
            load_image(uploaded, uploaded.name)
    with right:
        st.write("No image at hand?")
        if st.button("Use the sample scan", use_container_width=True):
            load_image(SAMPLE, "sample-phantom.png")
        st.caption("A synthetic, deliberately low-contrast Shepp-Logan-style phantom.")

    if st.session_state.original is None:
        st.info("Upload an image or use the sample scan to begin.")
        st.stop()

    key = st.selectbox(
        "Technique",
        list(TECHNIQUES),
        format_func=lambda k: TECHNIQUES[k].label,
    )
    st.caption(TECHNIQUES[key].description)

    if st.button("Apply", type="primary"):
        with st.spinner("Processing..."):
            st.session_state.result = apply(key, st.session_state.original)
            st.session_state.result_key = key
            st.session_state.history.append(
                {"technique": TECHNIQUES[key].label, "file": st.session_state.source, "time": datetime.now().strftime("%H:%M:%S")}
            )

    c1, c2 = st.columns(2)
    c1.image(st.session_state.original, caption=f"Original: {st.session_state.source}", use_container_width=True)
    if st.session_state.result is not None:
        c2.image(st.session_state.result, caption=f"After: {TECHNIQUES[st.session_state.result_key].label}", use_container_width=True)

        fmt = st.radio("Download format", ["PNG", "JPEG", "WEBP"], horizontal=True)
        ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[fmt]
        st.download_button(
            f"Download {fmt}",
            data=encode(st.session_state.result, fmt),
            file_name=f"enhanced_{st.session_state.result_key}.{ext}",
            mime=f"image/{'jpeg' if fmt == 'JPEG' else fmt.lower()}",
        )
        if st.button("Use this result as the new input", help="Chain techniques, e.g. add noise, then denoise"):
            st.session_state.original = st.session_state.result
            st.session_state.source = f"{st.session_state.source} + {TECHNIQUES[st.session_state.result_key].label}"
            st.session_state.result = st.session_state.result_key = None
            st.rerun()
    else:
        c2.info("Choose a technique and press Apply.")

elif page == "Session activity":
    history = st.session_state.history
    st.header("Session activity")
    st.caption("Kept only for this browser session. Nothing is stored on the server.")
    if not history:
        st.info("No enhancements yet.")
    else:
        st.metric("Enhancements this session", len(history))
        st.bar_chart(Counter(h["technique"] for h in history))
        st.dataframe(list(reversed(history)), use_container_width=True)

else:
    st.header("About the techniques")
    for t in TECHNIQUES.values():
        st.markdown(f"**{t.label}**: {t.description}")
    st.markdown(
        "Try **Add salt-and-pepper noise**, press **Use this result as the new input**, then apply "
        "**Median denoise** to see why median filters are the standard fix for impulse noise."
    )
