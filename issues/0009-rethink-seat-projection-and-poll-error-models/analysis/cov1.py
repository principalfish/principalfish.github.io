"""Prototype: leave-one-pair-out coverage of seat totals, given actual regional votes, for
(a) today's rule (flat swing, one shared swing-type factor around 0) and
(b) party-specific swing type: falling parties around a fitted mean, rising parties around theirs.
Approximate re-implementation for comparison only; scratch analysis."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
from bt4 import pairs, build
from ukdata import NAMES, area_shares
rng = np.random.default_rng(11)
SIMS = 600

def scale(p):
    q = np.clip(p, 0, 100) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)

def gb_swing(base, target):
    one = np.where(base.gb_mask(), 0, 1)
    return (area_shares(target, one, 2) - area_shares(base, one, 2))[0], area_shares(base, one, 2)[0]

# 1. within-region swing type per party and pair
cases = []   # (pair index, party id, GB swing, lam_hat)
for i, (label, base, target) in enumerate(pairs):
    d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); p0, p1 = base.shares, target.shares
    D, P0 = gb_swing(base, target)
    for k, pid in enumerate(base.parties):
        if pid == 15 or P0[k] < 3 or abs(D[k]) < 2: continue
        sel = m & (p0[:, k] > 0) & (p1[:, k] > 0) & (p0a[:, k] > 1)
        x = (d[:, k] * (p0[:, k] / np.where(p0a[:, k] > 0, p0a[:, k], 1) - 1))[sel]; y = (p1[:, k] - p0[:, k] - d[:, k])[sel]
        if sel.sum() < 30: continue
        cases.append((i, pid, D[k], float((x * y).sum() / (x * x).sum())))
print("Swing type inside regions (0 = flat, 1 = proportional), parties whose GB share moved 2+ points")
for i, pid, D, lam in cases:
    print(f"  {pairs[i][0]:<11} {NAMES.get(pid, pid):<5} swing {D:+6.1f}  type {lam:+.2f}")
fall = [c for c in cases if c[2] < 0]; rise = [c for c in cases if c[2] > 0]
print(f"falling parties: n={len(fall)} mean {np.mean([c[3] for c in fall]):.2f} SD {np.std([c[3] for c in fall], ddof=1):.2f};  rising: n={len(rise)} mean {np.mean([c[3] for c in rise]):.2f} SD {np.std([c[3] for c in rise], ddof=1):.2f}")

def simulate(base, d, p0a, lam_draw, sigma_seat=4.9, tdf=None):
    p0 = base.shares; ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    m = base.gb_mask(); out = np.zeros((SIMS, p0.shape[1]), dtype=int)
    x0 = np.maximum(0, p0 + d); sd = sigma_seat * scale(100 * x0 / x0.sum(axis=1, keepdims=True)); w = x0 / x0.sum(axis=1, keepdims=True)
    for s in range(SIMS):
        lam = np.where(p0a > 0, lam_draw(d), 0.0)
        e = rng.standard_normal(p0.shape) * sd
        if tdf: e *= np.sqrt(tdf / rng.chisquare(tdf, size=p0.shape)) * np.sqrt((tdf - 2) / tdf)
        e -= w * e.sum(axis=1, keepdims=True)
        x = np.maximum(0, p0 + (1 - lam) * d + lam * d * ratio + e)
        out[s] = np.bincount(x.argmax(axis=1)[m], minlength=p0.shape[1])
    return out

tot = {"today": [0, 0], "party-specific": [0, 0], "party-specific, fat seat tails": [0, 0]}
detail = []
for i, (label, base, target) in enumerate(pairs):
    d, p0a = build(base, target, "Regions11"); m = base.gb_mask()
    actual = np.bincount(target.winner[m], minlength=len(base.parties))
    top = [k for k in np.argsort(-actual) if base.parties[k] != 15][:5]
    fo = [c[3] for c in cases if c[0] != i and c[2] < 0]; ro = [c[3] for c in cases if c[0] != i and c[2] > 0]
    muL, sdL = np.mean(fo), max(np.std(fo, ddof=1), 0.2); muG, sdG = np.mean(ro), max(np.std(ro, ddof=1), 0.2)
    K = d.shape[1]
    def today(dd): return np.full(dd.shape, rng.normal(0, 0.38))
    def party(dd):
        lf = rng.normal(muL, sdL, K); lg = rng.normal(muG, sdG, K)
        return np.where(dd < 0, lf[None, :], lg[None, :])
    for name, fn, tdf in (("today", today, None), ("party-specific", party, None), ("party-specific, fat seat tails", party, 4)):
        sims = simulate(base, d, p0a, fn, tdf=tdf)
        lo, med, hi = np.percentile(sims, [5, 50, 95], axis=0)
        inside = [(lo[k] <= actual[k] <= hi[k]) for k in top]
        tot[name][0] += sum(inside); tot[name][1] += len(top)
        detail.append(f"  {label:<11} {name:<32} fitted fall {muL:.2f}±{sdL:.2f} rise {muG:.2f}±{sdG:.2f} | " + "  ".join(f"{NAMES.get(base.parties[k], base.parties[k])} {actual[k]} [{lo[k]:.0f},{med[k]:.0f},{hi[k]:.0f}]{'' if ok else '*'}" for k, ok in zip(top, inside)))
print("\nSeat totals: actual [5%, median, 95%]; * = outside")
print("\n".join(detail))
print("\nCoverage of the 90% range, top five parties per pair, six pairs:", {k: f"{a}/{b}" for k, (a, b) in tot.items()})
