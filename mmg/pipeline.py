import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np

from . import history, parse, simulate, wiki

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RESULTS = DATA_DIR / "results.json"
WORKERS = 2


def _analyse(row: dict, seed: int) -> dict:
    base = {**row, "url": wiki.page_url(row["page"])}
    try:
        method = parse.parse_method(wiki.parse_html(row["page"]))
        result = {**base, **simulate.analyse(method, np.random.default_rng(seed))}
    except Exception as e:
        return {**base, "error": str(e)}
    listed = row["listed_gphr"]
    result["mismatch"] = bool(listed and abs(result["ev"] - listed) > max(0.05 * abs(listed), 10_000))
    return result


def run(until: str | None = None, progress: Callable[[int, int, str], None] = lambda *_: None) -> dict:
    """Analyse every method on the guide page, or the hourly table down to `until`."""
    index = parse.parse_index(wiki.parse_html("Money making guide"))
    if until:
        names = [r["name"] for r in index]
        if until not in names:
            raise ValueError(f"no method named {until!r} on the Money making guide page")
        index = index[: names.index(until) + 1]

    done = 0
    lock = threading.Lock()

    def task(i_row):
        nonlocal done
        i, row = i_row
        result = _analyse(row, seed=i)
        with lock:
            done += 1
            progress(done, len(index), row["name"])
        return result

    progress(0, len(index), "Fetching guides")
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(task, enumerate(index)))

    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "until": until,
        "horizons": list(simulate.HORIZONS),
        "methods": results,
    }
    DATA_DIR.mkdir(exist_ok=True)
    tmp = RESULTS.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    tmp.replace(RESULTS)
    if not until:
        history.record(data)
    return data


def main() -> None:
    ap = argparse.ArgumentParser(description="Fetch the OSRS money making guides and compute luck-adjusted gp/hr")
    ap.add_argument("--until", help="only analyse methods down to this one (by name); default: all")
    ap.add_argument("--max-failed", type=float, help="exit with an error if more than this share of methods failed")
    args = ap.parse_args()
    data = run(args.until, lambda i, n, name: print(f"[{i}/{n}] {name}", flush=True))
    errors = [m for m in data["methods"] if "error" in m]
    print(f"Wrote {len(data['methods'])} methods to {RESULTS} ({len(errors)} failed)")
    for m in errors:
        print(f"  {m['name']}: {m['error']}")
    if args.max_failed is not None and len(errors) > args.max_failed * len(data["methods"]):
        raise SystemExit(f"{len(errors)} of {len(data['methods'])} methods failed")


if __name__ == "__main__":
    main()
