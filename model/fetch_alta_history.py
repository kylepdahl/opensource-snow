#!/usr/bin/env python3
"""Download Alta's daily new snow and new water (the Collins study plot record) for every season they publish.
One-time research data for fitting the snow-to-liquid ratio; saved to alta_history.json (not published)."""
import http.cookiejar, json, pathlib, re, urllib.request

jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
op.addheaders = [('User-Agent', 'snow-hobby-script')]
page = op.open('https://www.alta.com/weather', timeout=60).read().decode()
token = re.search(r'name="csrf-token" content="([^"]+)"', page)
seasons = sorted({int(x) for x in re.findall(r'"value":(20\d{6})', page)})
print(len(seasons), 'seasons', seasons[0], '-', seasons[-1], 'token' if token else 'NO TOKEN')
out = {}
for s in seasons:
    req = urllib.request.Request('https://www.alta.com/ajax/snowfall-history', data=json.dumps({'season': s}).encode(),
        headers={'Content-Type': 'application/json', 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest',
                 'X-CSRF-TOKEN': token.group(1) if token else ''})
    for x in json.load(op.open(req, timeout=60)).get('snowfallHistory', []):
        out[x['reported_at']] = [x['new_snow'], x['new_water']]
pathlib.Path(__file__).with_name('alta_history.json').write_text(json.dumps(dict(sorted(out.items())), separators=(',', ':')))
print(len(out), 'days saved')
