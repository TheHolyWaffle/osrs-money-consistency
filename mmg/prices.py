"""Grand Exchange prices from the OSRS Wiki's real-time prices API (https://prices.runescape.wiki).

The page reprices each method in the browser with the same API, scaling every item's wiki value by
(current price / price at refresh). `price()` here and `gePrice()` in web/index.html must agree.
"""

import json

from . import wiki

API = "https://prices.runescape.wiki/api/v1/osrs"
MAPPING_URL = f"{API}/mapping"


def _mid(a, b):
    vals = [v for v in (a, b) if v]
    return sum(vals) / len(vals) if vals else None


def price(day: dict | None, latest: dict | None) -> float | None:
    """Mid of the 24h average buy and sell prices, else of the latest trades."""
    day, latest = day or {}, latest or {}
    return _mid(day.get("avgHighPrice"), day.get("avgLowPrice")) or _mid(latest.get("high"), latest.get("low"))


def snapshot() -> tuple[dict[str, int], dict[int, float]]:
    """Item ids by name, and current prices by item id."""
    mapping = json.loads(wiki.fetch(MAPPING_URL))
    day = json.loads(wiki.fetch(f"{API}/24h"))["data"]
    latest = json.loads(wiki.fetch(f"{API}/latest"))["data"]
    ids = {m["name"]: m["id"] for m in mapping}
    prices = {}
    for key in set(day) | set(latest):
        p = price(day.get(key), latest.get(key))
        if p:
            prices[int(key)] = p
    return ids, prices
