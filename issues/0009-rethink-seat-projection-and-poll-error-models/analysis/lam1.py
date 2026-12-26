"""Does the BETWEEN-region pattern of a party's swing predict its WITHIN-region pattern?
If so, the crossbreaks tell us each party's swing type before the election. Scratch only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
from bt4 import pairs, build
from ukdata import NAMES, area_shares, NI
out = []
for label, base, target in pairs:
    d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); p0, p1 = base.shares, target.shares
    g = base.region; ng = len(base.region_names)
    b_r, t_r = area_shares(base, g, ng), area_shares(target, g, ng)
    one = np.where(m, 0, 1); b_n, t_n = area_shares(base, one, 2)[0], area_shares(target, one, 2)[0]
    keep = [i for i, n in enumerate(base.region_names) if n != NI]
    for k, pid in enumerate(base.parties):
        if pid in (15, 8, 3) or b_n[k] < 3 or abs(t_n[k] - b_n[k]) < 2: continue
        D = t_n[k] - b_n[k]
        x = D * (b_r[keep, k] / b_n[k] - 1); y = (t_r[keep, k] - b_r[keep, k]) - D
        between = float((x * y).sum() / (x * x).sum())
        sel = m & (p0[:, k] > 0) & (p1[:, k] > 0) & (p0a[:, k] > 1)
        xs = (d[:, k] * (p0[:, k] / np.where(p0a[:, k] > 0, p0a[:, k], 1) - 1))[sel]; ys = (p1[:, k] - p0[:, k] - d[:, k])[sel]
        within = float((xs * ys).sum() / (xs * xs).sum())
        out.append((label, NAMES.get(pid, pid), D, between, within))
        print(f"{label:<11} {NAMES.get(pid, pid):<5} swing {D:+6.1f}  between regions {between:+.2f}  within regions {within:+.2f}")
a = np.array([(o[3], o[4]) for o in out]); 
print(f"\ncorrelation between the two, all {len(a)} cases: {np.corrcoef(a[:,0], a[:,1])[0,1]:.2f}")
big = np.array([(o[3], o[4]) for o in out if abs(o[2]) >= 5])
print(f"cases with a swing of 5+ points (n={len(big)}): correlation {np.corrcoef(big[:,0], big[:,1])[0,1]:.2f}; within = {np.polyfit(big[:,0], big[:,1], 1)[0]:.2f} x between + {np.polyfit(big[:,0], big[:,1], 1)[1]:.2f}")
