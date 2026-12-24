# Medical Image Enhancer

[![CI](https://github.com/youssefmoharm/image-enhancer/actions/workflows/ci.yml/badge.svg)](https://github.com/youssefmoharm/image-enhancer/actions/workflows/ci.yml)

**Live demo:** https://image-enhancer-ten-kappa.vercel.app

![Lightbox web app comparing a phantom before and after CLAHE](docs/web.png)

A web app (and a Streamlit version) that applies classic OpenCV image-processing techniques to medical images (X-rays, CT/MRI slices, microscopy) so that low-contrast or noisy structures are easier to see. Upload an image or use the built-in synthetic phantom, apply a technique, compare before and after, chain techniques, and download the result.

> Educational project. Enhanced images are not intended for clinical diagnosis.

## Techniques

| Technique | Use | Implementation |
|---|---|---|
| Histogram equalization | Raise global contrast | `cv2.equalizeHist` on luminance (YUV) |
| CLAHE | Local contrast without amplifying noise; standard for X-ray/MRI | `cv2.createCLAHE` on L channel (LAB) |
| Gaussian blur | Smooth fine noise | 5×5 `cv2.GaussianBlur` |
| Sharpening | Emphasise edges and detail | Laplacian-style kernel, `cv2.filter2D` |
| Edge detection | Outline structures | `cv2.Canny(100, 200)` |
| Complement | Invert intensities (reading X-rays) | `cv2.bitwise_not` |
| Salt-and-pepper noise | Test the denoisers | NumPy |
| Median denoise | Remove impulse noise | 3×3 `cv2.medianBlur` |
| Non-local means denoise | Remove grainy sensor noise | `cv2.fastNlMeansDenoisingColored` |

## Web app

The deployed version is a small static front end in `public/` talking to a Flask function in `api/index.py`, hosted on Vercel.

- Drag the divider to compare before and after, or use the arrow keys.
- The luminance histogram and contrast figure (standard deviation of brightness) show what a technique actually changed.
- **Keep and chain** feeds a result back in, so you can add noise, then remove it with a median filter, then sharpen.
- Images up to 4 MB are accepted and scaled to at most 1600 px on the long side.

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/api/techniques` | | List of `{key, label, description}` |
| `POST` | `/api/enhance` | multipart: `image`, `technique` | `image/png` |
| `GET` | `/api/health` | | `{"status": "ok"}` |

## Architecture

| Path | Purpose |
|---|---|
| `public/` | Web front end (HTML, CSS, vanilla JS) and the sample phantom |
| `api/index.py` | Flask API, deployed as a Vercel Python function |
| `app.py` | Vercel entrypoint (imports the Flask app) |
| `vercel.json` | Security headers |
| `streamlit_app.py` | Streamlit UI: Enhance, Session activity, About |
| `enhancer/processing.py` | Pure functions, RGB `uint8` in and out, unit-tested |
| `assets/sample-phantom.png` | Synthetic low-contrast phantom for the demo |
| `tests/` | Processing tests plus a Streamlit `AppTest` click-through |
| `legacy/` | The original script and what was wrong with it |

## Changes from the first version

- **Security:** removed the `users.json` account store, which kept plaintext passwords and was committed to the repo. Activity history is now kept per browser session, so nothing personal is stored on the server.
- **Correct colours:** every function now works in RGB; histogram equalization previously showed red and blue swapped.
- **New:** CLAHE, median denoise, a sample image, and chaining (use a result as the next input).

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate

# Web app at http://127.0.0.1:5173
pip install -r requirements.txt
python api/index.py

# Streamlit version
pip install -r requirements-streamlit.txt
streamlit run streamlit_app.py
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

35 tests: the web API (every technique, downscaling, bad input, size limit), every technique returns a valid image, contrast methods widen the intensity range, Canny finds a square's outline, median filtering removes salt-and-pepper noise, colour order is preserved, and a full UI click-through. CI runs them on Python 3.11 to 3.13.

## Deploy

**Vercel (web app):** import the repository. Vercel detects the Flask app in `app.py` and serves `public/` from its CDN. No secrets or environment variables are needed. Every push to `main` deploys to production and every pull request gets a preview.

**Streamlit Community Cloud (optional):** New app → this repository → `streamlit_app.py`, and set the requirements file to `requirements-streamlit.txt`.

## Licence

[MIT](LICENSE)
