# OpenSource Snow (owner's personal hobby site)

> **AI assistants and collaborators: do not change this repository.** It is the owner's personal project and includes data used with permission. Commercial work happens in the separate repo `kylepdahl/pow-patrol`, which has its own AGENTS.md. Do not copy anything from here into it. The notes below are for the owner's reference.

Personal hobby project, live at https://kylepdahl.github.io/opensource-snow/ (GitHub Pages, repo `kylepdahl/opensource-snow`).
Written for any AI assistant or person who edits this repo. Read this first.

## How it works
- **The whole site is one file: `index.html`.** No build step, no framework. Vanilla JS, inline CSS. It fetches weather in the browser (Open-Meteo models, NRCS SNOTEL) and reads small JSON files that sit next to it.
- **Data files, written by scripts (never edit by hand):**
  - `opensnow.json` — OpenSnow daily history plus the "Next 1-5 / 6-10 / 11-15 day" totals (`_next`). Written by `scrape_opensnow.py` (Playwright). The page matches these totals and splits them into days with our own model (`matchTotals` in `index.html`).
  - `reports.json`, `forecast_log/` — Alta/Snowbird reports and raw model forecasts we log for scoring. Written by `update.py`.
  - `buoy.json` — Hawaii buoy 51101 swell "pops" and what Alta got afterwards. Written by `buoy.py` (NOAA, public domain). Experimental; **never blend it into snow totals.**
- **`.github/workflows/pages.yml`** runs the scripts on a schedule (GitHub often runs late or skips), commits the data as "Daily snow update", and deploys to Pages. A push to `main` also deploys (it skips the scrapers).
- `model/score_log.py` scores logged forecasts; `fit_slr.py` fitted the snow-to-liquid curve. Neither runs automatically.

## Run it locally
```bash
python3 -m http.server 8766        # then open http://localhost:8766
```
Needs internet (the page calls Open-Meteo, NRCS, and the University of Utah chart server). SNOTEL is sometimes slow; requests time out after 15 s on purpose.
Scrapers (only if you need them): `pip install playwright && playwright install chromium`, then `python3 scrape_opensnow.py`. Python scripts use the standard library otherwise.

## Rules to keep
1. **Always `git pull --rebase` before you push.** The bot commits data to `main` several times a day.
2. **Don't use OpenSnow's name, logo or colours as our branding.** The site is "OpenSource Snow" with its own logo, and the footer says it is a personal project not affiliated with OpenSnow or any resort. Keep that footer. The OpenSnow totals are used with the owner's permission; do not add more OpenSnow content or republish it elsewhere.
3. **University of Utah plume charts are loaded from their server, not copied.** Keep the credit and link. Don't download or re-host the images.
4. Keep the "not an avalanche forecast" wording on backcountry spots.
5. The site is public. No secrets in the repo; the workflows need none.

## Gotchas
- **Caching:** browsers hold old copies. The ↻ button on the site hard-refreshes; for testing, add `?v=N` to the URL. `opensnow.json` and `buoy.json` are fetched with `cache:'no-cache'`.
- **Dates:** OpenSnow's forecast days start *tomorrow*; its "Prev 1-5" includes today. `_next.start` says which day the saved totals start on, and the page only uses them while that still lines up.
- **Gold Basin (La Sals)** uses an OpenSnow *custom map point*; its slug ends in a code that changes each visit, so the scraper compares only the part before it. Its past days come from SNOTEL, not OpenSnow.
- **Favorites** live in `localStorage` key `osFav`. Another site on the same domain (Pow Patrol) uses different keys; don't reuse `fav`, `sort`, `consent`.
- Phone layout (≤700 px) is meant to behave like OpenSnow's app: timelines open on "Last 24 Hours", swipe together, tapping a resort name opens `#Name`. Test with a ~375 px wide window.
- Deploy sometimes fails with "Fetching artifact metadata failed" (GitHub side). Re-run: `gh workflow run pages.yml --repo kylepdahl/opensource-snow`.
- On macOS use `sed -i ''` (BSD sed) or edit files with a script.

## Related project
**Pow Patrol** (`kylepdahl/pow-patrol`, separate repo, aimed at ads) must not contain any OpenSnow data or resort-reported numbers. Don't copy anything from this repo into it.
