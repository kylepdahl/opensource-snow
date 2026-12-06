#!/usr/bin/env python3
"""Cold Smoke, first draft: learn how to blend and correct weather-model precipitation for the Wasatch.

Truth: daily liquid precipitation measured at SNOTEL stations (Nov-Apr).
Inputs: what NBM, ECMWF, HRRR and GFS forecast at each station (Open-Meteo's archive of past forecasts).
Trains on winter 2024-25, tests on everything after, and compares against simple alternatives.
Pure Python, no extra packages.
"""
import datetime as dt, json, urllib.request, pathlib, sys

STATIONS = ['1308:UT:SNTL', '766:UT:SNTL', '366:UT:SNTL', '814:UT:SNTL', '628:UT:SNTL', '1300:UT:SNTL']
MODELS = {'ncep_nbm_conus': 'NBM', 'ecmwf_ifs025': 'ECMWF', 'gfs_hrrr': 'HRRR', 'gfs_seamless': 'GFS'}
START, END = '2024-10-08', '2026-12-05'   # NBM's archive starts Oct 2024
SPLIT = dt.date(2025, 9, 1)               # train before, test after
CACHE = pathlib.Path(__file__).resolve().parent / 'cache.json'

def fetch(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'snow-hobby-script'}), timeout=120))

def load():
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    meta = {s['stationTriplet']: s for s in fetch('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?stationTriplets=*:UT:SNTL')}
    data = {}
    for st in STATIONS:
        m = meta[st]
        obs = fetch(f'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets={st}&elements=PREC&duration=DAILY&beginDate={START}&endDate=2026-12-06')[0]['data'][0]['values']
        prec = {v['date']: v.get('value') for v in obs}
        url = (f"https://historical-forecast-api.open-meteo.com/v1/forecast?latitude={m['latitude']}&longitude={m['longitude']}"
               f"&elevation={m['elevation'] * 0.3048:.0f}&start_date={START}&end_date={END}&daily=precipitation_sum&models={','.join(MODELS)}"
               '&timezone=America/Denver&precipitation_unit=inch')
        f = fetch(url)['daily']
        data[st] = {'name': m['name'], 'prec': prec, 'time': f['time'], **{k: f['precipitation_sum_' + k] for k in MODELS}}
        print('loaded', m['name'])
    CACHE.write_text(json.dumps(data))
    return data

def rows(data):
    out = []
    for st, d in data.items():
        for i, t in enumerate(d['time']):
            day = dt.date.fromisoformat(t)
            if day.month not in (11, 12, 1, 2, 3, 4):
                continue
            a, b = d['prec'].get(t), d['prec'].get(str(day + dt.timedelta(1)))
            x = [d[k][i] for k in MODELS]
            if a is None or b is None or None in x or not 0 <= b - a <= 8:
                continue
            out.append((st, day, x, b - a))
    return out

def nnls(X, y, iters=3000):
    """Non-negative least squares by coordinate descent (few columns, so this is plenty)."""
    n, p = len(X), len(X[0])
    w = [0.0] * p
    r = list(y)
    for _ in range(iters):
        for j in range(p):
            num = sum(X[i][j] * (r[i] + X[i][j] * w[j]) for i in range(n))
            den = sum(X[i][j] ** 2 for i in range(n)) or 1
            new = max(0.0, num / den)
            if new != w[j]:
                for i in range(n):
                    r[i] += X[i][j] * (w[j] - new)
                w[j] = new
    return w

def five_day(rs, f):
    """Sum predictions and truth over consecutive 5-day blocks per station."""
    by = {}
    for st, day, x, y in rs:
        by.setdefault(st, []).append((day, f(x), y))
    pairs = []
    for series in by.values():
        series.sort()
        for i in range(0, len(series) - 4):
            blk = series[i:i + 5]
            if (blk[-1][0] - blk[0][0]).days == 4 and i % 5 == 0:
                pairs.append((sum(b[1] for b in blk), sum(b[2] for b in blk)))
    return pairs

def blocks(rs):
    """Non-overlapping 5-day sums of each model's forecast and of the measured water, per station."""
    by, out = {}, []
    for st, day, x, y in rs:
        by.setdefault(st, []).append((day, x, y))
    for series in by.values():
        series.sort()
        for i in range(0, len(series) - 4, 5):
            blk = series[i:i + 5]
            if (blk[-1][0] - blk[0][0]).days == 4:
                out.append(([sum(b[1][j] for b in blk) for j in range(len(MODELS))], sum(b[2] for b in blk)))
    return out

def score(rs, f):
    daily = [(f(x), y) for _, _, x, y in rs]
    five = five_day(rs, f)
    mae = lambda p: sum(abs(a - b) for a, b in p) / len(p)
    bias = lambda p: sum(a - b for a, b in p) / len(p)
    return f"daily MAE {mae(daily):.2f} bias {bias(daily):+.2f} | 5-day MAE {mae(five):.2f} bias {bias(five):+.2f}"

if __name__ == '__main__':
    rs = rows(load())
    train = [r for r in rs if r[1] < SPLIT]
    test = [r for r in rs if r[1] >= SPLIT]
    print(f'{len(rs)} station-days ({len(train)} train, {len(test)} test)')
    # fit on 5-day totals: day-to-day timing misses otherwise make the fit shrink every forecast
    tb = blocks(train)
    X = [b[0] for b in tb]; y = [b[1] for b in tb]
    w = nnls(X, y)
    names = list(MODELS.values())
    print('Cold Smoke weights (water-in-inches multipliers):', {n: round(v, 2) for n, v in zip(names, w)})
    cs = lambda x: sum(a * b for a, b in zip(w, x))
    cands = {
        'Cold Smoke (fitted)': cs,
        'Current blend (NBM 3, HRRR 2, ECMWF 1)': lambda x: (3 * x[0] + x[1] + 2 * x[2]) / 6,
        'Equal average NBM/ECMWF/HRRR': lambda x: (x[0] + x[1] + x[2]) / 3,
        'NBM alone': lambda x: x[0], 'ECMWF alone': lambda x: x[1], 'HRRR alone': lambda x: x[2], 'GFS alone': lambda x: x[3],
    }
    print('\nHELD-OUT TEST (after Sep 2025):')
    for n, f in cands.items():
        print(f'  {n:42s} {score(test, f)}')
    print('\nSame models on the training period:')
    for n in ('Cold Smoke (fitted)', 'Current blend (NBM 3, HRRR 2, ECMWF 1)'):
        print(f'  {n:42s} {score(train, cands[n])}')
    json.dump({'weights': dict(zip(names, w)), 'train_rows': len(train), 'test_rows': len(test)}, open(pathlib.Path(__file__).with_name('coldsmoke_weights.json'), 'w'), indent=1)
