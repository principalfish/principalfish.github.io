"""2026 House: where did the model's seat errors come from? Read-only."""
import sqlite3, numpy as np
from us1 import load, margin, D, R, REDRAWN
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
m, a, b = load(104621), load(106327), load(101102)
def two(d):
    dv, rv = d["votes"].get(D, 0), d["votes"].get(R, 0)
    return 100 * (dv - rv) / (dv + rv) if dv > 0 and rv > 0 else None
polled = {n for (n,) in con.execute("select distinct s.seat_name from polls p join seats s on s.id=p.seat_id where p.map_id=21")}
rows = []
for s in a:
    if s[:2] in REDRAWN: continue
    mb, ma, mm = two(b[s]), two(a[s]), two(m[s])
    if None in (mb, ma, mm): continue
    rows.append((s, mb, mm, ma, s in polled))
arr = np.array([(r[1], r[2], r[3]) for r in rows])
swing_actual = arr[:, 2] - arr[:, 0]; swing_model = arr[:, 1] - arr[:, 0]
print(f"Seats contested by both parties in 2024 and 2026, not redrawn: {len(rows)}")
print(f"  two-party margin swing 2024→2026: actual mean {swing_actual.mean():+.2f} median {np.median(swing_actual):+.2f} SD {swing_actual.std():.2f};  model mean {swing_model.mean():+.2f} SD {swing_model.std():.2f}")
err = arr[:, 1] - arr[:, 2]
print(f"  model error on margin: mean {err.mean():+.2f}, median {np.median(err):+.2f}, SD {err.std():.2f}, MAE {np.abs(err).mean():.2f}, median abs {np.median(np.abs(err)):.2f}")
resid = swing_actual - swing_actual.mean()
print(f"  pure uniform swing with the TRUE mean swing: SD of seat residual {resid.std():.2f}, median abs {np.median(np.abs(resid)):.2f}, share within 5 pts {np.mean(np.abs(resid) < 5):.2f}, >10 pts {np.mean(np.abs(resid) > 10):.2f}")
wrong_true_uns = int(np.sum(np.sign(arr[:, 0] + swing_actual.mean()) != np.sign(arr[:, 2])))
print(f"  wrong winners: model {int(np.sum(np.sign(arr[:,1]) != np.sign(arr[:,2])))}, uniform swing with true mean swing {wrong_true_uns}")
pol = np.array([r[4] for r in rows])
print(f"  seats with district polls: {pol.sum()}; model MAE there {np.abs(err[pol]).mean():.2f} vs uniform-with-model-swing MAE {np.abs((arr[pol,0]+np.median(swing_model[~pol])) - arr[pol,2]).mean():.2f}")
print(f"  model's swing in unpolled seats: median {np.median(swing_model[~pol]):+.2f} (SD {swing_model[~pol].std():.2f})")
# relation of swing to baseline margin (does the swing shrink in safe seats?)
x = arr[:, 0]; slope = np.polyfit(x, swing_actual, 1)
print(f"  actual swing vs 2024 margin: slope {slope[0]:+.3f} per point, intercept {slope[1]:+.2f}  (uniform swing assumes slope 0)")
for lo, hi in ((-100, -30), (-30, -10), (-10, 10), (10, 30), (30, 100)):
    sel = (x >= lo) & (x < hi)
    print(f"    2024 margin {lo:+4d}..{hi:+4d}: n={sel.sum():>3} mean actual swing {swing_actual[sel].mean():+.2f}  SD {swing_actual[sel].std():.2f}")
worst = sorted(rows, key=lambda r: -abs(r[2] - r[3]))[:12]
print("  largest model errors:", ", ".join(f"{r[0]}(24 {r[1]:+.0f}, model {r[2]:+.0f}, actual {r[3]:+.0f}{', polled' if r[4] else ''})" for r in worst))
