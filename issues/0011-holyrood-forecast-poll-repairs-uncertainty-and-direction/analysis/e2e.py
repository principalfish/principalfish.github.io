"""Scratch end-to-end Holyrood test. Read-only DB; polls re-read from saved Wikipedia pages."""
import sys,re,math,sqlite3,collections,datetime as dt
S='/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/b4c4b50e-392d-40fe-a73e-303814b1d9a5/scratchpad'
sys.path.insert(0,S+'/code')
from hdr import grid
from bs4 import BeautifulSoup
from importers.polls.wikipedia_common import parse_date_range
from models.holyrood.run_holyrood_uns_model import project_constituency_seats,project_list_seats,collect_constituency_wins,SeatRef,_is_list_seat,_list_seat_number
from models.support import swing as sw
c=sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro",uri=True)
PN=dict(c.execute("select id,name from parties")); ID={v:k for k,v in PN.items()}
K={'snp':'Scottish National Party','lab':'Labour','con':'Conservative','lib dem':'Liberal Democrats','lib dems':'Liberal Democrats','green':'Scottish Greens','greens':'Scottish Greens','ref':'Reform UK'}
MAIN=['Scottish National Party','Conservative','Labour','Liberal Democrats','Scottish Greens','Reform UK']
def num(x):
    x=x.replace('%','').strip()
    try: return float(x)
    except ValueError: return None
def read(year):
    s=BeautifulSoup(open(f'{S}/wiki/Opinion_polling_for_the_{year}_Scottish_Parliament_election.html').read(),'lxml')
    T=s.find_all('table',class_='wikitable'); out={'c':[],'l':[]}
    if year==2016: sets=[('c',T[0],2016),('c',T[1],2015),('l',T[6],2016),('l',T[7],2015)]
    elif year==2021: sets=[('c',T[0],None),('l',T[1],None)]
    else:
        f=lambda k:next(t for t in T if k in t.find_previous('h2').get_text().lower()); sets=[('c',f('constituency vote'),None),('l',f('regional vote'),None)]
    skipped=0
    for b,t,yr in sets:
        g=grid(t); h=next([x.lower() for x in r] for r in g if any(x.lower()=='snp' for x in r))
        dc=next(i for i,x in enumerate(h) if x.startswith('date')); pc=next(i for i,x in enumerate(h) if x.startswith('poll'))
        cols={i:K[x] for i,x in enumerate(h) if x in K}
        for r in g:
            if len(r)<len(h)-1 or not r[pc] or 'election' in r[pc].lower(): continue
            d=r[dc]
            if yr and not re.search(r'20\d\d',d): d+=f' {yr}'
            dd=parse_date_range(d)
            if not dd: continue
            v={n:num(r[i]) for i,n in cols.items() if i<len(r) and num(r[i]) is not None}
            if len(v)<4: skipped+=1; continue
            out[b].append((dd[1],re.split('/',r[pc])[0].strip(),v))
    return out
def seats(map_id): return [SeatRef(i,r,n) for i,r,n in c.execute("select id,region_id,seat_name from seats where map_id=?",(map_id,))]
def votes(eid):
    o=collections.defaultdict(dict)
    for s,p,v in c.execute("select seat_id,party_id,vote_total from votes where election_id=? and vote_total is not null and party_id is not null",(eid,)): o[s][p]=o[s].get(p,0)+float(v)
    return dict(o)
def load(g,l,m):
    S_=seats(m); L=[x for x in S_ if _is_list_seat(x.seat_name)]; R={x.id:x.region_id for x in S_}
    by=collections.defaultdict(list)
    for x in L: by[x.region_id].append(x)
    for v in by.values(): v.sort(key=lambda x:_list_seat_number(x.seat_name))
    cv=votes(g); lv=votes(l); rv={r:lv[min(v,key=lambda x:x.id).id] for r,v in by.items()}
    return dict(R=R,by=dict(by),cv=cv,rv=rv,elected={t:dict(c.execute("select seat_id,party_id from votes where election_id=? and elected=1",(t,))) for t in (g,l)},g=g,l=l)
def nat(d):
    t=collections.Counter()
    for v in d.values(): t.update(v)
    s=sum(t.values()); return {k:100*x/s for k,x in t.items()}
def project(b,sc,sl):
    reg=set(b['R'].values())-{None}
    cp=project_constituency_seats(b['cv'],{r:sc for r in reg},b['R']); w=collect_constituency_wins(cp,b['R'])
    lp=project_list_seats(b['rv'],w,b['by'],{r:sl for r in reg})
    cw={x['seat_id']:x['party_id'] for x in cp if x['elected']}
    lt=collections.defaultdict(collections.Counter)
    for x in lp:
        if x['elected']: lt[b['R'][x['seat_id']]][x['party_id']]+=1
    return cw,lt
def actual(a):
    cw={s:max(v,key=v.get) for s,v in a['cv'].items()}
    lt=collections.defaultdict(collections.Counter)
    for s,p in a['elected'][a['l']].items(): lt[a['R'][s]][p]+=1
    return cw,lt
def tot(cw,lt):
    t=collections.Counter(cw.values()); 
    for v in lt.values(): t.update(v)
    return t
def average(polls,day,hl,win=365):
    ws=collections.Counter(); w=collections.Counter()
    for e,p,v in polls:
        d=(day-e).days
        if 0<=d<=win:
            k=.5**(d/hl)
            for n,x in v.items(): ws[n]+=k*x; w[n]+=k
    return {n:ws[n]/w[n] for n in ws}
PAIRS=[('2016',(4503,100004,11),(100001,4515,11),dt.date(2016,5,5)),('2021',(100001,4515,11),(100002,4516,11),dt.date(2021,5,6)),('2026',(100003,4517,12),(100015,101288,12),dt.date(2026,5,7))]
if __name__=='__main__':
    for y,bi,ai,day in PAIRS:
        b,a=load(*bi),load(*ai); P=read(int(y)); acw,alt=actual(a); at=tot(acw,alt); nc,nl=nat(a['cv']),nat(a['rv']); bc,bl=nat(b['cv']),nat(b['rv'])
        print(f"\n=== {y}: polls const {len(P['c'])} list {len(P['l'])}; ACTUAL", {PN[k][:8]:v for k,v in at.most_common()})
        print('actual const',{n[:8]:round(nc.get(ID[n],0),1) for n in MAIN},'list',{n[:8]:round(nl.get(ID[n],0),1) for n in MAIN})
        def run(pc,pl,label):
            sc={ID[n]:x-bc.get(ID[n],0) for n,x in pc.items()}; sl={ID[n]:x-bl.get(ID[n],0) for n,x in pl.items()}
            cw,lt=project(b,sc,sl); t=tot(cw,lt)
            miss=sum(abs(t[k]-at[k]) for k in set(t)|set(at))/2
            wrong=sum(cw[s]!=acw[s] for s in cw)
            ec=[abs(pc[n]-nc.get(ID[n],0)) for n in pc]; el=[abs(pl[n]-nl.get(ID[n],0)) for n in pl]
            print(f"{label:16} net seats wrong {miss:4.1f} const wrong {wrong:3d} vote err c {sum(ec)/len(ec):.2f} l {sum(el)/len(el):.2f}",{PN[k][:8]:v for k,v in t.most_common()})
            return sc,sl
        for hl in (28,30,15,10,7,4): run(average(P['c'],day-dt.timedelta(1),hl),average(P['l'],day-dt.timedelta(1),hl),f'half-life {hl}')
        run({n:nc.get(ID[n],0) for n in MAIN},{n:nl.get(ID[n],0) for n in MAIN},'actual votes')
