import json,csv,bisect,statistics as S,sys
exec(open('research/gamma_test.py').read().split('rows=[]')[0])
s=json.load(open('state.json'));f=s['fred_cache']['fred']
o=[(a.split('=')[0],float(a.split('=')[1])) for a in f['hy_oas']['d'].split('|') if a.split('=')[1] not in('','None')]
print('oas',len(o),o[0],o[-7:],'جُلبت',f['hy_oas']['at'])
ds=[a for a,_ in o]
def sig(day):           # آخر قيمة ليوم أسبق من يوم التداول
    i=bisect.bisect_left(ds,day); h=[v for _,v in o[:i]][-500:]
    if len(h)<60: return None
    p=sum(v<=h[-1] for v in h)/len(h); x=0.6-1.6*p; w=h[-1]-h[-6]
    x+= -0.4 if w>=.3 else .2 if w<=-.3 else 0
    return max(-1,min(1,x)),h[-1],p,h[-1]-h[-2],w
c={r['date']:float(r['es_close']) for r in csv.DictReader(open('history.csv')) if r['es_close']}
D=[d for d in sorted(set(close)) ]
R=[]
for a in D:
    b=td(a,1)
    if b in close and sig(b): R.append((b,(close[b]/close[a]-1)*100,*sig(b)))
print('أيام',len(R)); 
for r in R: print(r[0],*(round(x,2) for x in r[1:]))
def rep(n,Z,sg):
    q=[(1 if sg(r)>0 else -1,r[1]) for r in Z if sg(r)]; k=sum((a>0)==(b>0) for a,b in q); print(n,f'{k}/{len(q)}','متوسط الحركة باتجاه الإشارة',round(S.mean(a*b for a,b in q),3) if q else '')
rep('المستوى',R,lambda r:r[2] if abs(r[2])>=.2 else 0); rep('تغيّر يوم',R,lambda r:-r[5]); rep('تغيّر 5 أيام',R,lambda r:-r[6])
print('أيام هابطة',sum(r[1]<0 for r in R),'/',len(R),'ضاغط',sum(r[2]<=-.2 for r in R),'داعم',sum(r[2]>=.2 for r in R))
