"""ProcessLens: learn how a service desk really routes work, from its own tickets.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Streamlit Cloud reruns this file after a push but keeps already-imported modules in memory.
# Forget every module from this repository so a push always runs entirely new code.
for _name, _mod in list(sys.modules.items()):
    _file = getattr(_mod, "__file__", None) or ""
    if _name != "__main__" and _file.startswith(str(ROOT)) and "/site-packages/" not in _file:
        del sys.modules[_name]

from app.common import page, payload  # noqa: E402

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
