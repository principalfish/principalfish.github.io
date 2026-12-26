"""After the best simple swing rule (regions, losers proportional), what pattern is left?
Mean residual (actual - predicted share) for the seat's holder, the runner-up and the
third-placed party, by who held the seat. Scratch only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
from bt4 import pairs, build, proj
from ukdata import NAMES

def predict(base, target, lam_loss=1.0):
    d, p0a = build(base, target, "Regions11")
    return proj(base, d, p0a, np.where(d < 0, lam_loss, 0.0))

for label, base, target in pairs:
    mask = base.gb_mask(); x = predict(base, target); res = target.shares - x
    p0 = base.shares; order = np.argsort(-p0, axis=1)
    hold, second, third = order[:, 0], order[:, 1], order[:, 2]
    idx = np.arange(len(hold))
    print(f"\n{label}: mean residual in points (holder / runner-up / third) by 2019-style holder; n seats")
    for pid in (4, 1, 5, 8):
        if pid not in base.parties: continue
        k = base.parties.index(pid); sel = mask & (hold == k)
        if sel.sum() < 15: continue
        line = f"  held by {NAMES[pid]:<4} n={sel.sum():>3}: holder {res[idx, hold][sel].mean():+5.1f}  runner-up {res[idx, second][sel].mean():+5.1f}  third {res[idx, third][sel].mean():+5.1f}"
        # split by runner-up party
        parts = []
        for qid in (1, 4, 5, 8, 2, 14):
            if qid not in base.parties or qid == pid: continue
            q = base.parties.index(qid); s2 = sel & (second == q)
            if s2.sum() >= 12: parts.append(f"runner-up {NAMES[qid]} (n={s2.sum()}): {NAMES[qid]} {res[s2, q].mean():+.1f}, holder {res[s2, k].mean():+.1f}")
        print(line + ("   |   " + "; ".join(parts) if parts else ""))
    # marginality: residual of runner-up vs holder by baseline majority
    maj = (p0[idx, hold] - p0[idx, second])
    for lo, hi in ((0, 10), (10, 20), (20, 100)):
        s = mask & (maj >= lo) & (maj < hi)
        print(f"    majority {lo:>2}-{hi:<3}: n={s.sum():>3} holder {res[idx, hold][s].mean():+5.1f} runner-up {res[idx, second][s].mean():+5.1f}")
