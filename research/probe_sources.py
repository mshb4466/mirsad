import yfinance as yf, statistics as st
from datetime import datetime, timezone, timedelta
print("OUT now", datetime.now(timezone.utc))
def h(s, p, i, **k):
    try: return yf.Ticker(s).history(period=p, interval=i, auto_adjust=False, **k)["Close"].dropna()
    except Exception as x: print("OUT", s, p, i, type(x).__name__); return []
for s in ("ES=F", "NQ=F", "GC=F", "CL=F"):
    for p, i in (("7d", "1m"), ("8d", "1m"), ("7d", "5m"), ("10d", "5m"), ("1mo", "5m"), ("6d", "5m")):
        x = h(s, p, i); print("OUT", s, p, i, len(x), str(x.index[-1]) if len(x) else "", round(float(x.iloc[-1]), 2) if len(x) else "")
a = h("ES=F", "7d", "5m"); b = h("^GSPC", "5d", "1m"); U = timezone.utc
B = {t.to_pydatetime().astimezone(U): float(v) for t, v in b.items()}
d = [(t.to_pydatetime().astimezone(U) + timedelta(minutes=4), float(v)) for t, v in a.items()]
d = [(t, round(v - B[t], 2)) for t, v in d if t in B]
for t, v in d[-40:]: print("OUT b", t.strftime("%d %H:%M"), v)
