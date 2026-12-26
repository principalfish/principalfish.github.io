"""End to end: do English regional crossbreaks help beyond treating Scotland and Wales separately?
And how wrong was the GB level under each averaging speed? Scratch only."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import e2e
from e2e import CFG, load_polls, regional_swing
from bt1 import proj
from ukdata import load_pair, area_shares, NAMES, NI
tot = {}
for hl, win in ((15, 60), (4, 21)):
    for year in (2017, 2019, 2024):
        c = CFG[year]; base, target = load_pair(c["base"], c["target"], c["alias"]); m = base.gb_mask()
        pid_of = dict(conservative=4, labour=1, libdems=5, ukip=c["ukip"], green=6, snp=8, plaidcymru=3, other=15)
        sw, _, _ = regional_swing(base, load_polls(year), c["day"], hl, win, False, pid_of)
        g = base.region; names = base.region_names; ng = len(names); K = len(base.parties)
        ba = area_shares(base, g, ng)
        for pid in (8, 3):
            if pid in base.parties:
                k = base.parties.index(pid); sw[:, k] = np.where(ba[:, k] > 0, sw[:, k], 0)
        wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m])
        eng = [i for i, n in enumerate(names) if n not in ("Scotland", "Wales", NI)]
        nat = sw.copy(); nat[eng] = (wt[eng, None] * sw[eng]).sum(axis=0) / wt[eng].sum()
        one = np.where(m, 0, 1); bn, tn = area_shares(base, one, 2)[0], area_shares(target, one, 2)[0]
        lvl = (wt[:, None] * sw).sum(axis=0) / wt.sum() - (tn - bn)
        actual = np.bincount(target.winner[m], minlength=K)
        for name, s in (("eleven regions", sw), ("three nations", nat)):
            for rn, lam in (("flat", 0.0), ("fallers 0.6", 0.6)):
                d = s[g]; x = proj(base, d, ba[g], np.where(d < 0, lam, 0.0))
                tot.setdefault((hl, name, rn), []).append(int(np.abs(np.bincount(x.argmax(axis=1)[m], minlength=K) - actual).sum() // 2))
        ks = [base.parties.index(p) for p in (1, 4)]
        print(f"half-life {hl}d, {year}: GB level error Lab {lvl[ks[0]]:+.1f}, Con {lvl[ks[1]]:+.1f}, lead error {abs((lvl[ks[0]] - lvl[ks[1]])):.1f}")
print()
for k, v in tot.items(): print(f"half-life {k[0]:>2}d  {k[1]:<15} {k[2]:<12} {v}  total {sum(v)}")
