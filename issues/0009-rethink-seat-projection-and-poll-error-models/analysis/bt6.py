"""Older election pairs (scratch fixture hist2/pairs.json): GB/nation/region grouping and
within-region rules, given the actual votes. Scratch only."""
import json, io, contextlib, sys, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
    from bt2 import proj_plt
from bt1 import build, proj
from ukdata import Election, NAMES, area_shares
FX = json.load(open("hist2/pairs.json"))
KEY = {"lab": 1, "con": 4, "ld": 5, "snp": 8, "plaid": 3, "other": 15}
PARTIES = [1, 3, 4, 5, 8, 15]
def election(key, codes):
    seats = FX["elections"][key]["seats"]; regs = sorted({seats[c]["region"] for c in codes} | {"Northern Ireland"})
    votes = np.zeros((len(codes), len(PARTIES))); win = np.zeros(len(codes), dtype=int)
    for i, c in enumerate(codes):
        for k, v in seats[c]["votes"].items(): votes[i, PARTIES.index(KEY[k])] += v or 0
        win[i] = PARTIES.index(KEY.get(seats[c]["winner"], 15))
    return Election(codes, [seats[c]["name"] for c in codes], np.array([regs.index(seats[c]["region"]) for c in codes]), regs, PARTIES, votes, win)
old_pairs = []
for p in FX["pairs"]:
    b, t = FX["elections"][p["base"]]["seats"], FX["elections"][p["target"]]["seats"]
    codes = sorted(set(b) & set(t))
    old_pairs.append((p["label"], election(p["base"], codes), election(p["target"], codes)))
if __name__ == "__main__":
    RULES = {"GB swing, flat": ("GB", 0.0), "nations, flat": ("Nations3", 0.0), "regions, flat (today)": ("Regions11", 0.0),
             "regions, fallers 0.5": ("Regions11", 0.5), "regions, fallers 1.0": ("Regions11", 1.0), "regions, transfer": ("Regions11", "plt"), "GB, fallers 1.0": ("GB", 1.0)}
    print(f"{'net seats misallocated':<26}" + "".join(f"{l:>12}" for l, _, _ in old_pairs) + "   total")
    for name, (grp, lam) in RULES.items():
        nets = []
        for label, base, target in old_pairs:
            d, p0a = build(base, target, grp); m = base.gb_mask()
            x = proj_plt(base, d, p0a, 0.0) if lam == "plt" else proj(base, d, p0a, np.where(d < 0, lam, 0.0))
            actual = np.bincount(target.winner[m], minlength=len(PARTIES)); pred = np.bincount(x.argmax(axis=1)[m], minlength=len(PARTIES))
            nets.append(int(np.abs(pred - actual).sum() // 2))
        print(f"{name:<26}" + "".join(f"{v:>12}" for v in nets) + f"{sum(nets):>8}")
    print("\nSeats under each rule (regions): result / flat / fallers 0.5 / fallers 1.0")
    for label, base, target in old_pairs:
        d, p0a = build(base, target, "Regions11"); m = base.gb_mask()
        actual = np.bincount(target.winner[m], minlength=len(PARTIES)); out = []
        for lam in (0.0, 0.5, 1.0):
            x = proj(base, d, p0a, np.where(d < 0, lam, 0.0)); out.append(np.bincount(x.argmax(axis=1)[m], minlength=len(PARTIES)))
        print(f"  {label:<12} n={m.sum()}  " + "  ".join(f"{NAMES[PARTIES[k]]} {actual[k]}/{out[0][k]}/{out[1][k]}/{out[2][k]}" for k in (2, 0, 3, 4, 1)))
    print("\nSwing type inside regions (0 flat, 1 proportional), parties whose GB share moved 2+ points")
    for label, base, target in old_pairs:
        d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); p0, p1 = base.shares, target.shares
        one = np.where(m, 0, 1); bn, tn = area_shares(base, one, 2)[0], area_shares(target, one, 2)[0]
        for k, pid in enumerate(PARTIES):
            if pid == 15 or bn[k] < 3 or abs(tn[k] - bn[k]) < 2: continue
            sel = m & (p0[:, k] > 0) & (p1[:, k] > 0) & (p0a[:, k] > 1)
            x = (d[:, k] * (p0[:, k] / np.where(p0a[:, k] > 0, p0a[:, k], 1) - 1))[sel]; y = (p1[:, k] - p0[:, k] - d[:, k])[sel]
            print(f"  {label:<12} {NAMES[pid]:<4} {bn[k]:.1f} -> {tn[k]:.1f} ({tn[k] - bn[k]:+.1f})  type {float((x * y).sum() / (x * x).sum()):+.2f}")
