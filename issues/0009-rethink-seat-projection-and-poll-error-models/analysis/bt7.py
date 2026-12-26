"""Ten election pairs in one table: grouping and within-region rule, given actual votes;
then expected error under random national poll error. Scratch only."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import bt4, bt6
    from bt2 import proj_plt
from bt1 import build, proj
from ukdata import area_shares
ALL = [bt6.old_pairs[2], bt6.old_pairs[1], bt6.old_pairs[0], bt4.pairs[0], bt6.old_pairs[3]] + bt4.pairs[1:]
LAND = {"1992n→1997", "2019n→2024"}
labels = [l for l, _, _ in ALL]
def net(base, target, x):
    m = base.gb_mask(); K = len(base.parties)
    return int(np.abs(np.bincount(x.argmax(axis=1)[m], minlength=K) - np.bincount(target.winner[m], minlength=K)).sum() // 2)
RULES = {"one GB swing, flat": ("GB", 0.0), "nations, flat": ("Nations3", 0.0), "regions, flat (today)": ("Regions11", 0.0), "regions, fallers 0.3": ("Regions11", 0.3),
         "regions, fallers 0.6": ("Regions11", 0.6), "regions, fallers 1.0": ("Regions11", 1.0), "regions, transfer": ("Regions11", "plt"), "one GB swing, fallers 0.6": ("GB", 0.6)}
print(f"{'net seats misallocated':<28}" + "".join(f"{l[-4:]:>6}" for l in labels) + "  total  landslides  other eight")
for name, (grp, lam) in RULES.items():
    v = []
    for label, base, target in ALL:
        d, p0a = build(base, target, grp)
        v.append(net(base, target, proj_plt(base, d, p0a, 0.0) if lam == "plt" else proj(base, d, p0a, np.where(d < 0, lam, 0.0))))
    ls = sum(x for x, l in zip(v, labels) if l in LAND)
    print(f"{name:<28}" + "".join(f"{x:>6}" for x in v) + f"{sum(v):>7}{ls:>12}{sum(v) - ls:>13}")
rng = np.random.default_rng(9); SIMS = 200
def scale(p):
    q = np.clip(p, 0.5, 99.5) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)
print("\nExpected net seats misallocated when the polls' GB level is wrong by a random amount (SD 2.94 at 30%)")
for lam in (0.0, 0.3, 0.6, 1.0):
    v = []
    for label, base, target in ALL:
        d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); K = d.shape[1]
        one = np.where(m, 0, 1); tn = area_shares(target, one, 2)[0]; sig = 2.94 * scale(tn) * (tn > 0.5)
        r = np.random.default_rng(17); e = r.standard_normal((SIMS, K)) * sig; e -= (sig ** 2 / (sig ** 2).sum())[None, :] * e.sum(axis=1, keepdims=True)
        v.append(np.mean([net(base, target, proj(base, d + e[s][None, :] * (p0a > 0), p0a, np.where(d + e[s][None, :] < 0, lam, 0.0))) for s in range(SIMS)]))
    ls = sum(x for x, l in zip(v, labels) if l in LAND)
    print(f"{'regions, fallers ' + str(lam):<28}" + "".join(f"{x:>6.0f}" for x in v) + f"{sum(v):>7.0f}{ls:>12.0f}{sum(v) - ls:>13.0f}")
