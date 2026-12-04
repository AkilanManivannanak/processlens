"""ProcessLens: learn how a service desk really routes work, from its own tickets. Real people sign in and use it;
everything they do is saved (Postgres via DATABASE_URL, else a local SQLite file).

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import os
import sys
import time
import uuid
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

from app.common import COMPONENT, data_file, secret  # noqa: E402
from processlens.userstore import Store  # noqa: E402

st.set_page_config(page_title="ProcessLens", page_icon="🧭", layout="wide", initial_sidebar_state="collapsed")
st.html("""<style>
header[data-testid="stHeader"], [data-testid="stToolbar"], footer {display:none !important}
.block-container {padding:0 !important; max-width:100% !important}
[data-testid="stAppViewContainer"] {background:#F4F6FA}
[data-testid="stVerticalBlock"] {gap:0 !important}
iframe {border:0 !important; display:block}
</style>""")


@st.cache_resource(show_spinner=False)
def _store(url: str | None) -> Store:
    s = Store(url)
    local = Path(os.environ.get("PROCESSLENS_DB", "processlens_users.db"))
    if s.kind == "postgres" and local.exists():          # first start on Postgres: bring over people from the SQLite file
        try:
            s.import_from(Store(f"sqlite:///{local}"))
        except Exception as e:                            # never block the app on the one-time copy
            print("import from sqlite failed:", e)
    return s


def store() -> Store:
    return _store(secret("DATABASE_URL"))                 # keyed by URL, so adding DATABASE_URL takes effect without a reboot


@st.cache_resource(show_spinner="Loading 46,606 real incidents and learning the playbooks (first start only, about 30 seconds)...")
def data(version: str) -> str:
    return data_file()


def handle(ev: dict) -> None:
    """One event from the page. Sign-in events change who is using the app; everything else is saved."""
    ss, s, kind = st.session_state, store(), ev.get("kind")
    ss.error = ""
    if kind == "signin":
        u = s.sign_in(ev.get("email", ""), ev.get("password", ""))
        if u:
            ss.user, ss.token = u, s.token(u["id"])
        else:
            ss.error = "That email and password don't match."
    elif kind == "signup":
        try:
            u = s.create_account(ev.get("email", ""), ev.get("name", ""), ev.get("password", ""))
            ss.user, ss.token = u, s.token(u["id"])
        except ValueError as e:
            ss.error = str(e)
    elif kind == "guest":
        gid = "guest-" + uuid.uuid4().hex[:12]
        ss.user, ss.token = {"id": gid, "name": "Guest", "email": "", "role": "", "guest": True}, "guest:" + gid
    elif kind == "resume":
        tok = ev.get("token") or ""
        if tok.startswith("guest:"):
            ss.user = {"id": tok[6:][:40], "name": "Guest", "email": "", "role": "", "guest": True}
        else:
            ss.user = s.from_token(tok)
            if not ss.user:
                ss.signed_out = True
    elif kind == "role" and ss.get("user"):
        role = ev.get("value_s", "")
        ss.user = {**ss.user, "role": role}
        if not ss.user.get("guest"):
            s.set_role(ss.user["id"], role)
        s.log(ss.user, {"kind": "role", "choice": role})
    elif kind == "refresh":
        ss.team_dirty = True
    elif kind == "signout":
        ss.user, ss.token, ss.signed_out = None, None, True
    elif ss.get("user"):
        s.log(ss.user, ev)
        ss.team_dirty = True


ss = st.session_state
for k, v in {"user": None, "token": None, "error": "", "acked": 0, "signed_out": False, "team_dirty": True, "team": None,
             "team_at": 0.0}.items():
    ss.setdefault(k, v)
if ss.team_dirty or time.time() - ss.team_at > 10:       # what other people did shows up within seconds
    ss.team, ss.team_dirty, ss.team_at = store().team(), False, time.time()

args = {"data_file": data(str((ROOT / "processlens" / "product.py").stat().st_mtime)), "user": ss.user, "error": ss.error,
        "acked": ss.acked, "team": ss.team, "token": ss.pop("token", None), "signed_out": ss.pop("signed_out", False)}
value = COMPONENT(**args, key="processlens", default=None)

new = sorted((e for e in (value or {}).get("events", []) if isinstance(e, dict) and e.get("seq", 0) > ss.acked),
             key=lambda e: e["seq"])
if new:
    for ev in new:
        handle(ev)
        ss.acked = max(ss.acked, int(ev["seq"]))
    st.rerun()
