"""Today's polls: per pollster, how spread out are a party's English regional levels compared with
the 2024 result's spread? (1.0 = same spread; below 1 = flattened towards the national figure.)"""
import io, contextlib, collections, datetime as dt, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import now1
from now1 import polls, allrows, base, P, g, b_reg, reg_id, con
from ukdata import NAMES, NI
names = base.region_names; eng = [i for i, n in enumerate(names) if n not in ("Scotland", "Wales", NI)]
m = base.gb_mask(); wt = np.zeros(len(names)); np.add.at(wt, g[m], base.turnout[m]); ew = wt[eng] / wt[eng].sum()
pname = dict(con.execute("select id, name from pollsters"))
acc = collections.defaultdict(lambda: [0.0, 0.0, 0])
since = dt.date(2026, 6, 1)
for poll_id, ps, end in polls:
    if dt.date.fromisoformat(end) < since: continue
    rows = allrows.get(poll_id, {})
    for pid in (1, 4, 5, 2, 6):
        k = P.index(pid)
        y = np.array([rows.get((reg_id[names[i]], pid), np.nan) for i in eng])
        if np.isnan(y).any(): continue
        tot = np.array([sum(v for (r, _), v in rows.items() if r == reg_id[names[i]]) for i in eng])
        if (tot < 50).any(): continue
        y = 100 * y / tot
        x = b_reg[eng, k] - (ew * b_reg[eng, k]).sum(); yd = y - (ew * y).sum()
        a = acc[(pname.get(ps, ps), pid)]; a[0] += (x * yd).sum(); a[1] += (x * x).sum(); a[2] += 1
print(f"{'pollster':<22}" + "".join(f"{NAMES[p]:>14}" for p in (1, 4, 5, 2, 6)) + "   polls")
for name in sorted({k[0] for k in acc}):
    cells = []
    for pid in (1, 4, 5, 2, 6):
        a = acc.get((name, pid)); cells.append(f"{a[0] / a[1]:>14.2f}" if a and a[1] > 0 else f"{'':>14}")
    n = max(acc[(name, pid)][2] for pid in (1, 4, 5, 2, 6) if (name, pid) in acc)
    print(f"{name[:21]:<22}" + "".join(cells) + f"{n:>8}")
