"""Fall-size-dependent rule: the bigger a party's fall relative to its previous share in the
region, the more proportional the loss. Ten pairs, given true votes and under random poll error."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import bt7
from bt7 import ALL, LAND, labels, net, scale
from bt1 import build, proj
from ukdata import area_shares
def lam_size(d, p0a, lo, hi):
    f = np.divide(-d, p0a, out=np.zeros_like(d), where=p0a > 0)
    return np.where(d < 0, np.clip((f - lo) / (hi - lo), 0, 1), 0.0)
VARS = {"flat (today)": None, "fallers 0.6": 0.6, "fallers 1.0": 1.0, "by size of fall, 10%→40%": (0.10, 0.40), "by size of fall, 15%→45%": (0.15, 0.45), "by size of fall, 20%→50%": (0.20, 0.50), "by size of fall, 0%→50%": (0.0, 0.5)}
def lam_of(v, d, p0a):
    if v is None: return 0.0
    if isinstance(v, tuple): return lam_size(d, p0a, *v)
    return np.where(d < 0, v, 0.0)
print(f"{'given the actual votes':<28}" + "".join(f"{l[-4:]:>6}" for l in labels) + "  total  landslides  other eight")
for name, v in VARS.items():
    r = []
    for label, base, target in ALL:
        d, p0a = build(base, target, "Regions11"); r.append(net(base, target, proj(base, d, p0a, lam_of(v, d, p0a))))
    ls = sum(x for x, l in zip(r, labels) if l in LAND)
    print(f"{name:<28}" + "".join(f"{x:>6}" for x in r) + f"{sum(r):>7}{ls:>12}{sum(r) - ls:>13}")
SIMS = 200
print("\nexpected, with random national poll error")
for name, v in VARS.items():
    r = []
    for label, base, target in ALL:
        d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); K = d.shape[1]
        one = np.where(m, 0, 1); tn = area_shares(target, one, 2)[0]; sig = 2.94 * scale(tn) * (tn > 0.5)
        rg = np.random.default_rng(17); e = rg.standard_normal((SIMS, K)) * sig; e -= (sig ** 2 / (sig ** 2).sum())[None, :] * e.sum(axis=1, keepdims=True)
        tot = 0
        for s in range(SIMS):
            dd = d + e[s][None, :] * (p0a > 0); tot += net(base, target, proj(base, dd, p0a, lam_of(v, dd, p0a)))
        r.append(tot / SIMS)
    ls = sum(x for x, l in zip(r, labels) if l in LAND)
    print(f"{name:<28}" + "".join(f"{x:>6.0f}" for x in r) + f"{sum(r):>7.0f}{ls:>12.0f}{sum(r) - ls:>13.0f}")
