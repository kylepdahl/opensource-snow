"""Fit snow-to-liquid ratio vs daily mean temp from Wasatch SNOTEL data."""
import json, urllib.request, datetime as dt
U=('https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=1308:UT:SNTL,766:UT:SNTL,366:UT:SNTL,814:UT:SNTL,628:UT:SNTL'
   '&elements=SNWD,PREC,TAVG&duration=DAILY&beginDate=2010-10-01&endDate=2026-05-01')
rows=[]
for st in json.load(urllib.request.urlopen(U,timeout=120)):
    v={e['stationElement']['elementCode']:{x['date']:x.get('value') for x in e['values']} for e in st['data']}
    for d,t in v.get('TAVG',{}).items():
        day=dt.date.fromisoformat(d); n=str(day+dt.timedelta(1))
        a,b,p,q=v['SNWD'].get(d),v['SNWD'].get(n),v['PREC'].get(d),v['PREC'].get(n)
        if day.month not in (11,12,1,2,3,4) or None in (t,a,b,p,q): continue
        liq,gain=q-p,b-a
        # real storm days only; drop sensor spikes
        if not (0.3<=liq<=6) or gain<-10 or gain>40 or gain/liq>35: continue
        rows.append((day,t,liq,max(gain,0),a))
BINS=[(-99,12),(12,18),(18,22),(22,26),(26,30),(30,34),(34,99)]
def fit(data):
    pts=[]
    for lo,hi in BINS:
        r=[x for x in data if lo<=x[1]<hi]
        if r: pts.append([round(sum(x[1] for x in r)/len(r),1), round(sum(x[3] for x in r)/sum(x[2] for x in r),1), len(r)])
    return pts
def curve(pts,t):
    if t<=pts[0][0]: return pts[0][1]
    for a,b in zip(pts,pts[1:]):
        if t<=b[0]: return a[1]+(b[1]-a[1])*(t-a[0])/(b[0]-a[0])
    return pts[-1][1]
cut=dt.date(2022,10,1)
train=[x for x in rows if x[0]<cut]; test=[x for x in rows if x[0]>=cut]
m=fit(train)
OLD=[(0,13),(10,16),(18,18),(24,15),(28,12),(32,8),(35,0)]
print('days',len(rows),'train',len(train),'test',len(test))
for name,f in [('fitted',lambda t:curve(m,t)),('old hand curve',lambda t:curve(OLD,t)),('flat 10:1',lambda t:10)]:
    e=[f(x[1])*x[2]-x[3] for x in test]
    print(f'{name}: mean abs error {sum(map(abs,e))/len(e):.2f} in, bias {sum(e)/len(e):+.2f} in')
print('final [temp, ratio, n]:',fit(rows))
for lim in (20,30,50):
    print(f'starting depth under {lim}in:',fit([x for x in rows if x[4]<lim]))
