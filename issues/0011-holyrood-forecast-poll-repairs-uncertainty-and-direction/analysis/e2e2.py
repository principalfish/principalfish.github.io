from e2e import *
import numpy as np, statistics as st
SH={'Scottish National Party':'SNP','Conservative':'Con','Labour':'Lab','Liberal Democrats':'LD','Scottish Greens':'Grn','Reform UK':'Ref','Others':'Oth','Alba Party':'Alba'}
nm=lambda i:SH.get(PN[i],PN[i][:12])
OTH={ID[n] for n in ('Others',) if n in ID}
def dhondt(v,w,n):
    w=dict(w)
    for _ in range(n):
        b=max(v,key=lambda p:v[p]/(w.get(p,0)+1)); w[b]=w.get(b,0)+1
    return w
def proj(b,sc,sl,f=lambda d,p0,P0:0.0,noOth=False,swc=None):
    """f = proportional fraction; returns const winners, list totals"""
    bc,bl=nat(b['cv']),nat(b['rv'])
    def app(v,sw_,B):
        s=sum(v.values()); o={}
        for p in set(v)|set(sw_):
            x=100*v.get(p,0)/s; d=sw_.get(p,0); P0=B.get(p,0)
            fr=f(d,x,P0) if P0>0 and d<0 else 0
            o[p]=max(0,x+d+(fr*(d*x/P0-d) if fr else 0))
        t=sum(o.values()); return {p:100*x/t for p,x in o.items()}
    cw={};S_={}
    for s,v in b['cv'].items():
        S_[s]=app(v,sc,bc); cw[s]=max(S_[s],key=S_[s].get)
    w=collections.defaultdict(collections.Counter)
    for s,p in cw.items(): w[b['R'][s]][p]+=1
    lt={};L_={}
    for r,v in b['rv'].items():
        L_[r]=app(v,sl,bl); q={p:x for p,x in L_[r].items() if x>0 and not(noOth and p in OTH)}
        d=dhondt(q,w[r],len(b['by'][r])); lt[r]=collections.Counter({p:n-w[r].get(p,0) for p,n in d.items() if n-w[r].get(p,0)>0})
    return cw,lt,S_,L_
def fall(d,p0,P0,k=1.0):
    loss=min(1,-d/P0); return k*min(1,max(0,(loss-.1)/(.4-.1)))
