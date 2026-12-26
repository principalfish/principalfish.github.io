"""Are crossbreak regional LEVELS pulled towards the national figure (attenuated)?
Compare each region's deviation from GB in the final polls with the same deviation in the result."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import e2e
from e2e import CFG, load_polls, regional_swing
from ukdata import load_pair, area_shares, NAMES, NI
allx, ally = [], []
for year in (2017, 2019, 2024):
    c = CFG[year]; base, target = load_pair(c["base"], c["target"], c["alias"]); m = base.gb_mask()
    pid_of = dict(conservative=4, labour=1, libdems=5, ukip=c["ukip"], green=6, snp=8, plaidcymru=3, other=15)
    sw, _, _ = regional_swing(base, load_polls(year), c["day"], 15, 60, False, pid_of)
    g = base.region; names = base.region_names; ng = len(names)
    ba, ta = area_shares(base, g, ng), area_shares(target, g, ng)
    wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m]); wt /= wt.sum()
    poll = ba + sw; pn = (wt[:, None] * poll).sum(axis=0); tn = (wt[:, None] * ta).sum(axis=0); bn = (wt[:, None] * ba).sum(axis=0)
    eng = [i for i, n in enumerate(names) if n not in ("Scotland", "Wales", NI)]
    engw = wt[eng] / wt[eng].sum()
    out = []
    for pid in (4, 1, 5):
        k = base.parties.index(pid)
        x = ta[eng, k] - (engw * ta[eng, k]).sum(); y = poll[eng, k] - (engw * poll[eng, k]).sum(); b = ba[eng, k] - (engw * ba[eng, k]).sum()
        s = float((x * y).sum() / (x * x).sum()); sb = float((x * b).sum() / (x * x).sum())
        out.append(f"{NAMES[pid]} polls {s:.2f} (previous result {sb:.2f}, r {np.corrcoef(x, y)[0, 1]:.2f})")
        allx += list(x); ally += list(y)
    print(f"{year}: slope of the nine English regions' deviation from England, polls against result: " + "; ".join(out))
allx, ally = np.array(allx), np.array(ally)
print(f"pooled slope {float((allx * ally).sum() / (allx * allx).sum()):.2f}, correlation {np.corrcoef(allx, ally)[0, 1]:.2f}, n={len(allx)}")
