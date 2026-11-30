"""ProcessLens: learn how a service desk really routes work, from its own tickets.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import importlib  # noqa: E402

import app.common  # noqa: E402

# Streamlit Cloud reruns this file after a push but keeps already-imported modules in memory;
# reload our own helper so a push never runs new page code against an old app/common.py.
importlib.reload(app.common)
page, payload = app.common.page, app.common.payload

st.set_page_config(page_title="ProcessLens", page_icon="◐", layout="wide", initial_sidebar_state="collapsed")
st.html("""<style>
header[data-testid="stHeader"], [data-testid="stToolbar"], footer {display:none !important}
.block-container {padding:0 !important; max-width:100% !important}
[data-testid="stAppViewContainer"] {background:#F8F8F1}
[data-testid="stVerticalBlock"] {gap:0 !important}
iframe {border:0 !important; display:block}
</style>""")


@st.cache_resource(show_spinner="Loading 46,606 real incidents and learning the playbooks (first start only, about 30 seconds)...")
def product() -> str:
    return page(payload())


st.iframe(product(), height=920)
