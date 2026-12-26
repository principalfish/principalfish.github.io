"""Which headline is closer to the result: the central seat count, or the simulation's average?
Part A: ten election pairs given the actual votes (errors centred on the truth).
Part B: 2017, 2019, 2024 end to end from the real campaign polls.
Today's engine is approximated (national 2.94, regional 1.5, seat 4.9, shared swing type 0.38).
Scratch only; read-only."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import bt7, e2e
from bt1 import build
from e2e import CFG, load_polls, regional_swing
from ukdata import load_pair, area_shares, NAMES
SIMS = 400
def scale(p):
    q = np.clip(p, 0.5, 99.5) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)
def run(base, target, d_seat, p0a, pn, pr, seed):
    rng = np.random.default_rng(seed); m = base.gb_mask(); g = base.region; ng = len(base.region_names); K = len(base.parties)
    ba = area_shares(base, g, ng); p0 = base.shares
    ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    sn = 2.94 * scale(pn) * (pn > 0.5); sr = 1.5 * scale(pr) * (ba > 0)
    def shares(d, lam):
        x = np.maximum(0, p0 + (1 - lam) * d + lam * d * ratio)
        return 100 * x / np.maximum(x.sum(axis=1, keepdims=True), 1e-9)
    central = np.bincount(shares(d_seat, 0.0).argmax(axis=1)[m], minlength=K)
    out = np.zeros((SIMS, K))
    for s in range(SIMS):
        en = rng.standard_normal(K) * sn; en -= sn ** 2 / (sn ** 2).sum() * en.sum()
        er = rng.standard_normal((ng, K)) * sr; er -= sr ** 2 / np.maximum((sr ** 2).sum(axis=1, keepdims=True), 1e-9) * er.sum(axis=1, keepdims=True)
        d = d_seat + en[None, :] * (p0a > 0) + er[g]
        x0 = shares(d, np.where(p0a > 0, rng.normal(0, 0.38), 0.0))
        e = rng.standard_normal(p0.shape) * 4.9 * scale(x0) * (x0 > 0); e -= (x0 / 100) * e.sum(axis=1, keepdims=True)
        out[s] = np.bincount(np.maximum(0, x0 + e).argmax(axis=1)[m], minlength=K)
    actual = np.bincount(target.winner[m], minlength=K)
    return actual, central, out.mean(axis=0), np.median(out, axis=0)
def report(label, base, res):
    actual, central, mean, med = res; top = [k for k in np.argsort(-actual) if actual[k] > 0][:5]
    ec = np.abs(central - actual).sum() / 2; em = np.abs(mean - actual).sum() / 2; ed = np.abs(med - actual).sum() / 2
    print(f"  {label:<12} central {ec:>5.0f}  average {em:>5.0f}  median {ed:>5.0f}   | " + "  ".join(f"{str(NAMES.get(base.parties[k], base.parties[k]))[:4]} {actual[k]}: {central[k]} / {mean[k]:.0f}" for k in top))
    return ec, em, ed
print("A. Given the actual votes (party: result: central / simulated average)")
tot = np.zeros(3); land = np.zeros(3)
for i, (label, base, target) in enumerate(bt7.ALL):
    d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); g = base.region; ng = len(base.region_names)
    one = np.where(m, 0, 1); pn = area_shares(target, one, 2)[0]; pr = area_shares(target, g, ng)
    r = np.array(report(label, base, run(base, target, d, p0a, pn, pr, 100 + i))); tot += r
    if label in bt7.LAND: land += r
print(f"  total: central {tot[0]:.0f}, average {tot[1]:.0f}, median {tot[2]:.0f}; landslides {land[0]:.0f} / {land[1]:.0f} / {land[2]:.0f}; other eight {tot[0] - land[0]:.0f} / {tot[1] - land[1]:.0f} / {tot[2] - land[2]:.0f}")
print("\nB. End to end from the campaign polls (60-day window, 15-day half-life)")
tot = np.zeros(3)
for y in (2017, 2019, 2024):
    c = CFG[y]; base, target = load_pair(c["base"], c["target"], c["alias"]); m = base.gb_mask(); g = base.region; ng = len(base.region_names)
    pid_of = dict(conservative=4, labour=1, libdems=5, ukip=c["ukip"], green=6, snp=8, plaidcymru=3, other=15)
    sw, _, _ = regional_swing(base, load_polls(y), c["day"], 15, 60, False, pid_of); ba = area_shares(base, g, ng)
    for pid in (8, 3):
        if pid in base.parties:
            k = base.parties.index(pid); sw[:, k] = np.where(ba[:, k] > 0, sw[:, k], 0)
    one = np.where(m, 0, 1); bn = area_shares(base, one, 2)[0]
    wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m]); wt /= wt.sum()
    pn = bn + (wt[:, None] * sw).sum(axis=0)
    tot += np.array(report(str(y), base, run(base, target, sw[g], ba[g], pn, ba + sw, 200 + y)))
print(f"  total: central {tot[0]:.0f}, average {tot[1]:.0f}, median {tot[2]:.0f}")
print("\nC. Insurgent parties given the actual votes (result: central / simulated average / 5%-95%)")
for label, base, target in bt7.ALL:
    if label[-4:] not in ("2015", "2017", "2024"): continue
    d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); g = base.region; ng = len(base.region_names)
    one = np.where(m, 0, 1); pn = area_shares(target, one, 2)[0]; pr = area_shares(target, g, ng); bn = area_shares(base, one, 2)[0]
    actual, central, mean, med = run(base, target, d, p0a, pn, pr, 300)
    for k, pid in enumerate(base.parties):
        nm = str(NAMES.get(pid, pid))
        if (pn[k] >= 3 or bn[k] >= 3) and nm[:3] not in ("Con", "Lab", "Lib", "LD", "SNP", "Oth"):
            print(f"  {label:<12} {nm[:12]:<12} GB share {bn[k]:.1f} -> {pn[k]:.1f}: {actual[k]}: {central[k]} / {mean[k]:.1f}")
