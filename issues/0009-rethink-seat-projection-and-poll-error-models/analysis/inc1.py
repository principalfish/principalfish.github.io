"""First-term incumbency: do seats a party GAINED at the previous election behave differently
at the next one? Residuals from the regions + falling-parties-proportional rule. Scratch only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
from bt4 import pairs, build, proj
from ukdata import NAMES
byl = {l: (b, t) for l, b, t in pairs}
chains = [("2005n→2010", "2010→2015"), ("2010→2015", "2015→2017"), ("2015→2017", "2017→2019")]
tot = {}
for prev_l, cur_l in chains:
    pb, pt = byl[prev_l]; base, target = byl[cur_l]
    # align by seat name (2005n fixture and the database share names and regions for map 1)
    idx_prev = {(n, pb.region_names[r]): i for i, (n, r) in enumerate(zip(pb.seat_names, pb.region))}
    order = [idx_prev.get((n, base.region_names[r]), -1) for n, r in zip(base.seat_names, base.region)]
    ok = np.array([o >= 0 for o in order]); o = np.array([max(x, 0) for x in order])
    prev_win_before = np.array([pb.parties[k] for k in pb.shares.argmax(axis=1)])[o]
    win_now = np.array([base.parties[k] for k in base.winner])
    gained = ok & (prev_win_before != win_now) & base.gb_mask()
    held = ok & (prev_win_before == win_now) & base.gb_mask()
    d, p0a = build(base, target, "Regions11"); x = proj(base, d, p0a, np.where(d < 0, 1.0, 0.0))
    res = target.shares - x; idx = np.arange(len(win_now)); h = base.winner
    p0 = base.shares; srt = np.argsort(-p0, axis=1); second = srt[:, 1]
    maj = p0[idx, srt[:, 0]] - p0[idx, srt[:, 1]]
    lead_res = res[idx, h] - res[idx, second]          # holder minus runner-up residual
    print(f"\n{cur_l}: seats gained at the previous election n={gained.sum()}, held n={held.sum()}")
    print(f"  holder's residual: gained {res[idx, h][gained].mean():+.2f}, held {res[idx, h][held].mean():+.2f};  lead residual (holder minus runner-up): gained {lead_res[gained].mean():+.2f}, held {lead_res[held].mean():+.2f}")
    for pid in (4, 1, 8, 5):
        if pid not in base.parties: continue
        g = gained & (win_now == pid)
        if g.sum() >= 8: print(f"    gained by {NAMES[pid]:<4} n={g.sum():>3}: holder residual {res[idx, h][g].mean():+.2f}, lead residual {lead_res[g].mean():+.2f}")
    mask = base.gb_mask(); actual = np.bincount(target.winner[mask], minlength=len(base.parties))
    for b in (0, 1, 2, 3):
        y = x.copy(); y[idx[gained], h[gained]] += b; y[idx[gained], second[gained]] -= np.minimum(b, y[idx[gained], second[gained]])
        pred = np.bincount(y.argmax(axis=1)[mask], minlength=len(base.parties))
        tot.setdefault(b, []).append((int(np.abs(pred - actual).sum() // 2), int((y.argmax(axis=1)[mask] != target.winner[mask]).sum())))
print("\nFirst-term bonus b points to the holder (taken from the runner-up) in seats gained last time:")
for b, v in tot.items(): print(f"  b={b}: net seats misallocated {[a for a, _ in v]} total {sum(a for a, _ in v)};  wrong seats {[w for _, w in v]} total {sum(w for _, w in v)}")
