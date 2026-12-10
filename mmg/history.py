"""Per-method gp/hr over time, one snapshot per refresh day, kept in data/history.json."""

import json
from pathlib import Path

HISTORY = Path(__file__).resolve().parent.parent / "data" / "history.json"
FIELDS = ("ev", "listed_gphr", "floor")


def load(path: Path = HISTORY) -> dict:
    return json.loads(path.read_text()) if path.exists() else {"dates": [], "methods": {}}


def record(data: dict, path: Path = HISTORY) -> dict:
    """Add (or replace) the snapshot for the day `data` was generated."""
    hist = load(path)
    day = data["generated_at"][:10]
    dates = hist["dates"]
    if day in dates:
        col = dates.index(day)
    else:
        dates.append(day)
        dates.sort()
        col = dates.index(day)
        for series in hist["methods"].values():
            for f in FIELDS:
                series[f].insert(col, None)

    for m in data["methods"]:
        series = hist["methods"].setdefault(m["page"], {f: [None] * len(dates) for f in FIELDS})
        for f in FIELDS:
            v = m.get(f)
            series[f][col] = None if v is None else round(v)

    write(hist, path)
    return hist


def write(hist: dict, path: Path = HISTORY) -> None:
    # One method per line keeps weekly diffs readable.
    head = ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in hist.items() if k != "methods")
    lines = ",\n".join(f" {json.dumps(k)}: {json.dumps(v, separators=(',', ':'))}" for k, v in sorted(hist["methods"].items()))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(f'{{{head}, "methods": {{\n{lines}\n}}}}\n')
    tmp.replace(path)
