#!/usr/bin/env python3
"""Score the saved forecasts (forecast_log/*.json) against what was reported (opensnow.json), by lead time.
Water is each model's forecast liquid precipitation; snow uses the site's current blend, a water multiplier and a ratio curve.
Run it as the log grows:  python3 model/score_log.py"""
import collections, datetime as dt, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sf_old = None
history = json.loads((ROOT / 'opensnow.json').read_text())
CURVE = json.loads((pathlib.Path(__file__).with_name('slr_curve.json')).read_text())['points']
OLD = [(0, 13), (10, 16), (18, 18), (24, 15), (28, 12), (32, 8), (35, 0)]
def interp(pts, t):
    if t <= pts[0][0]: return pts[0][1]
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if t <= b: return x + (y - x) * (t - a) / (b - a)
    return pts[-1][1] if pts[-1][1] else 0
W = {'ncep_nbm_conus': 3, 'gfs_hrrr': 2, 'ecmwf_ifs025': 1}
def daily(h, ratio, mult=1.0):
    t = h['time']; days = collections.OrderedDict()
    for i, ts in enumerate(t):
        tot = wsum = 0
        for m, w in W.items():
            q, T = h.get(f'precipitation_{m}', [None] * len(t))[i], h.get(f'temperature_2m_{m}', [None] * len(t))[i]
            if q is not None and T is not None: tot += w * q * ratio(T); wsum += w
        if wsum: days.setdefault(ts[:10], []).append(tot / wsum * mult)
    return {d: sum(v) for d, v in days.items()}
ratios = {'site blend (hand curve)': lambda T: interp(OLD, T), 'fitted ratio': lambda T: interp(CURVE, T)}
rows = collections.defaultdict(list)
for f in sorted((ROOT / 'forecast_log').glob('2*_*.json')):
    if f.name.startswith('opensnow'): continue
    stamp, resort = f.stem.split('_', 1)[0], f.stem.split('_', 2)[2]
    name = {'ParkCity': 'Park City', 'DeerValley': 'Deer Valley', 'BeaverMountain': 'Beaver Mountain', 'BrianHead': 'Brian Head'}.get(resort, resort)
    h = json.loads(f.read_text()).get('hourly')
    if not h or name not in history: continue
    start = dt.date.fromisoformat(stamp)
    for label, ratio in ratios.items():
        d = daily(h, ratio)
        for lead in (range(0, 5), range(5, 10)):
            days = [str(start + dt.timedelta(i)) for i in lead]
            if all(x in history[name] and x in d for x in days):
                rows[(label, f'days {lead[0]+1}-{lead[-1]+1}')].append((sum(d[x] for x in days), sum(history[name][x] for x in days)))
if not rows: print('No forecast has a full window of reported snow yet; run again in a few days.')
for (label, lead), p in sorted(rows.items()):
    print(f'{label:26s} {lead:9s} n={len(p):3d} forecast {sum(a for a,b in p)/len(p):5.1f} in vs reported {sum(b for a,b in p)/len(p):5.1f} in | miss {sum(abs(a-b) for a,b in p)/len(p):.1f}')
