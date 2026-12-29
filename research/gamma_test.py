import json,glob,random,statistics as S
from datetime import date,timedelta
R='gamma/'; HOL={'2026-11-26','2026-12-25'}
pre={f[-15:-5]:json.load(open(f)) for f in sorted(glob.glob(R+'preopen/*.json'))}
pre={k:v for k,v in pre.items() if date.fromisoformat(k).weekday()<5}
def td(d,s):
    x=date.fromisoformat(d)
    while 1:
        x+=timedelta(days=s)
        if x.weekday()<5 and str(x) not in HOL: return str(x)
intr={}
for p in glob.glob(R+'archive/*/*.json'):
    try: j=json.load(open(p))
    except Exception: continue
    se=j.get('snapshot_et') or ''
    if j.get('spot') and '09:31'<=se[11:16]<='16:20': intr.setdefault(se[:10],{})[se[11:16]]=j['spot']
close={}
for d,v in pre.items(): close[td(d,-1)]=v['spot']            # السعر قبل الافتتاح = إغلاق أمس
for d,x in intr.items():
    t=max(x)
    if d not in close and t>='15:55': close[d]=x[t]
rows=[]
for d,v in pre.items():
    c0,c1=v['spot'],close.get(d)
    if not c1 or d=='2026-12-29' or v.get('gamma_flip') is None: continue
    p=pre.get(td(d,-1)); x=intr.get(d,{})
    r=dict(d=d,ret=(c1/c0-1)*100,above=c0>v['gamma_flip'],dist=(c0/v['gamma_flip']-1)*100,pos=v['net_gex']>0,
           cw=v['call_wall'],pw=v['put_wall'],c1=c1,rng=(max(x.values())/min(x.values())-1)*100 if len(x)>=15 else None)
    if p and p.get('gamma_flip'):
        r['dflip']=(v['gamma_flip']/p['gamma_flip']-1)*100; r['dwall']=((v['call_wall']+v['put_wall'])/(p['call_wall']+p['put_wall'])-1)*100; r['prev']=(c0/p['spot']-1)*100
    rows.append(r)
def corr(a,b):
    ma,mb=S.mean(a),S.mean(b); sa=sum((x-ma)**2 for x in a)**.5; sb=sum((y-mb)**2 for y in b)**.5
    return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(sa*sb) if sa and sb else 0
random.seed(7)
def pc(a,b,n=20000):
    c=corr(a,b); b=b[:]; k=0
    for _ in range(n): random.shuffle(b); k+=abs(corr(a,b))>=abs(c)-1e-12
    return round(c,2),round(k/n,3)
def pd(a,b,n=20000):
    d=S.mean(a)-S.mean(b); z=a+b; k=0
    for _ in range(n): random.shuffle(z); k+=abs(S.mean(z[:len(a)])-S.mean(z[len(a):]))>=abs(d)-1e-12
    return round(d,2),round(k/n,3)
def hit(sig,ret): 
    q=[(s,r) for s,r in zip(sig,ret) if s and r]; k=sum((s>0)==(r>0) for s,r in q); return f'{k}/{len(q)}'
ret=[r['ret'] for r in rows]
print('أيام',len(rows),rows[0]['d'],rows[-1]['d'],'صاعدة',sum(x>0 for x in ret),'متوسط',round(S.mean(ret),2),'متوسط |الحركة|',round(S.mean(map(abs,ret)),2))
for k in('above','pos'):
    A=[r for r in rows if r[k]];B=[r for r in rows if not r[k]]
    print(k,'نعم',len(A),'لا',len(B),'| حجم الحركة',round(S.mean(abs(r['ret']) for r in A),2),round(S.mean(abs(r['ret']) for r in B),2),'p',pd([abs(r['ret']) for r in A],[abs(r['ret']) for r in B])[1],'| الاتجاه',round(S.mean(r['ret'] for r in A),2),round(S.mean(r['ret'] for r in B),2),'p',pd([r['ret'] for r in A],[r['ret'] for r in B])[1])
    a=[r['rng'] for r in A if r['rng']];b=[r['rng'] for r in B if r['rng']]
    if len(a)>2: print('   المدى',len(a),round(S.mean(a),2),len(b),round(S.mean(b),2),'p',pd(a,b)[1])
print('المسافة × الحركة التالية',pc([r['dist'] for r in rows],ret),'× حجمها',pc([r['dist'] for r in rows],[abs(x) for x in ret]))
Q=[r for r in rows if 'dflip' in r]; print('أيام متتالية',len(Q))
for k in('dflip','dwall','prev'):
    a=[r[k] for r in Q]; print(k,'× اليوم التالي',pc(a,[r['ret'] for r in Q]),'إصابة',hit(a,[r['ret'] for r in Q]),'| × اليوم السابق',pc(a,[r['prev'] for r in Q]))
I=[r for r in rows if r['pw']<r['cw']]; print('أغلق بين الجدارين',sum(r['pw']<=r['c1']<=r['cw'] for r in I),'/',len(I),'فوق الشراء',sum(r['c1']>r['cw'] for r in I),'تحت البيع',sum(r['c1']<r['pw'] for r in I))
h=len(Q)//2
for n,z in(('نصف أول',Q[:h]),('نصف ثان',Q[h:])): print(n,{k:round(corr([r[k] for r in z],[r['ret'] for r in z]),2) for k in('dflip','dwall','prev')})
big=sorted(rows,key=lambda r:-abs(r['ret']))[:6]; print([(r['d'][5:],round(r['ret'],2),'فوق' if r['above'] else 'تحت') for r in big])

print('---')
for d in('2026-11-05','2026-12-17'):
    x=intr.get(d,{}); k=sorted(x); print(d,'قبل',pre[d]['spot'],[(t,x[t]) for t in k[:1]+k[len(k)//2:len(k)//2+1]+k[-1:]],'إغلاق مستعمل',close[d])
def part(k,Z):
    a,b,c=[r[k] for r in Z],[r['ret'] for r in Z],[r['prev'] for r in Z]; x,y,z=corr(a,b),corr(a,c),corr(b,c); return round((x-y*z)/((1-y*y)*(1-z*z))**.5,2)
W=[r for r in Q if r['d']!='2026-11-05']
for n,Z in(('الكل',Q),('بلا أكبر يوم',W)): print(n,len(Z),{k:(part(k,Z),pc([r[k] for r in Z],[r['ret'] for r in Z])) for k in('dflip','dwall')})
A=[r for r in rows if r['rng']]; print([(r['d'][5:],round(r['rng'],2),r['pos'],r['above']) for r in A if r['pos'] or r['above']]); 
print('مدى فعلي × صافي الجاما',pc([pre[r['d']]['net_gex'] for r in A],[r['rng'] for r in A]))
print('===')
G=lambda r:pre[r['d']]['net_gex']
Z=[dict(r) for r in rows if r['rng'] or r['d']=='2026-11-05']
for r in Z: r['rng']=r['rng'] or 4.36
print('مدى×جاما مع 5/11',len(Z),pc([G(r) for r in Z],[r['rng'] for r in Z]))
print('|حركة|×جاما',pc([G(r) for r in rows],[abs(r['ret']) for r in rows]))
M={r['d']:r for r in A}; Y=[(G(r),r['rng'],M[td(r['d'],-1)]['rng']) for r in A if td(r['d'],-1) in M]
a,b,c=zip(*Y); x,y,z=corr(a,b),corr(a,c),corr(b,c); print('مع ضبط مدى أمس',len(Y),round(x,2),'→',round((x-y*z)/((1-y*y)*(1-z*z))**.5,2),'مدى أمس×اليوم',round(z,2))
