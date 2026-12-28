import trial92; from trial92 import *
from compare import P as DBP
def readnext():
    s=BeautifulSoup(open(f'{S}/wiki/Opinion_polling_for_the_next_Scottish_Parliament_election.html').read(),'lxml'); T=s.find_all('table',class_='wikitable'); o={}
    for b,k in (('c','constituency vote'),('l','regional vote')):
        g=grid(next(t for t in T if k in t.find_previous('h2').get_text().lower())); h=next([x.lower() for x in r] for r in g if any(x.lower()=='snp' for x in r)); o[b]=[]
        for r in g:
            if len(r)<len(h) or 'election' in r[1].lower(): continue
            d=parse_date_range(r[0]); v={K[x]:num(r[i]) for i,x in enumerate(h) if x in K and num(r[i]) is not None}
            if d and len(v)>4: o[b].append((d[1],r[1],v))
    return o
N=readnext(); ED=dt.date(2026,5,7); b=load(100015,101288,12)
print('\n\n### NOW'); print('baseline list order',{k:len(v) for k,v in N.items()})
stored={'c':[],'l':[]}
for i,(s_,e,idn,v) in DBP.items(): stored['l' if idn.endswith('_list') else 'c'].append((dt.date.fromisoformat(e),idn.split('_holyrood')[0],{k:x for k,x in v.items() if k in MAIN}))
for asof in (dt.date(2026,8,24),dt.date(2026,11,18),dt.date(2026,12,28),dt.date(2027,1,17),dt.date(2027,1,18)):
    print('\n--',asof)
    for lab,Q,kind,fl in (('stored polls, today\'s method',stored,'old',None),('this cycle, today\'s average',N,'old',ED),('this cycle, 92 average',N,'92',ED)):
        x,z=avg(Q['c'],asof,kind,None,fl),avg(Q['l'],asof,kind,None,fl)
        if x[0] is None: print(lab,'NO POLLS'); continue
        print(lab,'polls',x[2],{SH[n]:round(v,1) for n,v in x[0].items()},'| list',{SH[n]:round(v,1) for n,v in z[0].items()})
        for m in ('flat','region'):
            if lab.startswith('stored') and m=='region': continue
            u,cen,D,cw=model(b,x[0],z[0],x[1],z[1],UC,m); print('   ',m,show(u,cen,D)[0],'P(SNP maj) %.2f'%np.mean(D[:,u.index(ID['Scottish National Party'])]>=65))
pre=sum(.5**((dt.date(2026,8,24)-e).days/30) for e,_,_ in stored['c'] if e<ED and (dt.date(2026,8,24)-e).days<=365); post=sum(.5**((dt.date(2026,8,24)-e).days/30) for e,_,_ in stored['c'] if ED<e<=dt.date(2026,8,24)); print('24 Aug weight share of pre-election polls',pre/(pre+post))
for y in (2016,2021,2026):
    d=sorted({e for e,_,_ in read(y)['c']}); g=sorted(((q-p).days,str(p)) for p,q in zip(d,d[1:]))[::-1][:6]; print(y,'longest gaps',g,'gaps>60d',sum((q-p).days>60 for p,q in zip(d,d[1:])))
