"""Undo the flattening: stretch each English region's polled deviation from the England figure by
1/a, then project. End to end on 2017, 2019, 2024, and on today's published date. Scratch only."""
import io, contextlib, datetime as dt, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import e2e, now1
from e2e import CFG, load_polls, regional_swing
from bt1 import proj
from ukdata import load_pair, area_shares, NAMES, NI

def stretch(sw, ba, wt, names, a, parties):
    eng = [i for i, n in enumerate(names) if n not in ("Scotland", "Wales", NI)]; ew = wt[eng] / wt[eng].sum()
    out = sw.copy(); poll = ba + sw
    for k, pid in enumerate(parties):
        if pid in (8, 3, 15): continue
        mean = (ew * poll[eng, k]).sum(); out[eng, k] = mean + (poll[eng, k] - mean) / a - ba[eng, k]
    return out
print("End to end, today's averaging settings; net seats misallocated [2017, 2019, 2024]")
for a in (1.0, 0.9, 0.82, 0.7):
    res = {"flat": [], "fallers 0.6": []}
    for year in (2017, 2019, 2024):
        c = CFG[year]; base, target = load_pair(c["base"], c["target"], c["alias"]); m = base.gb_mask()
        pid_of = dict(conservative=4, labour=1, libdems=5, ukip=c["ukip"], green=6, snp=8, plaidcymru=3, other=15)
        sw, _, _ = regional_swing(base, load_polls(year), c["day"], 15, 60, False, pid_of)
        g = base.region; names = base.region_names; ng = len(names); K = len(base.parties); ba = area_shares(base, g, ng)
        for pid in (8, 3):
            if pid in base.parties:
                k = base.parties.index(pid); sw[:, k] = np.where(ba[:, k] > 0, sw[:, k], 0)
        wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m])
        s = stretch(sw, ba, wt, names, a, base.parties); actual = np.bincount(target.winner[m], minlength=K)
        for rn, lam in (("flat", 0.0), ("fallers 0.6", 0.6)):
            d = s[g]; x = proj(base, d, ba[g], np.where(d < 0, lam, 0.0))
            res[rn].append(int(np.abs(np.bincount(x.argmax(axis=1)[m], minlength=K) - actual).sum() // 2))
    print(f"  spread restored by 1/{a:<4}: flat {res['flat']} total {sum(res['flat'])};  fallers 0.6 {res['fallers 0.6']} total {sum(res['fallers 0.6'])}")

from now1 import averages, swings, project, seats, base as nb, P, g as ng_, b_reg
m = nb.gb_mask(); wt = np.zeros(len(nb.region_names)); np.add.at(wt, ng_[m], nb.turnout[m])
order = [P.index(p) for p in (1, 4, 2, 5, 6, 8, 3)]
for date in (dt.date(2026, 12, 22), dt.date(2026, 6, 1)):
    d0, _ = swings(averages(date))
    print(f"\n{date}: seats  Lab  Con  Ref   LD  Grn  SNP   PC")
    for a in (1.0, 0.82, 0.7):
        d = stretch(d0, b_reg, wt, nb.region_names, a, P)
        for rn, kw in (("flat", {}), ("fallers 0.6", {"lam_loss": 0.6})):
            s = seats(project(d, **kw)); print(f"  spread restored by 1/{a:<4} {rn:<12}" + "".join(f"{s[k]:>5}" for k in order))
