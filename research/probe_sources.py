import urllib.request, json
U="Mozilla/5.0 (mirsad-collector)"
def g(u, ua=U):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=40) as r: return r.read().decode("utf-8", "replace")
    except Exception as x: return "ERR %s %s" % (type(x).__name__, getattr(x, "code", ""))
B="https://cdn.cboe.com/api/global/delayed_quotes/"
for s in "SPY QQQ GLD USO HYG IEF KRE RSP AAPL JPM _SPX _VIX _VIX3M _TNX _MOVE UUP".split():
    for p in ("quotes","charts/historical","charts/intraday"):
        t=g(B+"%s/%s.json"%(p,s))
        try:
            d=json.loads(t); x=d["data"]; x=x if isinstance(x,dict) else [len(x),x[-1]]
            print("OUT",p,s,d.get("timestamp"),json.dumps(x)[:330])
        except Exception as e: print("OUT",p,s,"BAD",t[:80].replace("\n"," "))
print("OUT FX",g("https://api.frankfurter.dev/v1/2026-12-20..?base=USD&symbols=EUR,JPY,GBP,CAD,SEK,CHF")[-330:])
for n,u in (("bing","https://www.bing.com/news/search?q=Federal+Reserve+OR+inflation&format=rss&setlang=en-us"),("cnbc","https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),("mw","https://feeds.content.dowjones.io/public/rss/mw_topstories"),("gdelt","https://api.gdeltproject.org/api/v2/doc/doc?query=(%22federal%20reserve%22%20OR%20inflation)%20sourcelang:english&mode=artlist&format=json&maxrecords=5"),("yahoo","https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC&region=US&lang=en-US")):
    t=g(u); i=max(t.find("<item>"),0); print("OUT N",n,len(t),t.count("<item>"),t[i:i+420].replace("\n"," "))
