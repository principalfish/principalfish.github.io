"""Size of the shared contest-type error with each type's own sampling noise taken out
(maximum likelihood: d ~ N(0, tau^2 + s^2/n)), left-one-out, then range coverage."""
import sys; sys.path.insert(0, sys.argv[1]); mode=sys.argv[2]
sys.argv=["x","1"]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import t5_ranges as t
import numpy as np
from lib import *
def obs(p):
    x=project(p); a,b=t.types(x); r=p.p1-x; i=np.arange(len(a)); h=(r[i,a]-r[i,b])/2; o=[]
    for ta in range(len(PARTIES)):
        for tb in range(len(PARTIES)):
            m=(a==ta)&(b==tb)
            if m.sum()>=8: o.append((h[m].mean(), h[m].var(ddof=1)/m.sum(), int(m.sum())))
    return o
O=[obs(p) for p in t.pairs]
def ml(ex):
    v=[q for i,o in enumerate(O) if i!=ex for q in o]; d=np.array([q[0] for q in v]); s=np.array([q[1] for q in v])
    g=np.arange(0,4,.01); L=[-.5*np.sum(np.log(k*k+s)+d*d/(k*k+s)) for k in g]; return g[int(np.argmax(L))],len(v)
if mode=="tau":
    print("all ten",ml(-1)); print("left one out",[float(round(ml(i)[0],2)) for i in range(10)])
else:
    seed=int(mode); rng=np.random.default_rng(seed); hits=0; w=[]; det=[]
    for i,p in enumerate(t.pairs):
        s=t.simulate(p,ml(i)[0],rng,ns=400); big=[k for k in np.argsort(-p.actual) if k!=PI["other"]][:5]
        lo,hi=np.percentile(s,[5,95],axis=0); h=[lo[k]<=p.actual[k]<=hi[k] for k in big]; hits+=sum(h); w.append(np.mean([hi[k]-lo[k] for k in big[:2]])); det.append(f"{p.label[-4:]}:{sum(h)}")
    print("seed",seed,"holding",hits,"of 50, width",round(float(np.mean(w))),*det)