RULES={'flat':lambda d,a,b:0.0,'westminster':fall,'full prop':lambda d,a,b:1.0}
if __name__=='__main__':
    for y,bi,ai,day in PAIRS:
        b,a=load(*bi),load(*ai); P=read(int(y)); acw,alt=actual(a); at=tot(acw,alt); nc,nl=nat(a['cv']),nat(a['rv']); bc,bl=nat(b['cv']),nat(b['rv'])
        w=collections.defaultdict(collections.Counter)
        print(f"\n=== {y} actual",{nm(k):v for k,v in at.most_common()}, 'Others base list %.1f actual %.1f'%(sum(bl.get(o,0) for o in OTH),sum(nl.get(o,0) for o in OTH)))
        full=lambda pc,B:{**{ID[n]:x-B.get(ID[n],0) for n,x in pc.items()},**{o:max(0,100-sum(pc.values()))-B.get(o,0) for o in OTH if len(OTH)==1}}
        shares={'actual':({n:nc.get(ID[n],0) for n in MAIN},{n:nl.get(ID[n],0) for n in MAIN})}
        for hl in (28,7,4): shares[f'hl{hl}']=(average(P['c'],day-dt.timedelta(1),hl),average(P['l'],day-dt.timedelta(1),hl))
        for k,(pc,pl) in shares.items():
            for rn,f in RULES.items():
                for no in (False,True):
                    cw,lt,S_,L_=proj(b,full(pc,bc),full(pl,bl),f,no); t=tot(cw,lt)
                    print(f"{k:7}{rn:12}{'noOth' if no else 'Oth'  :6} net {sum(abs(t[q]-at[q]) for q in set(t)|set(at))/2:4.1f} const {sum(cw[s]!=acw[s] for s in cw):3d}",{nm(q):v for q,v in t.most_common()})
        # errors given actual votes, flat
        cw,lt,S_,L_=proj(b,full(shares['actual'][0],bc),full(shares['actual'][1],bl))
        rs=collections.defaultdict(list)
        for s,v in S_.items():
            tt=sum(a['cv'][s].values())
            for n in MAIN:
                p=ID[n]
                if p in v or p in a['cv'][s]: rs[(b['R'][s],p)].append(100*a['cv'][s].get(p,0)/tt-v.get(p,0))
        rm=[st.mean(v) for v in rs.values()]; wi=[x-st.mean(v) for v in rs.values() for x in v]
        le=[100*a['rv'][r].get(ID[n],0)/sum(a['rv'][r].values())-L_[r].get(ID[n],0) for r in L_ for n in MAIN]
        print('seat resid sd within region %.2f, region-mean sd %.2f, list region sd %.2f'%(st.pstdev(wi),st.pstdev(rm),st.pstdev(le)))
        # does a region that beats swing on const also do so on list
        x=[st.mean(rs[(r,ID[n])]) for r in L_ for n in MAIN if rs.get((r,ID[n]))]; z=[100*a['rv'][r].get(ID[n],0)/sum(a['rv'][r].values())-L_[r].get(ID[n],0) for r in L_ for n in MAIN if rs.get((r,ID[n]))]
        print('corr region const vs list miss %.2f'%np.corrcoef(x,z)[0,1])
        for hl in (28,7):
            print(' poll errors hl',hl,'const',{SH[n]:round(v-nc.get(ID[n],0),1) for n,v in shares[f'hl{hl}'][0].items()},'list',{SH[n]:round(v-nl.get(ID[n],0),1) for n,v in shares[f'hl{hl}'][1].items()})
    # last few
    print('\nzero-swing 2026 re-allocation'); b=load(100015,101288,12); acw,alt=actual(b); at=tot(acw,alt)
    for no in (False,True):
        cw,lt,_,_=proj(b,{},{},noOth=no); t=tot(cw,lt); print(no,{nm(q):v for q,v in t.most_common()}, 'regions differing',sum(lt[r]!=alt[r] for r in lt))
    r=c.execute("select e.id,e.name from elections e where type='holyrood_uns'").fetchall(); print(r)
    print({nm(p):n for p,n in c.execute("select party_id,count(*) from votes where election_id=? and elected=1 group by 1 order by 2 desc",(r[-1][0],))})
    # faulty stored polls -> what the site did
    sp={'c':[],'l':[]}; tmp=collections.OrderedDict()
    for i,e,idn,pa,v in c.execute("""select p.id,p.fieldwork_end,ps.identifier,pa.name,r.percentage from polls p join pollsters ps on ps.id=p.pollster_id join poll_rows r on r.poll_id=p.id join parties pa on pa.id=r.party_id where p.map_id=12 and p.fieldwork_end<'2026-05-07'"""): tmp.setdefault(i,(dt.date.fromisoformat(e),idn,{}))[2][pa]=v
    for e,i,v in tmp.values(): sp['l' if i.endswith('_list') else 'c'].append((e,i,v))
    b=load(*PAIRS[2][1]); bc,bl=nat(b['cv']),nat(b['rv']); print('stored polls',len(sp['c']),len(sp['l']))
    for hl in (30,):
        A=[average(sp[k],dt.date(2026,5,6),hl) for k in 'cl']; 
        for z in A: z.pop('Alba Party',None)
        sws=[{ID[n]:x-B.get(ID[n],0) for n,x in z.items()} for z,B in zip(A,(bc,bl))]
        cw,lt,_,_=proj(b,*sws); print('stored polls ->',{nm(q):v for q,v in tot(cw,lt).most_common()},{SH[n]:round(x,1) for n,x in A[1].items()})
