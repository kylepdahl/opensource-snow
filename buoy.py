#!/usr/bin/env python3
"""Buoy watch: daily wave heights at NOAA buoy 51101 (off Kauai), flag sudden jumps ("pops"),
and log what Alta got about two weeks later. Writes buoy.json. For fun and testing; not part of the forecast."""
import datetime as dt, json, pathlib, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'buoy.json'
URL = 'https://www.ndbc.noaa.gov/data/realtime2/51101.txt'
# our rule (not PowderBuoy's): peak of at least MIN_FT, at least JUMP_FT above the previous 3 days' typical height
MIN_FT, JUMP_FT, GAP_DAYS = 15, 5, 2
LEAD = (12, 16)  # a pop is checked against snow this many days later


def day(s, n):
    return str(dt.date.fromisoformat(s) + dt.timedelta(days=n))


def read_buoy():
    req = urllib.request.Request(URL, headers={'User-Agent': 'snow-hobby-site'})
    days = {}
    for line in urllib.request.urlopen(req, timeout=60).read().decode().splitlines():
        p = line.split()
        if line.startswith('#') or p[8] == 'MM':
            continue
        t = dt.datetime(*map(int, p[:5])) - dt.timedelta(hours=10)  # Hawaii time
        days.setdefault(str(t.date()), []).append(float(p[8]) * 3.28084)
    return {d: [round(max(v), 1), round(sorted(v)[len(v) // 2], 1)] for d, v in days.items()}


def find_pops(days):
    pops = []
    for d in sorted(days):
        before = [days[x][1] for x in (day(d, -1), day(d, -2), day(d, -3)) if x in days]
        if len(before) < 2:
            continue
        peak, usual = days[d][0], sum(before) / len(before)
        if peak >= MIN_FT and peak - usual >= JUMP_FT and not (pops and d <= day(pops[-1]['date'], GAP_DAYS)):
            pops.append({'date': d, 'peak': peak, 'from': day(d, LEAD[0]), 'to': day(d, LEAD[1])})
    return pops


saved = json.loads(OUT.read_text()) if OUT.exists() else {}
today = str((dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=7)).date())  # Utah date

new = read_buoy()
days = saved.get('days', {})
oldest = min(new)  # the oldest day in NOAA's 45-day file is cut off, so keep what we saved for it
days.update({d: v for d, v in new.items() if d != oldest or d not in days})

# keep Alta's daily snow for good (opensnow.json only holds 30 days)
alta = saved.get('alta', {})
opensnow = HERE / 'opensnow.json'
if opensnow.exists():
    alta.update(json.loads(opensnow.read_text()).get('Alta', {}))

pops = find_pops(days)
for p in pops:
    window = [alta.get(day(p['from'], i)) for i in range(LEAD[1] - LEAD[0] + 1)]
    p['alta'] = round(sum(window), 1) if p['to'] < today and None not in window else None

# for comparison: what an average 5-day stretch brought, so a "hit" has to beat ordinary luck
stretches = []
for d in alta:
    window = [alta.get(day(d, i)) for i in range(5)]
    if day(d, 4) < today and None not in window:
        stretches.append(sum(window))

OUT.write_text(json.dumps({
    'updated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
    'typical5': round(sum(stretches) / len(stretches), 1) if stretches else None,
    'pops': pops, 'days': dict(sorted(days.items())), 'alta': dict(sorted(alta.items())),
}, separators=(',', ':')))
print(f'buoy: {len(days)} days, {len(pops)} pops, latest {pops[-1]["date"] if pops else "none"}')
