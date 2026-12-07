#!/usr/bin/env python3
"""Save OpenSnow's daily snowfall (last 15 days) for the tracked resorts into opensnow.json.
Needs: pip install playwright && playwright install chromium. Exits 1 if the data looks wrong."""
import datetime as dt, json, pathlib, sys
from playwright.sync_api import sync_playwright

SLUGS = {'Alta': 'alta', 'Snowbird': 'snowbird', 'Brighton': 'brighton', 'Solitude': 'solitude',
         'Park City': 'parkcity', 'Deer Valley': 'deervalley', 'Snowbasin': 'snowbasin',
         'Sundance': 'sundance', 'Beaver Mountain': 'beavermountain', 'Brian Head': 'brianhead',
         'Big Sky': 'bigsky', 'Jackson Hole': 'jacksonhole', 'Palisades Tahoe': 'palisadestahoe',
         'Mammoth Mountain': 'mammothmountain', 'Arapahoe Basin': 'arapahoebasin', 'Winter Park': 'winterpark',
         'Copper Mountain': 'copper', 'Aspen Snowmass': 'snowmass',
         'Steamboat': 'steamboat',
         # custom map point on OpenSnow (their link, no login); the trailing code in the slug changes per visit
         'Gold Basin (La Sals)': 'spanish-valley-ut-us@-109.2683,38.4697-q8s2kv'}
MIN_OK = 15  # resorts that must load, or we keep the old file
OUT = pathlib.Path(__file__).resolve().parent / 'opensnow.json'

# The page draws charts from a list of daily values kept on the chart's Vue component
READ = """(slug) => {
  for (const cv of document.querySelectorAll('canvas')) {
    const c = cv.__vueParentComponent;
    const st = c && c.setupState;
    const base = s => s.includes('@') ? s.replace(/-[a-z0-9]+$/, '') : s;
    if (st && st.forecasts && st.forecasts.length && c.props.location && base(c.props.location.slug) === base(slug))
      return st.forecasts.map(f => [f.display_at.slice(0, 10), f.precip_snow]);
  }
  return null;
}"""

# OpenSnow's own "Next 1-5 / 6-10 / 11-15 Days" totals, kept so we can compare them with the models and what fell
WINDOWS = """() => [...document.querySelectorAll('h2')]
  .filter(e => /^Next \\d+-\\d+ Days$/.test(e.textContent.trim()))
  .map(e => parseInt(e.nextElementSibling && e.nextElementSibling.textContent))"""
windows = {}
found, problems = {}, []
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_context(viewport={'width': 1280, 'height': 900}).new_page()
    for name, slug in SLUGS.items():
        try:
            page.goto(f'https://opensnow.com/location/{slug}/snow-summary' + ('?is_custom=true' if '@' in slug else ''), wait_until='domcontentloaded', timeout=60000)
            page.wait_for_function(f'({READ})("{slug}") !== null', timeout=30000)
            rows = page.evaluate(READ, slug)
            days = {d: v for d, v in rows if isinstance(v, (int, float))}
            if len(days) < (1 if '@' in slug else 12):  # custom points have a short history
                raise ValueError(f'only {len(days)} days')
            found[name] = days
            try:
                w = page.evaluate(WINDOWS)
                if len(w) == 3 and all(isinstance(x, int) for x in w):
                    windows[name] = w
            except Exception:
                pass  # the window totals are a bonus; the daily history is what matters
            print(f'{name}: {len(days)} days, last {max(days)}={days[max(days)]}')
        except Exception as e:
            problems.append(f'{name}: {e}')
            print(f'{name} FAILED: {e}')
    browser.close()

if len(found) < MIN_OK:
    print(f'Only {len(found)}/{len(SLUGS)} resorts loaded; leaving opensnow.json unchanged', file=sys.stderr)
    sys.exit(1)

saved = json.loads(OUT.read_text()) if OUT.exists() else {}
cutoff = str(dt.date.today() - dt.timedelta(days=30))
for name, days in found.items():
    merged = {**saved.get(name, {}), **days}  # new values win, older days are kept
    saved[name] = dict(sorted((d, v) for d, v in merged.items() if d >= cutoff))
saved['_updated'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
# OpenSnow's next 1-5 / 6-10 / 11-15 day totals; the site matches these and splits them by day with our model.
# Their forecast starts the day after the last history day.
if windows:
    start = dt.date.fromisoformat(max(max(d) for d in found.values())) + dt.timedelta(days=1)
    saved['_next'] = {'start': str(start), 'updated': saved['_updated'], 'resorts': windows}
OUT.write_text(json.dumps(saved, separators=(',', ':')))
print('saved', len(found), 'resorts')

# append today's OpenSnow forecast totals to the log (one entry per run)
log_path = OUT.parent / 'forecast_log' / 'opensnow_windows.json'
log_path.parent.mkdir(exist_ok=True)
log = json.loads(log_path.read_text()) if log_path.exists() else {}
if windows:
    log[dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d_%H%M')] = windows
    log_path.write_text(json.dumps(log, indent=1, sort_keys=True))
    print('logged OpenSnow forecast totals for', len(windows), 'resorts')
