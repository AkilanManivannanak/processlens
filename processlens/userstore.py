"""Real people using ProcessLens: accounts, sessions and everything they do, stored so it can be counted.

Every number on the Team results screen is computed here from rows with timestamps. Nothing is seeded: if nobody
has used the app, every count is zero.

Backend: DATABASE_URL (Postgres, e.g. Neon's free tier) when set, so data survives Streamlit Cloud restarts;
otherwise a local SQLite file. Postgres is reached through pg8000, a pure-Python driver (no compiled wheels).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import ssl
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from sqlalchemy.pool import NullPool
from sqlalchemy import Column, Float, Integer, MetaData, String, Table, Text, create_engine, insert, select, update

meta = MetaData()
accounts = Table("pl_accounts", meta,
                 Column("id", String(32), primary_key=True), Column("email", String(160), unique=True),
                 Column("name", String(80)), Column("role", String(20)), Column("pw_hash", String(128)),
                 Column("salt", String(32)), Column("token_version", Integer, default=1), Column("created_at", Float))
events = Table("pl_events", meta,
               Column("id", Integer, primary_key=True, autoincrement=True), Column("ts", Float),
               Column("who", String(40)), Column("name", String(80)), Column("role", String(20)),
               Column("kind", String(30)), Column("ticket", String(20)), Column("leaf", Integer),
               Column("choice", String(40)), Column("truth", String(40)), Column("system", String(40)),
               Column("you_right", Integer), Column("sys_right", Integer), Column("in_top3", Integer),
               Column("auto", Integer), Column("value", Float), Column("seconds", Float), Column("payload", Text))
keys = Table("pl_keys", meta, Column("name", String(40), primary_key=True), Column("value", String(128)))

ROLES = ("dispatcher", "owner", "ops")


def _engine_url(url: str) -> tuple[str, dict]:
    """postgres://... (as Neon gives it) -> SQLAlchemy URL for pg8000, with TLS. pg8000 takes TLS as an
    ssl_context, not as sslmode/channel_binding query parameters, so those are removed."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://") or url.startswith("postgresql+psycopg2://"):
        p = urlparse(url)
        query = parse_qs(p.query)
        no_tls = query.get("sslmode", [""])[0] == "disable"          # only for a local server
        q = {k: v for k, v in query.items() if k not in ("sslmode", "channel_binding")}
        url = urlunparse(p._replace(scheme="postgresql+pg8000", query=urlencode(q, doseq=True)))
        return url, ({} if no_tls else {"ssl_context": ssl.create_default_context()})
    return url, {}


