# Original script (kept for reference)

`maino_original.py` is the first version of the app, replaced by `app.py` and the `enhancer/` package. Problems the rewrite fixes:

- Accounts were stored in `users.json` with **plaintext passwords**, and that file was committed to the repository.
- Images were stored as BGR but histogram equalization returned RGB, so its output was shown with red and blue swapped.
- Opening/closing `<div>` tags were sent in separate `st.markdown` calls, which Streamlit renders as separate elements, so the "cards" never wrapped anything.
- The footer printed a literal `{year}`; `use_column_width` is deprecated; there was no `requirements.txt`.
