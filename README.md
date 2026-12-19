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

Results are written to `data/results.json`. Each full refresh also adds that day's wiki EV, main-list gp/hr and no-luck floor per method to `data/history.json` (a same-day refresh replaces the snapshot); the page charts it as the Trend column and in each method's detail row.

Between refreshes the page reprices every method with live Grand Exchange prices. Each refresh stores the GE price of every tradeable input and output (from the [OSRS Wiki real-time prices API](https://prices.runescape.wiki), 24-hour average of buy and sell prices). In the browser the page fetches current prices from the same API and scales each item's wiki value by how much its price moved. EV, floor, luck share and inputs are exact; the simulated percentiles are adjusted, not re-simulated. Untradeable items, drop rates and kills per hour stay as the guide had them. The Prices filter switches back to the wiki figures.

```sh
uv run mmg-backfill --weeks 53   # estimate the weeks before the first snapshot from GE price history
```

The backfill reprices each guide's current item quantities with [Weird Gloop's GE price history](https://api.weirdgloop.org/), scaling each item's wiki value by its price that week over its price at the first snapshot. Guide edits and untradeable item values aren't reflected, and the page shades those weeks as estimated. Downloads are cached in `data/backfill-cache/`. Wilderness methods are detected from the Wilderness group of the wiki's money making navbox.

Every Monday [a GitHub Actions workflow](.github/workflows/deploy.yml) runs `mmg-refresh`, commits the new `data/results.json` and `data/history.json` and redeploys the page with `mmg-export --site`. Pushes to `main` redeploy from the committed data. To refresh sooner, run the workflow from the Actions tab. On the live page your marks and filters are saved in your browser only.
