"""Cross-check of the 2024 end-to-end run using campaign polls collected independently from
pollster tables (polls2024/polls2024.json) instead of the site's old poll file. Scratch only."""
import io, contextlib, json, datetime as dt, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import e2e
from bt1 import proj
from ukdata import load_pair, area_shares, NAMES, NI
PID = dict(con=4, lab=1, ld=5, snp=8, pc=3, green=6, reform=2, other=15)
polls = [p for p in json.load(open("polls2024/polls2024.json")) if p.get("regions")]
base, target = load_pair(2522, 1, {14: 2}); m = base.gb_mask(); day = dt.date(2024, 7, 4)
names = base.region_names; ng = len(names); K = len(base.parties); g = base.region
votes_r = np.zeros((ng, K)); np.add.at(votes_r, g, base.votes); ba = area_shares(base, g, ng); ta = area_shares(target, g, ng)
def vec(sh):
    v = np.zeros(K)
    for k, pct in sh.items():
        if PID[k] in base.parties: v[base.parties.index(PID[k])] += pct or 0
    return 100 * v / v.sum() if v.sum() > 0 else v
def swings(half, window):
    num = np.zeros((ng, K)); den = np.zeros(ng); used = 0
    for p in polls:
        age = (day - dt.date.fromisoformat(p["fieldwork_end"])).days
        if age < 0 or age > window: continue
        w = 0.5 ** (age / half); used += 1
        macro = set(p.get("macro_split") or []); raw = p.get("macro_regions_raw") or {}
        groups = {}
        for r, sh in p["regions"].items():
            if r not in names: continue
            if r in macro:
                key = next((mn for mn, mv in raw.items() if mv == sh), None)
                groups.setdefault(key or r, []).append(r)
            else: groups[r] = [r]
        for key, regs in groups.items():
            idx = [names.index(r) for r in regs]; tot = votes_r[idx].sum(axis=0)
            sw = vec(p["regions"][regs[0]]) - 100 * tot / tot.sum()
            for i in idx: num[i] += w * sw; den[i] += w
    return np.divide(num, den[:, None], out=np.zeros_like(num), where=den[:, None] > 0), used
actual = np.bincount(target.winner[m], minlength=K)
wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m]); wt /= wt.sum()
one = np.where(m, 0, 1); bn, tn = area_shares(base, one, 2)[0], area_shares(target, one, 2)[0]
top = [base.parties.index(p) for p in (1, 4, 5, 8, 2, 6)]
print("RESULT".ljust(58) + "".join(f"{NAMES[base.parties[k]]:>5}" for k in top) + "   net\n" + " " * 58 + "".join(f"{actual[k]:>5}" for k in top))
for half, window in ((15, 60), (4, 21)):
    sw, used = swings(half, window)
    for pid in (8, 3):
        k = base.parties.index(pid); sw[:, k] = np.where(ba[:, k] > 0, sw[:, k], 0)
    lvl = (wt[:, None] * sw).sum(axis=0) - (tn - bn)
    print(f"{used} polls, half-life {half}d, window {window}d: GB level error " + ", ".join(f"{NAMES[base.parties[k]]} {lvl[k]:+.1f}" for k in top[:3] + top[4:5]))
    eng = [i for i, n in enumerate(names) if n not in ("Scotland", "Wales", NI)]
    nat = sw.copy(); nat[eng] = (wt[eng, None] * sw[eng]).sum(axis=0) / wt[eng].sum()
    for an, s in (("eleven regions", sw), ("England pooled", nat)):
        for rn, lam in (("flat", 0.0), ("falling parties 0.6", 0.6)):
            d = s[g]; x = proj(base, d, ba[g], np.where(d < 0, lam, 0.0)); pred = np.bincount(x.argmax(axis=1)[m], minlength=K)
            print(f"   {an + ', ' + rn:<55}" + "".join(f"{pred[k]:>5}" for k in top) + f"{int(np.abs(pred - actual).sum() // 2):>6}")
    eng_x = []; eng_y = []
    for pid in (4, 1, 5):
        k = base.parties.index(pid); ew = wt[eng] / wt[eng].sum(); poll = ba + sw
        x = ta[eng, k] - (ew * ta[eng, k]).sum(); y = poll[eng, k] - (ew * poll[eng, k]).sum()
        eng_x.append(f"{NAMES[pid]} {float((x * y).sum() / (x * x).sum()):.2f}")
    print("   spread of English regions in the polls relative to the result: " + ", ".join(eng_x))
