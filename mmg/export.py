"""Bundle the page and current results into one static HTML file, for GitHub Pages (--site) or a Claude artifact."""

import argparse
import json
import re
from pathlib import Path

from . import history, pipeline, server

DEFAULT_OUT = pipeline.DATA_DIR / "artifact.html"
MAX_DROPS = 15
DROP_KEYS = ("name", "qty_hr", "unit", "value_hr", "rare", "random", "id")


def _slim(method: dict) -> dict:
    out = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in method.items() if k not in ("drops", "actions_hr")}
    if "drops" in method:
        out["drops"] = [
            {k: (round(d[k], 4) if isinstance(d[k], float) else d[k]) for k in DROP_KEYS if k in d}
            for d in method["drops"][:MAX_DROPS]
        ]
        out["drops_total"] = len(method["drops"])
    return out


def build(out: Path = DEFAULT_OUT, site: bool = False) -> Path:
    data = json.loads(pipeline.RESULTS.read_text())
    data["methods"] = [_slim(m) for m in data["methods"]]
    data["history"] = history.load()
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")

    html = (server.WEB_DIR / "index.html").read_text()
    if not site:
        # The artifact host supplies its own document skeleton.
        for pattern in (r"<!doctype html>\s*", r"<html[^>]*>\s*", r"</?head>\s*", r"<meta charset[^>]*>\s*",
                        r"<meta name=\"viewport\"[^>]*>\s*", r"</?body>\s*", r"</html>\s*"):
            html = re.sub(pattern, "", html, flags=re.I)
        html = html.replace("</title>", '</title>\n<meta name="claude:viewport-fit-sides" content="cover">', 1)
    html = html.replace("<script>", f"<script>window.MMG_STATIC = {payload};</script>\n<script>", 1)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--site", action="store_true", help="keep the full HTML document (for GitHub Pages)")
    args = ap.parse_args()
    path = build(args.out, args.site)
    print(f"Wrote {path} ({path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
