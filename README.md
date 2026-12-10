# osrs-money-consistency

**Live page: https://theholywaffle.github.io/osrs-money-consistency/**

Re-ranks every method in the [OSRS money making guides](https://oldschool.runescape.wiki/w/Money_making_guide) by how much they pay without relying on rare drops.

For each method it reads the guide's per-hour inputs and outputs from the wiki API, then simulates 50k sessions (1, 10 and 50 hours) with every rare output as a Poisson drop. It reports the 10th-percentile and median gp/hr, a "no-luck floor", and how many hours it takes for your real average to settle near the wiki's figure.

```sh
uv sync
uv run mmg-serve          # http://127.0.0.1:8765 — "Regenerate data" re-fetches the wiki
uv run mmg-refresh        # same refresh from the CLI (all ~530 methods, about a minute)
uv run mmg-refresh --until "Killing Vorkath (Dragon hunter lance)"   # only the hourly table down to this method
```

Results are written to `data/results.json`. Each full refresh also adds that day's wiki EV, main-list gp/hr and no-luck floor per method to `data/history.json` (a same-day refresh replaces the snapshot); the page charts it as the Trend column and in each method's detail row. Wilderness methods are detected from the Wilderness group of the wiki's money making navbox.

Every Monday [a GitHub Actions workflow](.github/workflows/deploy.yml) runs `mmg-refresh`, commits the new `data/results.json` and `data/history.json` and redeploys the page with `mmg-export --site`. Pushes to `main` redeploy from the committed data. To refresh sooner, run the workflow from the Actions tab. On the live page your marks and filters are saved in your browser only.