class Store:
    def __init__(self, url: str | None = None):
        url = url or os.environ.get("DATABASE_URL") or f"sqlite:///{Path(os.environ.get('PROCESSLENS_DB', 'processlens_users.db'))}"
        self.kind = "postgres" if url.startswith(("postgres", "postgresql")) else "sqlite"
        u, args = _engine_url(url)
        # Hosted Postgres (Neon) suspends after a few idle minutes and drops open connections, so pooled
        # connections go stale and SQLAlchemy logs a BrokenPipe each time it discards one. Open a fresh
        # connection per use instead; it costs a few milliseconds and never holds a dead socket.
        pool = {"poolclass": NullPool} if self.kind == "postgres" else {"pool_pre_ping": True}
        self.engine = create_engine(u, connect_args=args, **pool)
        meta.create_all(self.engine)

    # ------------------------------------------------------------------ accounts
    @staticmethod
    def _hash(pw: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()

    def create_account(self, email: str, name: str, password: str, role: str = "") -> dict:
        email, name = (email or "").strip().lower(), (name or "").strip()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Enter a valid email.")
        if not name:
            raise ValueError("Enter your name.")
        if len(password or "") < 8:
            raise ValueError("Use at least 8 characters for the password.")
        salt = secrets.token_hex(16)
        row = {"id": uuid.uuid4().hex, "email": email, "name": name[:80], "role": role if role in ROLES else "",
               "pw_hash": self._hash(password, salt), "salt": salt, "token_version": 1, "created_at": time.time()}
        with self.engine.begin() as c:
            if c.execute(select(accounts.c.id).where(accounts.c.email == email)).first():
                raise ValueError("That email already has an account. Sign in instead.")
            c.execute(insert(accounts).values(**row))
        return self._public(row)

    def sign_in(self, email: str, password: str) -> dict | None:
        with self.engine.begin() as c:
            r = c.execute(select(accounts).where(accounts.c.email == (email or "").strip().lower())).mappings().first()
        if r and hmac.compare_digest(r["pw_hash"], self._hash(password or "", r["salt"])):
            return self._public(r)
        return None

    def account(self, aid: str) -> dict | None:
        with self.engine.begin() as c:
            r = c.execute(select(accounts).where(accounts.c.id == aid)).mappings().first()
        return self._public(r) if r else None

    def set_role(self, aid: str, role: str) -> None:
        if role in ROLES:
            with self.engine.begin() as c:
                c.execute(update(accounts).where(accounts.c.id == aid).values(role=role))

    @staticmethod
    def _public(r) -> dict:
        return {"id": r["id"], "name": r["name"], "email": r["email"], "role": r["role"] or "", "guest": False}

    # ------------------------------------------------------------------ sessions: signed, expiring, revocable
    def _secret(self) -> bytes:
        env = os.environ.get("PROCESSLENS_SECRET")
        if env:
            return env.encode()
        with self.engine.begin() as c:
            r = c.execute(select(keys.c.value).where(keys.c.name == "session")).first()
            if r:
                return r[0].encode()
            v = secrets.token_hex(32)
            c.execute(insert(keys).values(name="session", value=v))
            return v.encode()

    def _version(self, aid: str) -> int:
        with self.engine.begin() as c:
            r = c.execute(select(accounts.c.token_version).where(accounts.c.id == aid)).first()
        return int(r[0]) if r else -1

    def token(self, aid: str, days: int = 30) -> str:
        msg = f"{aid}.{self._version(aid)}.{int(time.time()) + days * 86400}"
        return msg + "." + hmac.new(self._secret(), msg.encode(), hashlib.sha256).hexdigest()

    def from_token(self, tok: str) -> dict | None:
        try:
            aid, ver, exp, sig = (tok or "").split(".")
            good = hmac.new(self._secret(), f"{aid}.{ver}.{exp}".encode(), hashlib.sha256).hexdigest()
            if hmac.compare_digest(sig, good) and int(exp) > time.time() and int(ver) == self._version(aid):
                return self.account(aid)
        except (ValueError, TypeError):
            pass
        return None

    def sign_out_everywhere(self, aid: str) -> None:
        with self.engine.begin() as c:
            c.execute(update(accounts).where(accounts.c.id == aid).values(token_version=accounts.c.token_version + 1))

    # ------------------------------------------------------------------ events
    FIELDS = ("kind", "ticket", "leaf", "choice", "truth", "system", "you_right", "sys_right", "in_top3", "auto",
              "value", "seconds")

    def log(self, who: dict, ev: dict) -> None:
        row = {"ts": time.time(), "who": who["id"], "name": who["name"][:80], "role": who.get("role", "")}
        for f in self.FIELDS:
            v = ev.get(f)
            row[f] = int(v) if isinstance(v, bool) else v
        row["kind"] = str(row["kind"] or "event")[:30]
        row["payload"] = json.dumps({k: v for k, v in ev.items() if k not in self.FIELDS and k not in ("id", "seq")})[:4000]
        with self.engine.begin() as c:
            c.execute(insert(events).values(**row))

    def rows(self, kind: str | None = None) -> list[dict]:
        q = select(events) if kind is None else select(events).where(events.c.kind == kind)
        with self.engine.begin() as c:
            return [dict(r) for r in c.execute(q.order_by(events.c.ts)).mappings()]

    def import_from(self, other: "Store") -> int:
        """Copy signed-up people and what they did from another store (the SQLite file used before Postgres was
        connected), once. Guest sessions are not copied: they are anonymous and include the builder's own checks.
        Returns the number of events copied."""
        with self.engine.begin() as c:
            if c.execute(select(keys.c.value).where(keys.c.name == "imported_sqlite")).first():
                return 0
        with other.engine.begin() as c:
            accs = [dict(r) for r in c.execute(select(accounts)).mappings()]
            evs = [dict(r) for r in c.execute(select(events).order_by(events.c.ts)).mappings()]
        ids = {a["id"] for a in accs}
        evs = [{k: v for k, v in e.items() if k != "id"} for e in evs if e["who"] in ids]
        with self.engine.begin() as c:
            have = {r[0] for r in c.execute(select(accounts.c.email))}
            new = [a for a in accs if a["email"] not in have]
            if new:
                c.execute(insert(accounts), new)
            keep = {a["id"] for a in new}
            evs = [e for e in evs if e["who"] in keep]
            if evs:
                c.execute(insert(events), evs)
            c.execute(insert(keys), [{"name": "imported_sqlite", "value": f"{len(new)} accounts, {len(evs)} events"}])
        return len(evs)

    # ------------------------------------------------------------------ what real people did, computed from rows
    def team(self) -> dict:
        ev = self.rows()
        people = {e["who"]: e for e in ev}
        routes = [e for e in ev if e["kind"] == "route"]
        latest = {}
        for e in routes:                       # one decision per person per ticket: their latest
            latest[(e["who"], e["ticket"])] = e
        routes = list(latest.values())
        named = {e["who"] for e in ev if not e["who"].startswith("guest-")}
        by_person = {}
        for e in routes:
            p = by_person.setdefault(e["who"], {"name": e["name"], "role": e["role"], "n": 0, "you": 0, "sys": 0})
            p["n"] += 1
            p["you"] += e["you_right"] or 0
            p["sys"] += e["sys_right"] or 0
        reviews = {}
        for e in ev:
            if e["kind"] == "review":
                reviews[(e["who"], e["leaf"])] = e["choice"]
        targets = [e["value"] for e in ev if e["kind"] == "target" and e["value"]]
        rated = [e for e in ev if e["kind"] == "rating"]
        missed = [e for e in routes if not e["you_right"]]
        return {
            "people": len(people), "accounts": len(named), "guests": len(people) - len(named),
            "roles": {r: len({e["who"] for e in ev if e["role"] == r}) for r in ROLES},
            "routed": len(routes), "you_right": sum(e["you_right"] or 0 for e in routes),
            "sys_right": sum(e["sys_right"] or 0 for e in routes), "in_top3": sum(e["in_top3"] or 0 for e in routes),
            "rescued": sum(e["in_top3"] or 0 for e in missed), "missed": len(missed),
            "seconds": round(sum(e["seconds"] or 0 for e in routes) / max(1, len(routes)), 1),
            "reviews": len(reviews), "approved": sum(v == "approved" for v in reviews.values()),
            "limited": sum(v == "limited" for v in reviews.values()), "rejected": sum(v == "rejected" for v in reviews.values()),
            "targets": targets, "useful": sum(e["value"] == 1 for e in rated), "rated": len(rated),
            "leaders": sorted(({"name": p["name"].split()[0], "role": p["role"], "n": p["n"], "you": p["you"], "sys": p["sys"]}
                               for w, p in by_person.items() if p["n"] >= 3), key=lambda p: (-p["you"] / p["n"], -p["n"]))[:10],
            "since": min((e["ts"] for e in ev), default=None), "backend": self.kind,
        }
