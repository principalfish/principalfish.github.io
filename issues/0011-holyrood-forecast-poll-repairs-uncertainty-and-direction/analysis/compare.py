from e2e import *
SH={"Scottish National Party":"SNP","Conservative":"Con","Labour":"Lab","Liberal Democrats":"LD","Scottish Greens":"Grn","Reform UK":"Ref","Others":"Oth","Alba Party":"Alba"}
def full(year,which):
    s=BeautifulSoup(open(f'{S}/wiki/Opinion_polling_for_the_{year}_Scottish_Parliament_election.html').read(),'lxml')
    T=s.find_all('table',class_='wikitable'); f=lambda k:next(t for t in T if k in t.find_previous('h2').get_text().lower())
    g=grid(f(which)); h=next([x.lower() for x in r] for r in g if any(x.lower()=='snp' for x in r)); o=[]
    k2=dict(K); k2.update({'alba':'Alba Party','others':'Others','other':'Others'})
    for r in g:
        if len(r)<len(h) or 'election' in r[1].lower(): continue
        dd=parse_date_range(r[0])
        if not dd: continue
        v={k2[x]:num(r[i]) for i,x in enumerate(h) if x in k2 and num(r[i]) is not None}
        if len(v)<4: continue
        o.append((dd[0],dd[1],r[1],v,num(r[h.index('lead')])))
    return o
P=collections.OrderedDict()
for i,s_,e,idn,pa,v in c.execute("""select p.id,p.fieldwork_start,p.fieldwork_end,ps.identifier,pa.name,r.percentage from polls p join pollsters ps on ps.id=p.pollster_id join poll_rows r on r.poll_id=p.id join parties pa on pa.id=r.party_id where p.map_id=12"""): P.setdefault(i,(s_,e,idn,{}))[3][pa]=v
for year,cut in (('2026',lambda e:e<'2026-05-07'),('next',lambda e:e>'2026-05-07')):
  for which,suf in (('constituency vote',''),('regional vote','list')):
    W=full(year,which); D={i:x for i,x in P.items() if cut(x[1]) and x[2].endswith('_list')==(suf=='list')}
    sm=[sum(x[3].values()) for x in W]
    print(f'\n## {year} {which}: wiki {len(W)} db {len(D)} sums {min(sm)}..{max(sm)}, outside 97-103:',[(str(x[1]),x[2][:14],sum(x[3].values())) for x in W if not 97<=sum(x[3].values())<=103])
    bl=[(str(x[1]),x[2][:14],x[4],y) for x in W for z in [sorted(x[3].values())[::-1]] for y in [z[0]-z[1]] if x[4] is not None and abs(abs(x[4])-y)>1]
    nolead=sum(x[4] is None for x in W); print('lead mismatches',bl,'no lead',nolead)
    slug=lambda n:re.sub(r'[^a-z0-9]+','_',n.lower()).strip('_'); used=set(); diffs=[]
    for a,b_,n,v,l in W:
        m=[i for i,x in D.items() if x[1]==str(b_) and x[2].startswith(slug(n)+'_holyrood') and i not in used]
        m=[i for i in m if D[i][0]==str(a)] or m
        if not m: print('  missing in db',a,b_,n); continue
        used.add(m[0]); d={k:(D[m[0]][3].get(k),v.get(k)) for k in set(v)|set(D[m[0]][3]) if (D[m[0]][3].get(k) or 0)!=(v.get(k) or 0)}
        if d: diffs.append((m[0],str(b_),n[:16],{SH.get(k,k):q for k,q in d.items()}))
    print('  extra in db',[(i,)+D[i][:3] for i in D if i not in used]); print('  differing',len(diffs)); [print('   ',x) for x in diffs]
