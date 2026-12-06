#!/usr/bin/env python3
"""Fit the snow-to-liquid ratio from Alta's measured daily new snow and new water (23 seasons) plus the day's temperature and wind."""
import datetime as dt, json, pathlib, urllib.request
HERE = pathlib.Path(__file__).resolve().parent
alta = json.loads((HERE / 'alta_history.json').read_text())
CACHE = HERE / 'alta_weather.json'

def weather():
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    out = {}
    for y in range(2005, 2027, 3):
        url = ('https://archive-api.open-meteo.com/v1/archive?latitude=40.575&longitude=-111.636&elevation=2945'
               f'&start_date={y}-10-01&end_date={min(y + 3, 2026)}-12-05&daily=temperature_2m_mean,temperature_2m_min,wind_speed_10m_mean'
               '&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=America/Denver')
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'snow-hobby-script'}), timeout=120))['daily']
        for i, t in enumerate(d['time']):
            out[t] = [d['temperature_2m_mean'][i], d['temperature_2m_min'][i], d['wind_speed_10m_mean'][i]]
    CACHE.write_text(json.dumps(out))
    return out

wx = weather()
rows = []
for d, (snow, water) in alta.items():
    # reported_at is the morning of the report, so it covers the previous calendar day's weather
    day = (dt.date.fromisoformat(d) - dt.timedelta(1)).isoformat()
    w = wx.get(day)
    if w and None not in w and water >= 0.25 and snow > 0:
        rows.append((dt.date.fromisoformat(d), w[0], w[2], snow, water))
SPLIT = dt.date(2022, 10, 1)
train = [r for r in rows if r[0] < SPLIT]; test = [r for r in rows if r[0] >= SPLIT]
print(f'{len(rows)} storm days with water >= 0.25" ({len(train)} train, {len(test)} test); overall ratio {sum(r[3] for r in rows)/sum(r[4] for r in rows):.1f}:1')

BINS = [(-99, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 34), (34, 99)]
def fit(data):
    pts = []
    for lo, hi in BINS:
        r = [x for x in data if lo <= x[1] < hi]
        if len(r) >= 8:
            pts.append((sum(x[1] for x in r) / len(r), sum(x[3] for x in r) / sum(x[4] for x in r), len(r)))
    return pts
def interp(pts, t):
    if t <= pts[0][0]: return pts[0][1]
    for a, b in zip(pts, pts[1:]):
        if t <= b[0]: return a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0])
    return pts[-1][1]
pts = fit(train)
print('\nfitted ratio by mean temp (F):', [(round(a), round(b, 1), n) for a, b, n in pts])

# wind effect: is the ratio lower on windy days, at the same temperature?
fitted = lambda r: interp(pts, r[1])
calm = [r for r in train if r[2] < 6]; windy = [r for r in train if r[2] >= 12]
for name, grp in (('calm (<6 mph)', calm), ('windy (12+ mph)', windy)):
    if len(grp) > 15:
        print(f'  {name}: observed/predicted snow = {sum(r[3] for r in grp)/sum(fitted(r)*r[4] for r in grp):.2f} (n={len(grp)})')
wind_adj = 1.0
if len(windy) > 15 and len(calm) > 15:
    wind_adj = (sum(r[3] for r in windy) / sum(fitted(r) * r[4] for r in windy))

OLD = [(0, 13), (10, 16), (18, 18), (24, 15), (28, 12), (32, 8), (35, 0)]
def old(r):
    t, wind = r[1], r[2]
    if t <= OLD[0][0]: v = OLD[0][1]
    elif t >= OLD[-1][0]: v = 0
    else:
        for (a, x), (b, y) in zip(OLD, OLD[1:]):
            if t <= b: v = x + (y - x) * (t - a) / (b - a); break
    return v * (1 - min(.3, max(0, wind - 15) * .012))
cands = {'Fitted to Alta data': lambda r: fitted(r), 'My hand-set curve': old, 'Flat 10:1': lambda r: 10, 'Flat 13:1': lambda r: 13}
print('\nHELD-OUT TEST (storm days since Oct 2022): predicted new snow from the measured water')
for n, f in cands.items():
    e = [f(r) * r[4] - r[3] for r in test]
    print(f'  {n:22s} mean miss {sum(map(abs, e))/len(e):.1f} in | bias {sum(e)/len(e):+.1f} in | total {sum(f(r)*r[4] for r in test)/sum(r[3] for r in test):.2f}x observed')
json.dump({'points': [(round(a, 1), round(b, 2)) for a, b, n in pts], 'windy_factor': round(wind_adj, 2)}, open(HERE / 'slr_curve.json', 'w'))
