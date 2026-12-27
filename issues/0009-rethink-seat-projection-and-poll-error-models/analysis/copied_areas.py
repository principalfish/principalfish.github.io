import sys; sys.argv=['x','2026-12-22']
import io,contextlib,copy
with contextlib.redirect_stdout(io.StringIO()): exec(open('now1.py').read())
names=base.region_names; name_of={v:k for k,v in reg_id.items()}
ps_name=dict(con.execute("select id,name from pollsters"))
orig=copy.deepcopy(dict(allrows)); END={p:e for p,_,e in polls}; PS={p:ps_name[s] for p,s,_ in polls}
votes_r=np.zeros((ng,K)); np.add.at(votes_r,base.region,base.votes)
def groups(poll):
    r=orig[poll]; g=collections.defaultdict(list)
    for rid in {k[0] for k in r if k[0] is not None and k[0]!=reg_id[NI]}:
        v=tuple(sorted((p,x) for (q,p),x in r.items() if q==rid))
        if sum(x for _,x in v)>0: g[v].append(rid)
    return [x for x in g.values() if len(x)>1]
as_of=dt.date(2026,12,22); c=collections.Counter(); tot=collections.Counter(); ex={}; wt=collections.Counter(); wc=collections.Counter()
for p,s,e in polls:
    a=(as_of-dt.date.fromisoformat(e)).days
    if 0<=a<=60:
        G=groups(p); tot[PS[p]]+=1; w=.5**(a/15); wt[0]+=w
        if G: c[PS[p]]+=1; ex[PS[p]]=[[name_of[i] for i in g] for g in G]; wc[0]+=w
print('in window',dict(tot)); print('copying',dict(c),'weight share %.2f'%(wc[0]/wt[0])); print(ex)
def adjust():
    # area figure -> each region's own 2024 share plus the area's swing
    allrows.clear(); allrows.update(copy.deepcopy(orig))
    for p in list(allrows):
        if p not in END: continue
        for G in groups(p):
            idx=[names.index(name_of[i]) for i in G]; v=votes_r[idx].sum(0); area=100*v/v.sum()
            for rid,ri in zip(G,idx):
                for k,pid in enumerate(P):
                    if (rid,pid) in allrows[p]: allrows[p][(rid,pid)]=max(0,orig[p][(rid,pid)]+b_reg[ri,k]-area[k])
for d in ('2026-12-22','2026-11-15','2026-09-15','2026-06-15','2026-02-15','2025-10-15'):
    a=dt.date.fromisoformat(d); o=[]
    allrows.clear(); allrows.update(copy.deepcopy(orig)); o.append(seats(project(swings(averages(a))[0])))
    adjust(); o.append(seats(project(swings(averages(a))[0])))
    print(d,[NAMES[P[k]] for k in show],[int(o[0][k]) for k in show],'->',[int(o[1][k]) for k in show])
nr=['North East England','North West England','Yorkshire and The Humber']; idx=[names.index(n) for n in nr]
k=P.index(1); v=votes_r[idx].sum(0)
print('Lab 2024',{n:round(b_reg[names.index(n),k],1) for n in nr},'area',round(100*v[k]/v.sum(),1),'Opinium 2260',orig[2260][(reg_id[nr[0]],1)])
