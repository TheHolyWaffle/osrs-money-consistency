import re
from statistics import median

from bs4 import BeautifulSoup

SECTIONS = {"Hourly profit table": "Hourly", "Untradeable supplies": "Untradeable supplies", "Recurring methods": "Recurring"}


def _num(text: str) -> float:
    return float(re.sub(r"[^\d.\-]", "", text) or 0)


def _wilderness_pages(soup: BeautifulSoup) -> set[str]:
    pages = set()
    for th in soup.select("table.navbox th"):
        if th.get_text(strip=True) == "Wilderness" and (td := th.find_next_sibling("td")):
            pages.update(a["title"] for a in td.find_all("a") if a.has_attr("title"))
    return pages


def _is_wilderness(page: str, wilderness: set[str]) -> bool:
    # The navbox links e.g. "Killing revenants" while the table lists "Killing revenants (Craw's bow)".
    return page in wilderness or page.split(" (")[0] in wilderness


def parse_index(html: str) -> list[dict]:
    """Rows of every method table on the Money making guide page, each in the wiki's order."""
    soup = BeautifulSoup(html, "html.parser")
    wilderness = _wilderness_pages(soup)
    rows = []
    for table in soup.find_all("table", class_="wikitable"):
        heading = table.find_previous(["h2", "h3"])
        section = SECTIONS.get(heading.get_text(strip=True) if heading else "")
        if not section:
            continue
        header = [th.get_text(" ", strip=True) for th in table.find("tr").find_all(["th", "td"])]
        col = {name: i for i, name in enumerate(header)}
        for tr in table.find_all("tr")[1:]:
            cells = tr.find_all("td")
            link = cells[0].find("a")
            if not link or len(cells) < len(header):
                continue
            members = cells[col["Members"]].find("a", title="Members") is not None
            profit_col = col.get("Effective profit", col.get("Hourly profit", col.get("Hourly Profit")))
            rows.append(
                {
                    "name": cells[0].get_text(strip=True),
                    "page": link["title"],
                    "section": section,
                    "listed_gphr": int(_num(cells[profit_col].get_text())),
                    "category": cells[col["Category"]].get_text(strip=True),
                    "intensity": cells[col["Intensity"]].get_text(strip=True) if "Intensity" in col else "",
                    "members": members,
                    "wilderness": _is_wilderness(link["title"], wilderness),
                }
            )
    return rows


def _minutes(text: str) -> float | None:
    m = re.search(r"Activity time\s+([\d.,]+)\s*(minute|hour|second)", text)
    if not m:
        return None
    return _num(m.group(1)) * {"minute": 1, "hour": 60, "second": 1 / 60}[m.group(2)]


def parse_method(html: str) -> dict:
    """Inputs/outputs of a guide page as per-hour quantities and values.

    `per_action` is the amount per kill/action (per-kill pages) or per run (recurring pages), else None.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table", class_="mmg-table")
    recurring = table is None
    if recurring:
        table = next((t for t in soup.find_all("table", class_="wikitable") if t.select_one(".mmg-itemline")), None)
        if table is None:
            raise ValueError("no inputs/outputs table on the guide page")
    per_kill = not recurring and "mmg-isperkill" in table["class"]
    scale = 1.0
    if recurring:
        minutes = _minutes(table.get_text(" ", strip=True))
        if not minutes:
            raise ValueError("recurring guide without an activity time")
        scale = 60 / minutes

    items = {"input": [], "output": []}
    for line in table.select(".mmg-itemline"):
        kind = "output" if "mmg-output" in line["class"] else "input"
        qty = line.select_one(".mmg-quantity")
        cost = line.select_one(".mmg-cost")
        names = [a.get_text(strip=True) for a in line.find_all("a") if a.get_text(strip=True)]
        value = _num(cost.get_text()) if cost else 0.0
        if cost and cost.select_one(".coins-neg"):
            value = -value
        shown_qty = _num(qty.get_text()) if qty else 1.0
        attr_qty = float(qty["data-mmg-qty"]) if qty and qty.has_attr("data-mmg-qty") else None
        items[kind].append(
            {
                "name": names[0] if names else line.get_text(" ", strip=True),
                "qty_hr": shown_qty * scale,
                "per_action": attr_qty if per_kill else shown_qty if recurring else None,
                "value_hr": value * scale,
            }
        )
    ratios = [x["qty_hr"] / x["per_action"] for x in items["output"] if per_kill and x["per_action"] and x["qty_hr"] >= 10]
    return {**items, "recurring": recurring, "actions_hr": median(ratios) if ratios else None}
