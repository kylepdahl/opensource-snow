#!/usr/bin/env python3
"""Run once a day: save resort snow reports (reports.json) and raw model forecasts (forecast_log/)."""
import datetime as dt, html, json, pathlib, re, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'snow-hobby-script'})
    return urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'replace')

def alta():
    page = html.unescape(get('https://www.alta.com/weather'))
    m = re.search(r'"dated_at":"([^"]+)","last12":"[^"]*","last24":"([^"]*)","base_depth":"([^"]*)",'
                  r'"storm_total":"[^"]*","year_to_date":"([^"]*)"', page)
    if not m:
        raise ValueError('Alta page format changed')
    when, last24, base, season = m.groups()
    return {when[:10]: {'time': when[:16], 'snow24': float(last24), 'base': float(base), 'season': float(season)}}

def snowbird():
    out = {}
    for r in json.loads(get('https://api.snowbird.com/api/v1/dor/drupal/snow-reports?sort=date&direction=desc')):
        # newest first, so keep the first report seen for each date
        out.setdefault(r['date'][:10], {'time': r['date'][:16], 'snow24': r['computed']['24_hour'],
                                       'base': r['base_depth'], 'season': r['computed']['total']})
    return out

path = ROOT / 'reports.json'
saved = json.loads(path.read_text()) if path.exists() else {}
for name, fetch in (('Alta', alta), ('Snowbird', snowbird)):
    try:
        new = fetch()
        saved.setdefault(name, {}).update(new)
        latest = max(new)
        print(name, new[latest])
    except Exception as e:
        print(name, 'failed:', e)
path.write_text(json.dumps(saved, indent=1, sort_keys=True))

# Raw hourly model output, so any snow ratio can be scored against reports later.
# One request for every resort (GitHub's shared servers get rate-limited if we send many), retried if throttled.
import time, urllib.error
log = ROOT / 'forecast_log'
log.mkdir(exist_ok=True)
stamp = dt.datetime.now().strftime('%Y-%m-%d_%H%M')
SPOTS = (('Alta', 40.579, -111.632, 3200), ('Snowbird', 40.570, -111.655, 3200),
         ('Brighton', 40.595, -111.585, 3000), ('Solitude', 40.615, -111.592, 3000),
         ('Park City', 40.622, -111.535, 2900), ('Deer Valley', 40.622, -111.490, 2750),
         ('Snowbasin', 41.199, -111.870, 2700), ('Sundance', 40.380, -111.600, 2400),
         ('Beaver Mountain', 41.968, -111.544, 2600), ('Brian Head', 37.693, -112.850, 3200),
         ('Big Sky', 45.278, -111.440, 2900), ('Jackson Hole', 43.597, -110.848, 2900),
         ('Palisades Tahoe', 39.190, -120.265, 2500), ('Mammoth Mountain', 37.640, -119.035, 3200),
         ('Arapahoe Basin', 39.634, -105.871, 3600), ('Winter Park', 39.865, -105.777, 3300),
         ('Copper Mountain', 39.480, -106.155, 3500), ('Aspen Snowmass', 39.190, -106.965, 3400),
         ('Steamboat', 40.455, -106.76, 3000), ('Gold Basin (La Sals)', 38.480, -109.260, 3200))
url = ('https://api.open-meteo.com/v1/forecast?latitude=' + ','.join(str(s[1]) for s in SPOTS) +
       '&longitude=' + ','.join(str(s[2]) for s in SPOTS) + '&elevation=' + ','.join(str(s[3]) for s in SPOTS) +
       '&hourly=precipitation,temperature_2m,wind_speed_10m,snowfall'
       '&models=ncep_nbm_conus,ecmwf_ifs025,gfs_hrrr,gfs_seamless,icon_seamless,gem_seamless'
       '&forecast_days=15&timezone=America/Denver&precipitation_unit=inch'
       '&temperature_unit=fahrenheit&wind_speed_unit=mph')
for attempt in range(5):
    try:
        results = json.loads(get(url))
        for (name, *_), data in zip(SPOTS, results):
            (log / f'{stamp}_{name.replace(" ", "")}.json').write_text(json.dumps(data))
        print('forecasts saved for', len(SPOTS), 'resorts')
        break
    except urllib.error.HTTPError as e:
        print('forecast request failed:', e, '- retrying' if attempt < 4 else '- giving up')
        time.sleep(30 * (attempt + 1))
