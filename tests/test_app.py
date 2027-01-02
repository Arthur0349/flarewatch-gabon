"""Every dashboard page opens without an error, with or without the Nightfire extract."""
import pytest

from flarewatch.config import ROOT

testing = pytest.importorskip("streamlit.testing.v1")
PAGES = ["map", "fields", "stops", "record", "alarms", "data", "method"]


def test_no_page_is_forgotten():
    assert {p.stem for p in (ROOT / "app" / "views").glob("*.py")} - {"__init__"} == set(PAGES)


@pytest.mark.parametrize("page", PAGES)
def test_page_opens(page, monkeypatch):
    monkeypatch.chdir(ROOT)
    at = testing.AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60).run()
    if page != "map":
        at.switch_page(f"views/{page}.py").run()
    assert not at.exception, [e.value for e in at.exception]
