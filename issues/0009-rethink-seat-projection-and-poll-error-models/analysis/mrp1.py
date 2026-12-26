"""Benchmark the site's votes->seats conversion against published MRPs at the SAME GB vote shares.
Uses the site's regional poll pattern at the MRP's date, shifted so the implied GB shares match
the MRP's headline. Also adds seat-level noise to show the expected-seats version. Scratch only."""
import io, contextlib, datetime as dt, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import now1
from now1 import averages, swings, project, seats, base, P, g, b_reg, K
m = base.gb_mask(); wt = base.turnout * m
rng = np.random.default_rng(2)
def scale(p):
    q = np.clip(p, 0.5, 99.5) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)
def gbshare(x): return (x * wt[:, None]).sum(axis=0) / wt.sum()
def fit(d, target, kw):
    d = d.copy()
    for _ in range(25):
        x = project(d, **kw); now = gbshare(x)
        for pid, t in target.items():
            k = P.index(pid); d[:, k] += (t - now[k]) * (b_reg[:, k] > 0)
    return d
def expected(d, kw, sims=300):
    x0 = project(d, **kw); out = np.zeros(K)
    for _ in range(sims):
        e = rng.standard_normal(x0.shape) * 4.9 * scale(x0) * (x0 > 0); e -= (x0 / 100) * e.sum(axis=1, keepdims=True)
        out += np.bincount(np.maximum(0, x0 + e).argmax(axis=1), minlength=K)
    return out / sims
CASES = [("YouGov MRP, Sept 2025", dt.date(2025, 9, 20), {4: 17, 1: 21, 5: 15, 2: 27, 6: 11}, "Con 45, Lab 144, LD 78, Ref 311 (271–342), Grn 7, SNP 37, PC 6"),
         ("More in Common MRP, July 2026", dt.date(2026, 7, 15), {4: 21, 1: 21, 5: 12, 2: 27, 6: 10}, "Con 96, Lab 110, LD 66, Ref 293, Grn 10, SNP 37, PC 9"),
         ("YouGov MRP, Sept 2026", dt.date(2026, 9, 20), {4: 21, 1: 24, 5: 12, 2: 22, 6: 12}, "Con 130 (105–150), Lab 241 (197–274), LD 71, Ref 123 (86–166), Grn 9, SNP 40, PC 15")]
order = [P.index(p) for p in (4, 1, 5, 2, 6, 8, 3)]
for name, date, target, mrp in CASES:
    d0, _ = swings(averages(date))
    print(f"\n{name}: GB shares Con {target[4]}, Lab {target[1]}, LD {target[5]}, Ref {target[2]}, Grn {target[6]}\n   MRP seats:  {mrp}")
    print(f"   {'site rule at the same shares':<44}  Con  Lab   LD  Ref  Grn  SNP   PC")
    for rn, kw in (("flat (today), central", {}), ("fallers half proportional, central", {"lam_loss": 0.5}), ("fallers fully proportional, central", {"lam_loss": 1.0})):
        d = fit(d0, target, kw); s = seats(project(d, **kw))
        print(f"   {rn:<44}" + "".join(f"{s[k]:>5}" for k in order))
        ex = expected(d, kw)
        print(f"   {rn.replace(', central', ', averaged over seat noise'):<44}" + "".join(f"{ex[k]:>5.0f}" for k in order))
