"""Per election: actual, current model, model plus past contest errors (from the other nine), and ranges without/with the shared error."""
import sys; A=sys.argv[1]; J=[int(v) for v in sys.argv[2].split(",")]; H=sys.argv[3]
src=open(H+"/contest.py").read().split('if mode=="table":')[0]
sys.argv=["x",A,"cmp"]; exec(src)
keys={k for c in C for k in c}
def sims(p,j,on,rng,ns=600):
    x0,a,b,i,r,h=B[j]; w=p.bv.sum(1); out=np.zeros((ns,K),int)
    def e1(sc):
        d=rng.standard_normal((K,K))*sc; e=np.zeros((len(a),K)); e[i,a]+=d[a,b]; e[i,b]-=d[a,b]
        for q in range(len(p.regions)):
            m=p.region==q; e[m]-=(w[m,None]*e[m]).sum(0)/w[m].sum()
        return e
    sc=0
    if on:
        z=[]
        for _ in range(200):
            e=e1(1.); hh=(e[i,a]-e[i,b])/2; z+=[hh[(a==k[0])&(b==k[1])].mean() for k in C[j]]
        sc=tau(j)/np.sqrt(np.mean(np.square(z)))
    for s in range(ns):
        x=project(p,frac_noise=rng.standard_normal(K)); q=np.clip(x/100,0,1)
        x=x+rng.standard_normal(x.shape)*SIG_SEAT*np.sqrt(q*(1-q))/REF
        if on: x=x+e1(sc)
        out[s]=seats(np.maximum(x,0))
    return out
for j in J:
    p=PS[j]; x,a,b,i,r,h=B[j]; y=x.copy()
    for k in keys:
        v=[c[k][0] for q,c in enumerate(C) if q!=j and k in c]
        if len(v)>=3: m=(a==k[0])&(b==k[1]); y[m,k[0]]+=np.mean(v); y[m,k[1]]-=np.mean(v)
    s0,s1=seats(x),seats(np.maximum(y,0)); o0=sims(p,j,0,np.random.default_rng(5)); o1=sims(p,j,1,np.random.default_rng(5))
    print(f"\n{p.label}  misallocated: now {misalloc(s0,p.actual)}, past errors added {misalloc(s1,p.actual)}")
    for k in [k for k in np.argsort(-p.actual) if k!=PI["other"]][:5]:
        L=[]
        for o in (o0,o1):
            lo,hi=np.percentile(o[:,k],[5,95]); L.append(f"{lo:.0f}-{hi:.0f}{'' if lo<=p.actual[k]<=hi else ' MISS'}")
        print(f"  {PARTIES[k]:7s} actual {p.actual[k]:4d}  now {s0[k]:4d}  past-errors {s1[k]:4d}  range now {L[0]:14s} range new {L[1]}")
