#!/usr/bin/env python3
"""Cold Smoke step 2: correct the models' water forecast using Alta's measured new water (Collins plot, 9,700 ft).
Alta sits where the models' smoothed terrain under-forecasts orographic precipitation, so the multiplier should come out above 1."""
import datetime as dt, json, pathlib, sys, urllib.request
import coldsmoke_fit as cf
HERE = pathlib.Path(__file__).resolve().parent
alta = json.loads((HERE / 'alta_history.json').read_text())
CACHE = HERE / 'alta_forecasts.json'
if CACHE.exists():
    f = json.loads(CACHE.read_text())
else:
    url = ('https://historical-forecast-api.open-meteo.com/v1/forecast?latitude=40.575&longitude=-111.636&elevation=2945'
           f'&start_date={cf.START}&end_date={cf.END}&daily=precipitation_sum&models={",".join(cf.MODELS)}&timezone=America/Denver&precipitation_unit=inch')
    f = cf.fetch(url)['daily']; CACHE.write_text(json.dumps(f))
rs = []
for i, t in enumerate(f['time']):
    day = dt.date.fromisoformat(t)
    nxt = str(day + dt.timedelta(1))  # Alta's report on the next morning covers this day
    x = [f['precipitation_sum_' + k][i] for k in cf.MODELS]
    if day.month in (11, 12, 1, 2, 3, 4) and nxt in alta and None not in x:
        rs.append(('alta', day, x, alta[nxt][1]))
train = [r for r in rs if r[1] < cf.SPLIT]; test = [r for r in rs if r[1] >= cf.SPLIT]
print(f'{len(rs)} days ({len(train)} train, {len(test)} test); Alta measured {sum(r[3] for r in rs):.0f} in of water over these days')
tb = cf.blocks(train)
w = cf.nnls([b[0] for b in tb], [b[1] for b in tb])
names = list(cf.MODELS.values())
print('fitted weights for Alta water:', {n: round(v, 2) for n, v in zip(names, w)}, '| sum', round(sum(w), 2))
cands = {'Cold Smoke (fitted to Alta)': lambda x: sum(a * b for a, b in zip(w, x)),
         'Current blend': lambda x: (3 * x[0] + x[1] + 2 * x[2]) / 6,
         'NBM alone': lambda x: x[0], 'ECMWF alone': lambda x: x[1], 'GFS/HRRR': lambda x: x[2]}
print('\nHELD-OUT TEST, Alta water (5-day totals; positive bias = forecast too wet):')
for n, fn in cands.items():
    print(f'  {n:30s} {cf.score(test, fn)}')
json.dump({'alta_water_weights': dict(zip(names, w))}, open(HERE / 'coldsmoke_alta_weights.json', 'w'), indent=1)
