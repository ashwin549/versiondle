# Versiondle

A daily Genshin Impact version guessing game. Identify the patch from Spiral Abyss enemies, new events, key art, region, and featured 5-star characters.

## How it works

- A new puzzle drops every day at midnight UTC
- 5 hints are revealed progressively (hardest → easiest)
- Each wrong guess automatically reveals the next hint
- You get 6 wrong guesses max

## Tech

Pure static site — no build step. Just `index.html` fetching `data/versions.json`.

## Data

Version data is obtained from the [Genshin Impact Wiki](https://genshin-impact.fandom.com):

- `scrape.py` — scrapes poster art, abyss floor 12 enemies, release dates, names
- `scrape_events.py` — scrapes the "New Events" section for each version

Both write into `data/versions.json`, which the frontend fetches at runtime.

## Auto-updates

A GitHub Action (`.github/workflows/update-data.yml`) runs every Sunday to re-scrape the wiki and commit any new data. Netlify auto-deploys on push.
