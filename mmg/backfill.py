"""Estimate past wiki gp/hr by repricing each guide's current item quantities with Grand Exchange price history.

Each item keeps the guide's value today, scaled by (GE price that week / GE price now). Untradeable items and
items without a GE price keep today's value. The main list figure isn't estimated.
"""

import argparse
import json
import threading
import urllib.parse
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from . import history, parse, pipeline, wiki

MAPPING_URL = "https://prices.runescape.wiki/api/v1/osrs/mapping"
SAMPLE_URL = "https://api.weirdgloop.org/exchange/history/osrs/sample?id={}"
CACHE = pipeline.DATA_DIR / "backfill-cache"
WORKERS = 2


def _get_json(url: str, cache_name: str):
    path = CACHE / cache_name
    if path.exists():
        return json.loads(path.read_text())
    body = wiki.fetch(url)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return json.loads(body)


def _series(item_id: int) -> tuple[list[float], list[float]]:
    data = _get_json(SAMPLE_URL.format(item_id), f"price-{item_id}.json")
    points = sorted((p["timestamp"] / 1000, p["price"]) for p in next(iter(data.values()), []) if p.get("price"))
    return [t for t, _ in points], [p for _, p in points]


def _price_at(ts: list[float], ps: list[float], when: float) -> float | None:
    """Linear interpolation between the samples around `when`; None before the item's first sample."""
    i = bisect_right(ts, when)
    if i == 0:
        return None
    if i == len(ts):
        return ps[-1]
    t0, t1, p0, p1 = ts[i - 1], ts[i], ps[i - 1], ps[i]
    return p0 + (p1 - p0) * (when - t0) / (t1 - t0)


def _methods(results: dict) -> dict[str, dict]:
    pages = [m["page"] for m in results["methods"] if "error" not in m]
    done = 0
    lock = threading.Lock()

    def task(page):
        nonlocal done
        try:
            method = parse.parse_method(_page_html(page))
        except Exception as e:
            print(f"  skipped {page}: {e}")
            method = None
        with lock:
            done += 1
            if done % 50 == 0:
                print(f"[{done}/{len(pages)}] guide pages", flush=True)
        return page, method

    with ThreadPoolExecutor(pipeline.WORKERS) as pool:
        return {p: m for p, m in pool.map(task, pages) if m}


def _page_html(page: str) -> str:
    path = CACHE / f"page-{urllib.parse.quote(page, safe='')}.html"
    if path.exists():
        return path.read_text()
    html = wiki.parse_html(page)
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(html)
    return html


def run(weeks: int) -> dict:
    results = json.loads(pipeline.RESULTS.read_text())
    hist = history.load()
    if not hist["dates"]:
        raise SystemExit("data/history.json has no snapshot yet; run mmg-refresh first")
    first_real = hist.get("estimated_before") or hist["dates"][0]
    real_dates = [d for d in hist["dates"] if d >= first_real]
    start = date.fromisoformat(first_real)
    days = [(start - timedelta(weeks=w)).isoformat() for w in range(weeks, 0, -1)]

    methods = _methods(results)
    ids = {m["name"]: m["id"] for m in _get_json(MAPPING_URL, "mapping.json")}
    names = sorted({x["name"] for m in methods.values() for x in m["input"] + m["output"] if x["name"] in ids})
    print(f"{len(methods)} guides, {len(names)} GE items", flush=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        series = dict(zip(names, pool.map(lambda n: _series(ids[n]), names)))

    noon = lambda d: datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp() + 43200
    now = noon(first_real)

    def factor(name: str, when: float) -> float:
        ts, ps = series.get(name, ([], []))
        then, current = _price_at(ts, ps, when), _price_at(ts, ps, now)
        return then / current if then is not None and current else 1.0

    estimates = {}
    for page, m in methods.items():
        outputs = [x for x in m["output"] if x["qty_hr"] > 0]
        rows = {"ev": [], "floor": []}
        for d in days:
            when = noon(d)
            inputs = sum(x["value_hr"] * factor(x["name"], when) for x in m["input"])
            out = [(x, x["value_hr"] * factor(x["name"], when)) for x in outputs]
            rows["ev"].append(round(sum(v for _, v in out) - inputs))
            rows["floor"].append(round(sum(v for x, v in out if x["qty_hr"] >= 1) - inputs))
        estimates[page] = rows

    # Rebuild: estimated weeks first, then the recorded snapshots unchanged.
    old = hist["methods"]
    offset = hist["dates"].index(real_dates[0])
    new = {}
    for page in sorted(set(old) | set(estimates)):
        rec = old.get(page, {f: [None] * len(hist["dates"]) for f in history.FIELDS})
        est = estimates.get(page, {})
        new[page] = {
            f: (est.get(f) or [None] * len(days)) + rec[f][offset:]
            for f in history.FIELDS
        }
    out = {"dates": days + real_dates, "estimated_before": first_real, "methods": new}
    history.write(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--weeks", type=int, default=53, help="weeks to estimate before the first recorded snapshot")
    args = ap.parse_args()
    out = run(args.weeks)
    print(f"Wrote {len(out['dates'])} weeks ({out['dates'][0]} to {out['dates'][-1]}) to {history.HISTORY}")


if __name__ == "__main__":
    main()
