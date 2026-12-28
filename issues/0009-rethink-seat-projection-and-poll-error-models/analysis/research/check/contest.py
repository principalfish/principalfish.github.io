"""Contest errors of the current rule at ten elections: table, direction, regional sums, ranges with sums kept."""
import sys; sys.path.insert(0, sys.argv[1]); mode=sys.argv[2]; sys.argv=["x","1"]
import io, contextlib, collections
with contextlib.redirect_stdout(io.StringIO()):
    import t5_ranges as t
import numpy as np
from lib import *
PS=t.pairs; K=len(PARTIES); REF=np.sqrt(.21)
def base(p):
    x=project(p); a,b=t.types(x); i=np.arange(len(a)); r=p.p1-x; return x,a,b,i,r,(r[i,a]-r[i,b])/2
B=[base(p) for p in PS]
def cells(j,minn=8):
    x,a,b,i,r,h=B[j]; o={}
    for ta in range(K):
        for tb in range(K):
            m=(a==ta)&(b==tb)
            if m.sum()>=minn: o[ta,tb]=(h[m].mean(),h[m].var(ddof=1)/m.sum(),int(m.sum()))
    return o
C=[cells(j) for j in range(10)]
def ml(d,s):
    g=np.arange(0,5,.01); return float(g[int(np.argmax([-.5*np.sum(np.log(k*k+s)+d*d/(k*k+s)) for k in g]))])
def tau(ex):
    v=[q for j,c in enumerate(C) if j!=ex for q in c.values()]; return ml(np.array([q[0] for q in v]),np.array([q[1] for q in v]))
if mode=="table":
    keys=collections.Counter(k for c in C for k in c); yrs=[p.label[-4:] for p in PS]
    print("contest".ljust(12)," ".join(y.rjust(5) for y in yrs),"  mean    sd  +/-")
    for k,n in sorted(keys.items(),key=lambda z:-z[1]):
        d=[c[k][0] if k in c else None for c in C]; v=np.array([q for q in d if q is not None])
        print(f"{PARTIES[k[0]]}>{PARTIES[k[1]]}".ljust(12)," ".join(("" if q is None else f"{q:+.1f}").rjust(5) for q in d),f"{v.mean():+6.2f} {v.std(ddof=1) if len(v)>1 else 0:5.2f}  {sum(v>0)}/{sum(v<0)}")
    allv=np.array([q[0] for c in C for q in c.values()]); print("all",len(allv),"mean",allv.mean().round(2),"se",(allv.std(ddof=1)/len(allv)**.5).round(2))
    print("\nFixed correction learned from the other nine elections (seats misallocated)")
    for lab,need in (("none",99),("mean, 3+ elections",3),("mean, 5+ elections",5)):
        res=[]
        for j,p in enumerate(PS):
            x,a,b,i,r,h=B[j]; y=x.copy()
            for k in keys:
                v=[c[k][0] for q,c in enumerate(C) if q!=j and k in c]
                if len(v)>=need: m=(a==k[0])&(b==k[1]); y[m,k[0]]+=np.mean(v); y[m,k[1]]-=np.mean(v)
            res.append(misalloc(seats(np.maximum(y,0)),p.actual))
        print(lab.ljust(20),res,sum(res))
    print("\nRegional sums: projected minus actual regional share, points, largest |gap| and typical, lab/con/ld")
    for j,p in enumerate(PS):
        x,a,b,i,r,h=B[j]; w=p.tv.sum(1); g=[]
        for q in range(len(p.regions)):
            m=p.region==q; g.append((w[m,None]*r[m]).sum(0)/w[m].sum())
        g=np.abs(np.array(g)[:,[0,3,4]]); print(p.label,"max",g.max().round(2),"mean",g.mean().round(2))
    print("\nWorked example, 2024: Conservative error by contest (points of regional vote), sums to about zero")
    p=PS[9]; x,a,b,i,r,h=B[9]; w=p.tv.sum(1); c=PI["con"]
    for nm in ("South East","East Midlands","North West","North West England","South East England"):
        q=[z for z,n in enumerate(p.regions) if n.lower().replace("_"," ").replace("-"," ")==nm.lower()]
        if not q: continue
        m=p.region==q[0]; parts=collections.defaultdict(float); cnt=collections.Counter()
        for s in np.where(m)[0]:
            k=f"{PARTIES[a[s]]}>{PARTIES[b[s]]}"; parts[k]+=w[s]*r[s,c]/w[m].sum(); cnt[k]+=1
        print(p.regions[q[0]],{k:(cnt[k],round(float(v),2)) for k,v in sorted(parts.items(),key=lambda z:-cnt[z[0]])},"sum",round(float(sum(parts.values())),2))
    print(p.regions)
    # national or regional: region-by-contest misses around the contest's national miss
    d=[];s=[]
    for j,p in enumerate(PS):
        x,a,b,i,r,h=B[j]
        for k,(mu,_,n) in C[j].items():
            R=[(h[z].mean(),h[z].var(ddof=1)/z.sum()) for q in range(len(p.regions)) for z in [(a==k[0])&(b==k[1])&(p.region==q)] if z.sum()>=8]
            if len(R)>=2:
                f=np.sqrt(len(R)/(len(R)-1)); 
                for u,vv in R: d.append((u-np.mean([z[0] for z in R]))*f); s.append(vv)
    print("\nshared across the country",tau(-1),"; extra by region",ml(np.array(d),np.array(s)),"cells",len(d))
else:
    keep=mode[0]=="k"; seed=int(mode[1:]); rng=np.random.default_rng(seed)
    def shift(p,a,b,i,sc):
        d=rng.standard_normal((K,K))*sc; e=np.zeros((len(a),K)); e[i,a]+=d[a,b]; e[i,b]-=d[a,b]
        if keep:
            w=p.bv.sum(1)
            for q in range(len(p.regions)):
                m=p.region==q; e[m]-=(w[m,None]*e[m]).sum(0)/w[m].sum()
        return e
    hits=0;W=[];det=[];ratio=[]
    for j,p in enumerate(PS):
        x0,a,b,i,r,h=B[j]; tt=tau(j)
        # size after keeping regional sums, so the simulated contest misses match the measured size
        z=[]
        for _ in range(200):
            e=shift(p,a,b,i,1.); hh=(e[i,a]-e[i,b])/2; z+=[hh[(a==k[0])&(b==k[1])].mean() for k in C[j]]
        f=float(np.sqrt(np.mean(np.square(z)))); ratio.append(f); out=np.zeros((350,K),int)
        for s in range(350):
            x=project(p,frac_noise=rng.standard_normal(K)); q=np.clip(x/100,0,1)
            x=x+rng.standard_normal(x.shape)*SIG_SEAT*np.sqrt(q*(1-q))/REF+shift(p,a,b,i,tt/f); out[s]=seats(np.maximum(x,0))
        big=[k for k in np.argsort(-p.actual) if k!=PI["other"]][:5]; lo,hi=np.percentile(out,[5,95],axis=0)
        g=[lo[k]<=p.actual[k]<=hi[k] for k in big]; hits+=sum(g); W.append(np.mean([hi[k]-lo[k] for k in big[:2]])); det.append(f"{p.label[-4:]}:{sum(g)}")
    print("regional sums kept" if keep else "not kept","seed",seed,"holding",hits,"of 50, width",round(float(np.mean(W))),*det,"kept fraction",round(float(np.mean(ratio)),2))
