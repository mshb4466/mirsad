import sys, re, datetime; sys.path.insert(0, ".")
import yfinance as yf, gamma as gm, assets as A
print("OUT yf", yf.__version__)
for s in ("NQ=F", "QQQ", "GC=F", "GLD", "CL=F", "USO", "EURUSD=X", "FXE", "ES=F", "^GSPC", "SPY", "NDX", "^NDX"):
    for per in ("5d", "1d"):
        try:
            h = yf.Ticker(s).history(period=per, interval="1m", auto_adjust=False)["Close"].dropna()
            print("OUT", s, per, len(h), str(h.index[-1]) if len(h) else "", str(h.index.tz) if len(h) else "", float(h.iloc[-1]) if len(h) else "")
        except Exception as x: print("OUT", s, per, type(x).__name__, str(x)[:200])
for e in ("QQQ", "GLD", "USO", "FXE"):
    try:
        raw, _ = gm.fetch("https://cdn.cboe.com/api/global/delayed_quotes/options/%s.json" % e, tries=2)
        spot, ts, cs = gm.parse_chain(raw, re.compile(A.OPT % e))
        d = raw.get("data") if isinstance(raw, dict) else {}
        print("OUT chain", e, spot, ts, len(cs), {k: d.get(k) for k in ("current_price", "close", "prev_day_close", "last_trade_time", "bid", "ask")}, raw.get("timestamp") if isinstance(raw, dict) else type(raw))
    except Exception as x: print("OUT chain", e, type(x).__name__, str(x)[:200])
