"""Turn decision-tree paths into the simplest equivalent plain-English rule.

A path is a list of tests on encoded columns. It becomes a Term: per field, the values still allowed
(categories or booleans) or an integer interval. Terms that differ in one field are merged, constraints that
allow everything are dropped, and the result is written the way a person would say it:
"(sso and not resets) or (sso and resets)" -> "sso".
"""
from __future__ import annotations

import math

INF = math.inf


def term_from_path(path, enc) -> dict:
    t: dict = {}
    for j, thr, left in path:
        k, v = enc.columns[j]
        if v is not None:                                   # one-hot: left means "is not v"
            dom = {val for kk, val in enc.columns if kk == k and val is not None}
            cur = t.get(k, ("cat", set(dom)))[1]
            t[k] = ("cat", (cur - {v}) if left else (cur & {v}))
        elif thr == 0.5 and _is_bool(k, enc):
            cur = t.get(k, ("bool", {True, False}))[1]
            t[k] = ("bool", cur & ({False} if left else {True}))
        else:
            lo, hi = t.get(k, ("num", (-INF, INF)))[1]
            f = math.floor(thr)
            t[k] = ("num", (lo, min(hi, f)) if left else (max(lo, f), hi))
    return t


_BOOLS: dict = {}


def _is_bool(k, enc) -> bool:
    return _BOOLS.get(k, False)


def register_bools(rows: list[dict]) -> None:
    for r in rows:
        for k, v in r.items():
            if isinstance(v, bool):
                _BOOLS[k] = True


def _full(kind, val, k, enc) -> bool:
    if kind == "cat":
        return val == {v for kk, v in enc.columns if kk == k and v is not None}
    if kind == "bool":
        return val == {True, False}
    return val == (-INF, INF)


def _clean(t: dict, enc) -> dict:
    return {k: (kind, val) for k, (kind, val) in t.items() if not _full(kind, val, k, enc)}


def _merge_one(a: dict, b: dict, enc):
    keys = set(a) | set(b)
    diff = [k for k in keys if a.get(k) != b.get(k)]
    if len(diff) != 1:
        return None
    k = diff[0]
    if k not in a or k not in b:          # one term doesn't constrain k: it covers the other
        return a if k not in a else b
    (ka, va), (kb, vb) = a[k], b[k]
    if ka != kb:
        return None
    if ka in ("cat", "bool"):
        val = va | vb
    else:
        (lo1, hi1), (lo2, hi2) = sorted([va, vb])
        if lo2 > hi1:                      # a gap: can't merge into one interval
            return None
        val = (lo1, max(hi1, hi2))
    out = dict(a)
    out[k] = (ka, val)
    return _clean(out, enc)


def _union(kind, a, b):
    if kind in ("cat", "bool"):
        return a | b
    (lo1, hi1), (lo2, hi2) = sorted([a, b])
    return None if lo2 > hi1 else (lo1, max(hi1, hi2))


def _covers(kind, a, b) -> bool:
    """Does constraint a allow everything b allows?"""
    if kind in ("cat", "bool"):
        return b <= a
    return a[0] <= b[0] and b[1] <= a[1]


def _subsumes(a: dict, b: dict) -> bool:
    """Term a is looser than term b on every field, so b adds nothing to a OR b."""
    return all(k in b and b[k][0] == kind and _covers(kind, val, b[k][1]) for k, (kind, val) in a.items())


def _absorb(a: dict, b: dict, enc):
    """b constrains one field only: in a, that field can be widened by b's values (A&x OR x' == A&(x|x') OR x')."""
    if len(b) != 1:
        return None
    (k, (kind, vb)), = b.items()
    if k not in a or a[k][0] != kind:
        return None
    u = _union(kind, a[k][1], vb)
    if u is None or u == a[k][1]:
        return None
    out = dict(a)
    out[k] = (kind, u)
    return _clean(out, enc)


def simplify(terms: list[dict], enc) -> list[dict]:
    terms = [_clean(t, enc) for t in terms]
    changed = True
    while changed:
        changed = False
        for i in range(len(terms)):
            for j in range(len(terms)):
                if i == j:
                    continue
                if _subsumes(terms[i], terms[j]):
                    terms = [t for x, t in enumerate(terms) if x != j]
                    changed = True
                    break
                m = _merge_one(terms[i], terms[j], enc) if i < j else None
                if m is not None:
                    terms = [t for x, t in enumerate(terms) if x not in (i, j)] + [m]
                    changed = True
                    break
                a = _absorb(terms[i], terms[j], enc)
                if a is not None:
                    terms[i] = a
                    changed = True
                    break
            if changed:
                break
    return terms


def _list(vals: list[str], joiner: str = "or", most: int = 6) -> str:
    """Name up to `most` values; beyond that, say how many more (the full set is in the step's data)."""
    if len(vals) <= most:
        return f" {joiner} ".join(vals) if joiner == "or" else ", ".join(vals)
    return ", ".join(vals[:most]) + f" (+{len(vals) - most} more)"


def _say(k, kind, val, enc) -> str:
    name = k.replace("_", " ")
    if kind == "bool":
        return name if val == {True} else f"not {name}"
    if kind == "cat":
        dom = {v for kk, v in enc.columns if kk == k and v is not None}
        if len(val) == 1:
            return f"{name} is {next(iter(val))}"
        rest = dom - val
        if len(rest) == 1:
            return f"{name} is not {next(iter(rest))}"
        if len(rest) < len(val):            # say the shorter side: "is not A, B" beats a list of 200 others
            return f"{name} is not one of " + _list(sorted(rest), ",")
        return f"{name} is " + (_list(sorted(val), "or") if len(val) <= 6 else "one of " + _list(sorted(val), ","))
    lo, hi = val
    if lo == -INF:
        return f"{name} <= {hi}"
    if hi == INF:
        return f"{name} > {lo}"
    return f"{name} {lo + 1} to {hi}"


def say(terms: list[dict], enc) -> str:
    if not terms:
        return "never"
    parts = [" and ".join(_say(k, kind, val, enc) for k, (kind, val) in sorted(t.items())) or "always" for t in terms]
    if "always" in parts:
        return "always"
    return parts[0] if len(parts) == 1 else " OR ".join(f"({p})" if " and " in p else p for p in parts)
