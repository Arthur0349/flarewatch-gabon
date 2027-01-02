"""Flarewatch West Africa dashboard: `streamlit run app/streamlit_app.py` from the repo root.

Reads only committed files, so it runs the same locally and on Streamlit Community Cloud. This file sets the page and the menu;
each page is a script in app/views/, and app/ui.py holds what they share. data/nightfire/ is optional: until
analysis/export_nightfire.py has been run once, the pages simply leave its parts out.
"""

import importlib
import sys
from pathlib import Path

import streamlit as st

APP = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(APP), str(APP.parent / "src")) if p not in sys.path]

st.set_page_config(page_title="Flarewatch West Africa", page_icon=":material/local_fire_department:", layout="wide")

# Streamlit reruns only the page on a code change; imported modules stay in memory, so a push that changes both would mix new pages
# with old modules. Reload them when one of their files has changed.
code = tuple(p.stat().st_mtime for p in sorted([*(APP.parent / "src" / "flarewatch").glob("*.py"), APP / "ui.py"]))
if getattr(sys, "_flarewatch_code", code) != code:
    for name in [m for m in sys.modules if m.startswith("flarewatch.")] + ["ui"]:
        if name in sys.modules:
            importlib.reload(sys.modules[name])
sys._flarewatch_code = code

import ui  # noqa: E402

ui.html(ui.CSS)
page = st.navigation(
    [
        st.Page("views/map.py", title="Map", icon=":material/map:", default=True),
        st.Page("views/fields.py", title="Fields", icon=":material/oil_barrel:"),
        st.Page("views/stops.py", title="Past stops", icon=":material/event_busy:"),
        st.Page("views/record.py", title="Track record", icon=":material/fact_check:"),
        st.Page("views/alarms.py", title="Alarms", icon=":material/notifications:"),
        st.Page("views/data.py", title="Data", icon=":material/database:"),
        st.Page("views/method.py", title="Method", icon=":material/science:"),
    ],
    position="top",
)
page.run()
ui.footer()
