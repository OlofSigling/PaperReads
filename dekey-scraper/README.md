# De Key rental scraper

Checks https://www.vindjeplekbijdekey.nl/huren once a day (`.github/workflows/dekey-scraper.yml`).

- `data/listings.json` – current snapshot of all listings
- `data/history.csv` – every listing ever seen, with the date first seen
- New available listings, price changes and status changes (e.g. → verhuurd) open a GitHub issue assigned to you, which GitHub emails you about.

Run locally: `python3 dekey-scraper/scrape.py` (no dependencies).
