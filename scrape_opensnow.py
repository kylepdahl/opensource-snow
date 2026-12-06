#!/usr/bin/env python3
"""Save OpenSnow's daily snowfall (last 15 days) for Utah resorts into opensnow.json.
Needs: pip install playwright && playwright install chromium. Exits 1 if the data looks wrong."""
import datetime as dt, json, pathlib, sys
from playwright.sync_api import sync_playwright

SLUGS = {'Alta': 'alta', 'Snowbird': 'snowbird', 'Brighton': 'brighton', 'Solitude': 'solitude',
         'Park City': 'parkcity', 'Deer Valley': 'deervalley', 'Snowbasin': 'snowbasin',
         'Sundance': 'sundance', 'Beaver Mountain': 'beavermountain', 'Brian Head': 'brianhead'}
MIN_OK = 9  # resorts that must load, or we keep the old file
OUT = pathlib.Path(__file__).resolve().parent / 'opensnow.json'

# The page draws charts from a list of daily values kept on the chart's Vue component
READ = """(slug) => {
  for (const cv of document.querySelectorAll('canvas')) {
    const c = cv.__vueParentComponent;
    const st = c && c.setupState;
    if (st && st.forecasts && st.forecasts.length && c.props.location && c.props.location.slug === slug)
      return st.forecasts.map(f => [f.display_at.slice(0, 10), f.precip_snow]);
  }
  return null;
}"""

found, problems = {}, []
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_context(viewport={'width': 1280, 'height': 900}).new_page()
    for name, slug in SLUGS.items():
        try:
            page.goto(f'https://opensnow.com/location/{slug}/snow-summary', wait_until='domcontentloaded', timeout=60000)
            page.wait_for_function(f'({READ})("{slug}") !== null', timeout=30000)
            rows = page.evaluate(READ, slug)
            days = {d: v for d, v in rows if isinstance(v, (int, float))}
            if len(days) < 12:
                raise ValueError(f'only {len(days)} days')
            found[name] = days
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
OUT.write_text(json.dumps(saved, separators=(',', ':')))
print('saved', len(found), 'resorts')
