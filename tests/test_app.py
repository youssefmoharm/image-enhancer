from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def test_sample_apply_chain_and_history():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    [b for b in at.button if b.label == "Use the sample scan"][0].click().run()
    assert at.session_state.original is not None

    at.selectbox[0].set_value("noise").run()
    [b for b in at.button if b.label == "Apply"][0].click().run()
    assert not at.exception and at.session_state.result is not None

    [b for b in at.button if b.label.startswith("Use this result")][0].click().run()
    at.selectbox[0].set_value("median").run()
    [b for b in at.button if b.label == "Apply"][0].click().run()
    assert not at.exception
    assert len(at.session_state.history) == 2

    for page in ("Session activity", "About the techniques"):
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception
