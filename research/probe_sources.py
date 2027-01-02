import urllib.request, json, os, re, html, urllib.parse
def g(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mirsad/1.0 (+https://github.com/mshb4466/mirsad)"}), timeout=40).read().decode("utf-8","replace")
    except Exception as x: return "ERR %s %s"%(type(x).__name__,getattr(x,"code",""))
t=g("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"); L=sorted(set(re.findall(r"/newsevents/pressreleases/monetary(\d{8})a\.htm",t))); print("OUT cal",len(t),L[-9:])
for d in L[-2:]:
    h=g("https://www.federalreserve.gov/newsevents/pressreleases/monetary%sa.htm"%d); i=h.find('id="article"'); b=h[i:]; ps=[html.unescape(re.sub("<[^>]+>","",p)).strip() for p in re.findall(r"<p[^>]*>(.*?)</p>",b,re.S)]
    print("OUT ST",d,len(h),json.dumps([p for p in ps if len(p)>60][:9]))
K=os.environ["FRED_API_KEY"]
for n,r in (("CPI",10),("Jobs",50),("GDP",53),("PCE",54),("Retail",9),("PPI",46),("JOLTS",192),("IP",13)):
    try:
        j=json.loads(g("https://api.stlouisfed.org/fred/release/dates?"+urllib.parse.urlencode(dict(release_id=r,api_key=K,file_type="json",include_release_dates_with_no_data="true",sort_order="desc",limit=14))))
        nm=json.loads(g("https://api.stlouisfed.org/fred/release?"+urllib.parse.urlencode(dict(release_id=r,api_key=K,file_type="json"))))["releases"][0]["name"]
        print("OUT R",n,nm,[x["date"] for x in j["release_dates"]])
    except Exception as x: print("OUT R",n,type(x).__name__)
