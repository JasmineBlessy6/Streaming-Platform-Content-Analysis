"""Smoke test: run every dashboard page headlessly with Streamlit's AppTest."""
import pytest

from tests.conftest import make_raw

PAGES = None


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    make_raw("netflix").to_csv(tmp_path / "netflix.csv", index=False)
    make_raw("other").to_csv(tmp_path / "disney_plus.csv", index=False)
    monkeypatch.setenv("STREAMING_EDA_DATA_DIR", str(tmp_path))
    return tmp_path


def _run(page=None):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=60)
    at.run()
    if page:
        at.sidebar.radio(key="nav").set_value(page).run()
    return at


def test_all_pages_render_with_data(data_dir):
    at = _run()
    assert not at.exception
    for page in at.sidebar.radio(key="nav").options:
        at.sidebar.radio(key="nav").set_value(page).run()
        assert not at.exception, f"{page}: {at.exception}"


def test_empty_state_without_data(tmp_path, monkeypatch):
    monkeypatch.setenv("STREAMING_EDA_DATA_DIR", str(tmp_path))
    at = _run()
    assert not at.exception
    assert any("No data loaded" in m.value for m in at.markdown)
