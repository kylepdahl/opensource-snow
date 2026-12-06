#!/usr/bin/env python3
"""End to end: forecast water x water correction x snow ratio, scored against Alta's measured new snow in 5-day blocks."""
import datetime as dt, json, pathlib
import coldsmoke_fit as cf, slr_fit as sf
HERE = pathlib.Path(__file__).resolve().parent
alta = sf.alta; wx = sf.wx
f = json.loads((HERE / 'alta_forecasts.json').read_text())
blend = lambda x: (3 * x[0] + x[1] + 2 * x[2]) / 6
days = []
for i, t in enumerate(f['time']):
    day = dt.date.fromisoformat(t); nxt = str(day + dt.timedelta(1))
    x = [f['precipitation_sum_' + k][i] for k in cf.MODELS]; w = wx.get(t)
    if day.month in (11, 12, 1, 2, 3, 4) and nxt in alta and None not in x and w and None not in w:
        days.append((day, blend(x), w[0], w[2], alta[nxt][0]))
train = [d for d in days if d[0] < cf.SPLIT]; test = [d for d in days if d[0] >= cf.SPLIT]
# water correction: one multiplier, from the training winter
k_train = sum(sf.interp(sf.pts, d[2]) * d[1] for d in train)
k = sum(d[4] for d in train) / k_train
print(f'training winter: blend water x fitted ratio gives {k_train:.0f} in vs {sum(d[4] for d in train):.0f} in measured -> multiplier {k:.2f}')
def five(rows, g):
    out = []
    rows = sorted(rows)
    for i in range(0, len(rows) - 4, 5):
        b = rows[i:i + 5]
        if (b[-1][0] - b[0][0]).days == 4: out.append((sum(g(d) for d in b), sum(d[4] for d in b)))
    return out
methods = {
    'Cold Smoke v0.1 (water x%.2f, fitted ratio)' % k: lambda d: d[1] * k * sf.interp(sf.pts, d[2]),
    'Fitted ratio, no water correction': lambda d: d[1] * sf.interp(sf.pts, d[2]),
    'Current site (hand curve + wind)': lambda d: d[1] * sf.old((d[0], d[2], d[3], 0, 0)),
}
print(f'\nHELD-OUT TEST: {len(test)} days since Oct 2025+. 5-day new snow at Alta (inches), forecast water -> snow')
for n, g in methods.items():
    p = five(test, g)
    print(f'  {n:46s} miss {sum(abs(a-b) for a,b in p)/len(p):.1f} | bias {sum(a-b for a,b in p)/len(p):+.1f} | total {sum(a for a,b in p)/sum(b for a,b in p):.2f}x observed')
