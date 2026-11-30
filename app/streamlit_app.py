"""ProcessLens: learn how work really gets done, and automate only what has earned it.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="ProcessLens", layout="wide")

pages = [
    st.Page("views/start.py", title="Start", default=True),
    st.Page("views/dispatcher.py", title="Dispatcher: route real tickets", url_path="dispatcher"),
    st.Page("views/owner.py", title="Process owner: review the rules", url_path="owner"),
    st.Page("views/ops.py", title="Ops lead: set the risk, see the value", url_path="ops"),
    st.Page("views/simulated.py", title="Simulated company", url_path="simulated"),
]
st.navigation(pages).run()
