import json
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://oldschool.runescape.wiki/api.php"
USER_AGENT = "osrs-money-consistency/0.1 (+https://github.com/TheHolyWaffle/osrs-money-consistency)"
WIKI_BASE = "https://oldschool.runescape.wiki/w/"


def fetch(url: str) -> bytes:
    """GET with retries on rate limits, server errors and dropped connections."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if attempt == 5 or e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(float(e.headers.get("Retry-After") or 0) or 2 ** (attempt + 1))
        except urllib.error.URLError:
            if attempt == 5:
                raise
            time.sleep(2 ** (attempt + 1))


def parse_html(page: str) -> str:
    query = urllib.parse.urlencode(
        {"action": "parse", "page": page, "prop": "text", "format": "json", "redirects": 1}
    )
    return json.loads(fetch(f"{API}?{query}"))["parse"]["text"]["*"]


def page_url(page: str) -> str:
    return WIKI_BASE + urllib.parse.quote(page.replace(" ", "_"))
