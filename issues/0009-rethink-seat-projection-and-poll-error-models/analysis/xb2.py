"""Is the between-region pattern in the crossbreaks just proportional swing? Read-only.
Regress regional deviation on what a proportional rule predicts: D_k * (P0_rk / P0_k - 1).
Slope ~ lambda (0 = uniform, 1 = proportional). Also the same regression on actual elections."""
import numpy as np, collections, sqlite3
import xb1
from xb1 import recs, base_r, base_nat, reg, PARTIES, NAMES
from ukdata import load_pair, area_shares, NI

con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
# national swing per quarter per party: mean over polls of national share - baseline
natsw = collections.defaultdict(list)
for poll_id, end, pollster in xb1.polls:
    q = end[:4] + "Q" + str((int(end[5:7]) - 1) // 3 + 1)
    for k in PARTIES:
        if (None, k) in xb1.rows.get(poll_id, {}):
            natsw[(q, k)].append(xb1.rows[poll_id][(None, k)] - base_nat[k])
natsw = {c: np.mean(v) for c, v in natsw.items()}
cells = collections.defaultdict(list)
for q, ps, rid, k, dev, m, n in recs:
    cells[(q, rid, k)].append(dev)
print("Crossbreaks: slope of regional deviation on the proportional prediction, by party and quarter")
print(f"{'quarter':<8}" + "".join(f"{NAMES[k]+' swing/slope/r':>24}" for k in PARTIES))
for q in sorted({c[0] for c in cells}):
    line = f"{q:<8}"
    for k in PARTIES:
        xs, ys = [], []
        for (qq, rid, kk), v in cells.items():
            if qq != q or kk != k or len(v) < 5: continue
            xs.append(natsw[(q, k)] * (base_r[rid].get(k, 0) / base_nat[k] - 1)); ys.append(np.mean(v))
        xs, ys = np.array(xs), np.array(ys)
        if len(xs) < 8 or xs.std() == 0: line += f"{'':>24}"; continue
        slope = (xs * ys).sum() / (xs * xs).sum()
        line += f"{natsw[(q,k)]:>+9.1f} {slope:>+6.2f} {np.corrcoef(xs, ys)[0,1]:>+6.2f}"
    print(line)

print("\nActual elections: same regression across the 11 GB regions (slope = lambda)")
for label, b, t, alias in [("2010→2015", 2, 3, None), ("2015→2017", 3, 4, None), ("2017→2019", 4, 5, None), ("2019n→2024", 2522, 1, {14: 2})]:
    base, target = load_pair(b, t, alias)
    g = base.region; ng = len(base.region_names)
    b_r, t_r = area_shares(base, g, ng), area_shares(target, g, ng)
    one = np.where(base.gb_mask(), 0, 1)
    b_n, t_n = area_shares(base, one, 2)[0], area_shares(target, one, 2)[0]
    keep = [i for i, n in enumerate(base.region_names) if n != NI]
    out = []
    for pid in (1, 4, 5, 14, 2, 6):
        if pid not in base.parties: continue
        k = base.parties.index(pid)
        if b_n[k] < 1: continue
        D = t_n[k] - b_n[k]
        x = D * (b_r[keep, k] / b_n[k] - 1); y = (t_r[keep, k] - b_r[keep, k]) - D
        out.append(f"{NAMES.get(pid,pid)} D={D:+.1f} λ={ (x*y).sum()/(x*x).sum():+.2f} r={np.corrcoef(x,y)[0,1]:+.2f}")
    print(f"  {label}: " + "; ".join(out))

print("\nActual elections: seat-level slope within regions (seat change minus regional swing on D_r*(p0/P0_r - 1))")
for label, b, t, alias in [("2010→2015", 2, 3, None), ("2015→2017", 3, 4, None), ("2017→2019", 4, 5, None), ("2019n→2024", 2522, 1, {14: 2})]:
    base, target = load_pair(b, t, alias)
    g = base.region; ng = len(base.region_names)
    b_r, t_r = area_shares(base, g, ng), area_shares(target, g, ng)
    m = base.gb_mask(); p0, p1 = base.shares, target.shares
    out = []
    for pid in (1, 4, 5, 14, 2, 6, 8):
        if pid not in base.parties: continue
        k = base.parties.index(pid)
        sel = m & (p0[:, k] > 0) & (p1[:, k] > 0) & (b_r[g, k] > 1)
        D = (t_r - b_r)[g, k]
        x = (D * (p0[:, k] / np.where(b_r[g, k] > 0, b_r[g, k], 1) - 1))[sel]; y = (p1[:, k] - p0[:, k] - D)[sel]
        if sel.sum() < 30 or (x * x).sum() == 0: continue
        out.append(f"{NAMES.get(pid,pid)} λ={(x*y).sum()/(x*x).sum():+.2f} r={np.corrcoef(x,y)[0,1]:+.2f}")
    print(f"  {label}: " + "; ".join(out))
