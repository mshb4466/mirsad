import yfinance as yf, logging, sys, json, urllib.request
logging.basicConfig(level=logging.ERROR, stream=sys.stdout, format="OUT log %(message)s")
v = yf.__version__
def t(s, per, iv, **k):
    try:
        h = yf.Ticker(s).history(period=per, interval=iv, auto_adjust=False, **k)["Close"]
        n = len(h); h = h.dropna(); print("OUT", v, s, per, iv, k or "", n, len(h), str(h.index[-1]) if len(h) else "", float(h.iloc[-1]) if len(h) else "")
    except Exception as x: print("OUT", v, s, per, iv, type(x).__name__, str(x)[:160])
for iv, per in (("1m", "5d"), ("2m", "5d"), ("5m", "5d"), ("15m", "5d"), ("60m", "5d"), ("1d", "5d")): t("ES=F", per, iv)
t("ES=F", "5d", "1m", prepost=True)
for s in ("ESH27.CME", "ESH27.CME", "MES=F", "NQ=F", "GC=F", "CL=F", "NQH27.CME", "GCG27.CMX", "CLG27.NYM"): t(s, "5d", "1m"); t(s, "5d", "5m")
if len(sys.argv) > 1:
    for s in ("ES=F", "NQ=F"):
        for iv in ("1m", "5m"):
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request("https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=%s&range=1d" % (s, iv), headers={"User-Agent": "Mozilla/5.0 (mirsad-collector)"}), timeout=20))["chart"]["result"][0]
                m = r["meta"]; c = r["indicators"]["quote"][0].get("close") or []
                print("OUT raw", s, iv, len(r.get("timestamp") or []), sum(x is not None for x in c), {k: m.get(k) for k in ("regularMarketPrice", "regularMarketTime", "underlyingSymbol", "currentTradingPeriod")})
            except Exception as x: print("OUT raw", s, iv, type(x).__name__, str(x)[:200])
