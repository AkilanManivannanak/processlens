"""Real data: Rabobank Group ICT's IT service desk (BPI Challenge 2014).

Two files from https://doi.org/10.4121/uuid:c3e5d162-0cfd-4bb0-bd82-af5268819c35, placed in data/bpi2014/:
    Detail_Incident.csv            one row per incident: affected configuration item, service, impact,
                                   urgency, priority, category, knowledge article (KM number), open time
    Detail_Incident_Activity.csv   one row per activity: assignment, reassignment, vendor, customer contact...

Only what is known when the ticket is opened is used as input. What the service desk then did is the
outcome: which team it went to first, and whether it was reassigned, sent to a vendor, needed customer
contact, was reopened, or had its priority changed. Nothing here is simulated; there is no hidden truth,
so the outcome is what people did, mistakes included.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

STEPS = {
    "reassign": {"Reassignment"},
    "involve_vendor": {"External Vendor Assignment", "Pending vendor", "Communication with vendor"},
    "contact_customer": {"Communication with customer", "Mail to Customer"},
    "reopen": {"Reopen"},
    "change_priority": {"Urgency Change", "Impact Change"},
}


@dataclass
class Incident:
    id: str
    opened: datetime
    category: str
    raw: dict                       # input fields as recorded
    first_team: str = ""
    resolving_team: str = ""        # team on the Closed activity (else the last activity)
    steps: list[str] = field(default_factory=list)
    events: list[tuple[str, str, str]] = field(default_factory=list)   # (yyyymmddHH:MM:SS, activity, team), if kept
    closed: str = ""                # yyyymmddHH:MM:SS of the last Closed activity (else the last activity)


def _rows(path: Path):
    with open(path, encoding="latin-1", newline="") as f:
        r = csv.reader(f, delimiter=";")
        head = next(r)
        for row in r:
            if row and row[0]:
                yield dict(zip(head, row))


def _int(v: str) -> int | None:
    try:
        return int(float(v.replace(",", ".")))
    except ValueError:
        return None


def load(folder: str | Path = "data/bpi2014", events_since: datetime | None = None) -> list[Incident]:
    """events_since: keep the full activity log for incidents opened on or after this time (for display)."""
    folder = Path(folder)
    acts: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    for a in _rows(folder / "Detail_Incident_Activity.csv"):
        d = a["DateStamp"]               # dd-mm-yyyy HH:MM:SS -> sortable yyyymmddHH:MM:SS (no datetime objects)
        if len(d) != 19 or d[2] != "-" or d[5] != "-":
            continue
        ts = d[6:10] + d[3:5] + d[0:2] + d[11:]
        acts[a["Incident ID"]].append((ts, a["IncidentActivity_Number"], a["IncidentActivity_Type"], a["Assignment Group"]))
    out = []
    for r in _rows(folder / "Detail_Incident.csv"):
        iid = r["Incident ID"]
        if iid not in acts:
            continue
        try:
            opened = datetime.strptime(r["Open Time"], "%d/%m/%Y %H:%M:%S")
        except ValueError:
            continue
        seq = sorted(acts[iid])
        first = next((g for _, _, t, g in seq if t == "Assignment" and g), seq[0][3])
        types = {t for _, _, t, _ in seq}
        closed = [g for _, _, t, g in seq if t == "Closed" and g]
        resolving = closed[-1] if closed else seq[-1][3]
        raw = {"ci_name": r["CI Name (aff)"] or "unknown", "ci_type": r["CI Type (aff)"] or "unknown",
               "ci_subtype": r["CI Subtype (aff)"] or "unknown",
               "service": r["Service Component WBS (aff)"] or "unknown", "km": r["KM number"] or "none",
               "impact": _int(r["Impact"]), "urgency": _int(r["Urgency"]), "priority": _int(r["Priority"])}
        closed_at = max((ts for ts, _, t, _ in seq if t == "Closed"), default=seq[-1][0])
        inc = Incident(iid, opened, (r["Category"] or "unknown").strip(), raw, first, resolving,
                       [s for s, names in STEPS.items() if types & names], closed=closed_at)
        if events_since is not None and opened >= events_since:
            inc.events = [(ts, t, g) for ts, _, t, g in seq]
        out.append(inc)
    return sorted(out, key=lambda i: i.opened)


class Vocab:
    """Keep the k most common values of high-cardinality fields (learned on training data only)."""

    def __init__(self, train: list[Incident], k: dict[str, int] | None = None):
        k = k or {"service": 40, "km": 60, "ci_subtype": 30, "ci_name": 200}
        self.keep = {f: {v for v, _ in Counter(i.raw[f] for i in train).most_common(n)} for f, n in k.items()}

    def fields(self, i: Incident) -> dict:
        f = dict(i.raw)
        for name, keep in self.keep.items():
            if f[name] not in keep:
                f[name] = "other"
        for name in ("impact", "urgency", "priority"):
            if f[name] is None:
                f[name] = 0
        return f


def split(incs: list[Incident], frac: float = 0.8) -> tuple[list[Incident], list[Incident]]:
    """Chronological: train on the earlier tickets, test on the later ones."""
    cut = int(len(incs) * frac)
    return incs[:cut], incs[cut:]
