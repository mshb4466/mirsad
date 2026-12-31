import json, urllib.request, time, datetime as d
U = {"User-Agent": "Mozilla/5.0 (mirsad-collector)"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=U), timeout=20).read()
def y(s, iv, rg, host="query1"):
    try:
        r = json.loads(get("https://%s.finance.yahoo.com/v8/finance/chart/%s?interval=%s&range=%s" % (host, s, iv, rg)))["chart"]["result"][0]
        m = r["meta"]; c = [x for x in (r["indicators"]["quote"][0].get("close") or []) if x is not None]; ts = r.get("timestamp") or []
        f = lambda x: d.datetime.fromtimestamp(x, d.timezone.utc).strftime("%d %H:%M:%S")
        print("OUT", host, s, iv, rg, len(c), f(ts[-1]) if ts else "", c[-1] if c else "", "meta", m.get("regularMarketPrice"), f(m["regularMarketTime"]), m.get("previousClose"), m.get("chartPreviousClose"), m.get("dataGranularity"))
    except Exception as x: print("OUT", host, s, iv, rg, type(x).__name__, str(x)[:120])
print("OUT now", d.datetime.now(d.timezone.utc))
for s in ("ES=F", "NQ=F", "GC=F", "CL=F", "HG=F", "TTF=F"):
    y(s, "1d", "1mo"); y(s, "1d", "1y")
y("ES=F", "1h", "1mo"); y("ES=F", "1m", "1d", "query2"); y("ES=F", "1d", "1mo", "query2"); y("SPY", "1m", "1d")
time.sleep(100)
print("OUT now", d.datetime.now(d.timezone.utc))
for s in ("ES=F", "NQ=F", "GC=F", "CL=F"): y(s, "1m", "1d")
