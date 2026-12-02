"""Accounts, sessions and team numbers, on SQLite (always) and on a real Postgres when PROCESSLENS_TEST_PG is set."""
import os

import pytest

from processlens.userstore import Store, _engine_url

URLS = ["sqlite://"] + ([os.environ["PROCESSLENS_TEST_PG"]] if os.environ.get("PROCESSLENS_TEST_PG") else [])


@pytest.fixture(params=URLS)
def store(request):
    s = Store(request.param)
    from processlens.userstore import meta
    meta.drop_all(s.engine)
    meta.create_all(s.engine)
    return s


def test_neon_url_becomes_pg8000_with_tls():
    url, args = _engine_url("postgresql://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require")
    assert url.startswith("postgresql+pg8000://") and "sslmode" not in url and "ssl_context" in args


def test_accounts_and_passwords(store):
    a = store.create_account("Mamata@Example.com", "Mamata R", "correct horse")
    assert a["email"] == "mamata@example.com"
    with pytest.raises(ValueError):
        store.create_account("mamata@example.com", "Again", "another pw")
    with pytest.raises(ValueError):
        store.create_account("x@y.com", "Short", "1234567")
    assert store.sign_in("mamata@example.com", "correct horse")["id"] == a["id"]
    assert store.sign_in("mamata@example.com", "wrong password") is None


def test_tokens_expire_and_revoke(store):
    a = store.create_account("f@x.com", "Francis", "password1")
    t = store.token(a["id"])
    assert store.from_token(t)["id"] == a["id"]
    assert store.from_token(t[:-1] + ("0" if t[-1] != "0" else "1")) is None      # tampered
    store.sign_out_everywhere(a["id"])
    assert store.from_token(t) is None


def test_team_numbers_come_only_from_rows(store):
    assert store.team()["people"] == 0 and store.team()["routed"] == 0
    a = store.create_account("l@x.com", "Lilly K", "password1")
    a["role"] = "dispatcher"
    g = {"id": "guest-abc", "name": "Guest", "role": "dispatcher"}
    for i, (yr, sr, t3) in enumerate([(1, 1, 1), (0, 1, 1), (1, 0, 1), (0, 0, 0)]):
        store.log(a, {"kind": "route", "ticket": f"IM{i}", "choice": "T", "truth": "T", "you_right": yr, "sys_right": sr,
                      "in_top3": t3, "seconds": 10})
    store.log(a, {"kind": "route", "ticket": "IM0", "you_right": 0, "sys_right": 1, "in_top3": 1})   # changed mind: latest counts
    store.log(g, {"kind": "review", "leaf": 7, "choice": "approved"})
    store.log(g, {"kind": "target", "value": 0.9})
    t = store.team()
    assert (t["people"], t["accounts"], t["guests"]) == (2, 1, 1)
    assert (t["routed"], t["you_right"], t["sys_right"], t["in_top3"]) == (4, 1, 2, 3)
    assert t["approved"] == 1 and t["targets"] == [0.9] and t["leaders"][0]["name"] == "Lilly"


def test_import_from_sqlite_copies_people_not_guests(tmp_path):
    old = Store(f"sqlite:///{tmp_path/'old.db'}")
    a = old.create_account("akila@example.com", "Akila", "password123", "dispatcher")
    old.log(a, {"kind": "route", "ticket": "IM1", "choice": "TEAM0001", "truth": "TEAM0001", "you_right": True})
    old.log({"id": "guest-1", "name": "guest", "role": "dispatcher"}, {"kind": "route", "ticket": "IM2"})
    new = Store(f"sqlite:///{tmp_path/'new.db'}")
    assert new.import_from(old) == 1
    assert new.import_from(old) == 0                       # only once
    assert new.sign_in("akila@example.com", "password123")["name"] == "Akila"
    assert [r["ticket"] for r in new.rows("route")] == ["IM1"]
