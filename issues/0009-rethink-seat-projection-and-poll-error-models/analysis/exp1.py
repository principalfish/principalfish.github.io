"""Which within-region rule is best ON AVERAGE when the national poll level is wrong by a
realistic random amount? True regional swings + random GB-level error, six pairs. Scratch only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
from bt4 import pairs, build, proj
from ukdata import NAMES, area_shares
rng = np.random.default_rng(5)
SIMS = 300
def scale(p): 
    q = np.clip(p, 0.5, 99.5) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)
LAMS = [0.0, 0.25, 0.5, 0.75, 1.0]
print("Expected net seats misallocated when the polls' GB level is off by a random error (per-party SD 2.94 at 30%, summing to zero)")
print(f"{'share of fall that is proportional':<36}" + "".join(f"{l:>12}" for l, _, _ in pairs) + "   total   excl. 2024")
rows = {l: [] for l in LAMS}; sd_rows = {l: [] for l in LAMS}; worst = {l: [] for l in LAMS}
for label, base, target in pairs:
    d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); K = d.shape[1]
    one = np.where(m, 0, 1); tn = area_shares(target, one, 2)[0]
    actual = np.bincount(target.winner[m], minlength=K)
    sig = 2.94 * scale(tn) * (tn > 0.5)
    errs = rng.standard_normal((SIMS, K)) * sig
    errs -= (sig ** 2 / (sig ** 2).sum())[None, :] * errs.sum(axis=1, keepdims=True)
    for lam in LAMS:
        nets = []
        for s in range(SIMS):
            dd = d + errs[s][None, :] * (p0a > 0)
            x = proj(base, dd, p0a, np.where(dd < 0, lam, 0.0))
            pred = np.bincount(x.argmax(axis=1)[m], minlength=K); nets.append(np.abs(pred - actual).sum() / 2)
        rows[lam].append(np.mean(nets)); sd_rows[lam].append(np.std(nets)); worst[lam].append(np.percentile(nets, 90))
for lam in LAMS:
    print(f"{lam:<36}" + "".join(f"{v:>12.1f}" for v in rows[lam]) + f"{sum(rows[lam]):>8.0f}{sum(rows[lam][:-1]):>10.0f}")
print("\n90th percentile (a bad polling year) of the same")
for lam in LAMS:
    print(f"{lam:<36}" + "".join(f"{v:>12.0f}" for v in worst[lam]) + f"{sum(worst[lam]):>8.0f}{sum(worst[lam][:-1]):>10.0f}")
