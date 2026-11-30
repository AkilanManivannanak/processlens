"""ProcessLens: real tickets in, readable routing rules out.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

st.set_page_config(page_title="ProcessLens", page_icon="◐", layout="wide")

pages = [
    st.Page("views/start.py", title="Start", default=True),
    st.Page("views/dispatcher.py", title="Route", url_path="dispatcher"),
    st.Page("views/owner.py", title="Discover", url_path="owner"),
    st.Page("views/ops.py", title="Learn", url_path="ops"),
    st.Page("views/simulated.py", title="Simulated company", url_path="simulated"),
]
st.navigation(pages, position="top").run()
