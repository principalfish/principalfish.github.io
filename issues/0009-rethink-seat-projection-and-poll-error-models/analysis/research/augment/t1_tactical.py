"""Tactical squeeze: in a seat where the top two (on the model's own projection) are Con and
exactly one of Lab/LD, the other left-of-Con parties (Lab, LD, Green) placed third or lower lose
a fraction s of their projected share to that Lab/LD challenger. Scotland variant: against the SNP,
Con/Lab/LD placed third or lower lose s2 to the unionist in the top two.
Regional vote shares are held to the truth by a flat compensating shift."""
import sys
from lib import *
L = [PI["lab"], PI["ld"], PI["green"]]; CON = PI["con"]; SNP = PI["snp"]
U = [PI["con"], PI["lab"], PI["ld"]]

def masks(x, pair):
    o = np.argsort(-x, axis=1); a, b = o[:, 0], o[:, 1]
    n = len(a); don = np.zeros_like(x, bool); rec = np.full(n, -1)
    for i in range(n):
        top = {a[i], b[i]}
        if CON in top:
            other = (top - {CON}).pop()
            if other in (PI["lab"], PI["ld"]):
                rec[i] = other
                for k in L:
                    if k not in top: don[i, k] = True
    return don, rec

def masks_scot(x, pair):
    o = np.argsort(-x, axis=1); a, b = o[:, 0], o[:, 1]
    n = len(a); don = np.zeros_like(x, bool); rec = np.full(n, -1)
    for i in range(n):
        top = {a[i], b[i]}
        if SNP in top:
            other = (top - {SNP}).pop()
            if other in U:
                rec[i] = other
                for k in U:
                    if k not in top: don[i, k] = True
    return don, rec

def apply(pair, s, s2=0.0, x=None):
    x0 = project(pair) if x is None else x
    y = x0.copy()
    for (mk, sv) in ((masks, s), (masks_scot, s2)):
        if sv == 0: continue
        don, rec = mk(x0, pair)
        moved = (x0 * don * sv)
        y -= moved
        idx = np.where(rec >= 0)[0]
        y[idx, rec[idx]] += moved[idx].sum(1)
    # hold regional shares: flat compensating shift per region (turnout-weighted by base votes)
    w = pair.bv.sum(1)
    for r in range(len(pair.regions)):
        m = pair.region == r
        for _ in range(3):
            cur = (y[m] * w[m, None]).sum(0) / w[m].sum()
            tgt = (x0[m] * w[m, None]).sum(0) / w[m].sum()
            y[m] = np.maximum(y[m] + (tgt - cur), 0)
            y[m] = 100 * y[m] / y[m].sum(1, keepdims=True)
    return y

def estimate(pair, mk):
    x0 = project(pair); don, rec = mk(x0, pair)
    num = den = 0.0
    xs = x0[don]; res = pair.p1[don] - x0[don]
    if len(xs) == 0: return float("nan"), 0
    return float(-(xs * res).sum() / (xs * xs).sum()), int((rec >= 0).sum())

if __name__ == "__main__":
    pairs = load()
    S = []; S2 = []
    print("measured squeeze per election (fraction of third-party projected share lost): anti-Con s, n seats; Scotland s2, n")
    for p in pairs:
        s, n = estimate(p, masks); s2, n2 = estimate(p, masks_scot); S.append(s); S2.append(0 if np.isnan(s2) else s2)
        print(f"  {p.label:12s} s={s:+.3f} n={n:3d}   s2={s2:+.3f} n={n2}")
    S = np.array(S); S2 = np.array(S2)
    print("mean s %.3f sd %.3f | mean s2 %.3f sd %.3f" % (S.mean(), S.std(ddof=1), S2.mean(), S2.std(ddof=1)))
    rows = []
    for i, p in enumerate(pairs):
        base = misalloc(seats(project(p)), p.actual)
        loo = np.delete(S, i).mean(); loo2 = np.delete(S2, i).mean()
        prior = S[:i].mean() if i >= 2 else 0.0
        r = [base,
             misalloc(seats(apply(p, S[i])), p.actual),
             misalloc(seats(apply(p, loo)), p.actual),
             misalloc(seats(apply(p, prior)), p.actual),
             misalloc(seats(apply(p, loo, loo2)), p.actual),
             misalloc(seats(apply(p, 0.10)), p.actual), misalloc(seats(apply(p, 0.20)), p.actual), misalloc(seats(apply(p, 0.30)), p.actual)]
        rows.append(r); print(p.label, r, " loo s=%.3f prior=%.3f" % (loo, prior))
    rows = np.array(rows)
    print("cols: base | oracle s | LOO mean s | prior-only mean s | LOO s + Scot s2 | s=.1 | s=.2 | s=.3")
    print("all ten ", rows.sum(0)); print("other 8 ", rows[[0,1,3,4,5,6,7,8]].sum(0)); print("1997+2024", rows[[2,9]].sum(0))
    p = pairs[-1]
    for s in (0, .1, .2, .3, S[-1]):
        print("2024 s=%.2f" % s, dict(zip(PARTIES, seats(apply(p, s)))))
