"""2024 only: do published MRP seat tables carry a seat pattern that beats the swing rule
once the vote LEVEL is fixed? Data: the Apogee project's processed tables (2019 notional, 2024
result, each forecaster's final seat shares), read with python -I from dl_apogee/.
'shape at true votes' = the forecaster's seat shares, shifted flat inside each region so the
region's vote shares equal the result. That removes its polling-level error and leaves its seat pattern."""
import csv, json, sys
import numpy as np
D = "/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/research/augment/dl_apogee/"
COLS = ["con", "grn", "lab", "lib", "oth", "pc", "ref", "snp"]
def read(n):
    rows = {r["code"]: r for r in csv.DictReader(open(D + n + ".csv"))}
    return rows
codes = sorted(read("2024"))
def arr(n):
    rows = read(n); a = np.array([[float(rows[c].get(k) or 0) for k in COLS] for c in codes])
    t = a.sum(1, keepdims=True)
    if (t <= 0).any(): print("   ", n, "has", int((t <= 0).sum()), "seats with no figures; filled from the 2024-rule projection later")
    with np.errstate(invalid="ignore", divide="ignore"): return 100 * a / t
p0, p1 = arr("2019"), arr("2024")
names = {c: r["name"] for c, r in read("2024").items()}
# regions from the repo fixture by seat name
fx = json.load(open("/home/philiph/workspace/principalfish.github.io/.claude/worktrees/hopeful-hofstadter-a3a35d/data/tests/fixtures/westminster_backtest/pairs.json"))["elections"]["2024"]["seats"]
import re, unicodedata
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z]", "", s)
fxn = {norm(k): v["region"] for k, v in fx.items()}
reg = []; miss = []
for c in codes:
    r = fxn.get(norm(names[c]))
    if r is None:
        miss.append(names[c]); r = "Scotland" if c[0] == "S" else "Wales" if c[0] == "W" else "?"
    reg.append(r)
print("unmatched names:", miss)
regs = sorted(set(reg)); region = np.array([regs.index(r) for r in reg]); R = len(regs)
# equal-weight seats (no turnout in these tables): region share = mean of seat shares
def rshare(x): return np.array([x[region == r].mean(0) for r in range(R)])
win = p1.argmax(1); actual = np.bincount(win, minlength=8)
def mis(x): return int(np.abs(np.bincount(x.argmax(1), minlength=8) - actual).sum() // 2)
def wrong(x): return int((x.argmax(1) != win).sum())
def rmse(x): return float(np.sqrt(((x - p1) ** 2).mean()))
def shift(x, target_r):
    y = x + (target_r - rshare(x))[region]
    for _ in range(3):
        y = np.maximum(y, 0); y = 100 * y / y.sum(1, keepdims=True); y = y + (target_r - rshare(y))[region]
    y = np.maximum(y, 0); return 100 * y / y.sum(1, keepdims=True)
def rule(target_r, start=0.1, full=0.4):
    rb = rshare(p0); d = target_r - rb; x = np.empty_like(p0)
    for r in range(R):
        m = region == r; falls = (rb[r] > 0) & (d[r] < 0); falls[COLS.index("oth")] = False
        fall = np.where(falls, np.minimum(-d[r] / np.where(falls, rb[r], 1), 1), 0)
        f = np.clip((fall - start) / (full - start), 0, 1)
        prop = np.where(rb[r] > 0, d[r] * p0[m] / np.where(rb[r] > 0, rb[r], 1), d[r])
        x[m] = p0[m] + d[r] + f * (prop - d[r])
    x = np.maximum(x, 0); return 100 * x / x.sum(1, keepdims=True)
true_r = rshare(p1)
base = rule(true_r)
print(f"\nseat rule at true regional votes (equal-weight seats): misallocated {mis(base)}, wrong seats {wrong(base)}, share RMSE {rmse(base):.2f}  seats {dict(zip(COLS, np.bincount(base.argmax(1), minlength=8)))}")
print("actual", dict(zip(COLS, actual)))
MRPS = ["yougov", "moreincommon", "focaldata", "jlp", "survation", "ipsos", "savanta", "electoralcalculusmrp", "wethink"]
OTHERS = ["britainpredicts", "economist", "electoralcalculus", "ft", "electionmaps"]
print("\nforecaster: as published (mis/wrong/rmse) | shape at true votes (mis/wrong/rmse) | 50:50 blend of shape with rule (mis/wrong)")
shapes = {}
for n in MRPS + OTHERS:
    x = arr(n); bad = np.isnan(x).any(1); x[bad] = base[bad]; s = shift(x, true_r); shapes[n] = s; b = (s + base) / 2
    print(f"  {n:22s} {mis(x):3d} {wrong(x):3d} {rmse(x):5.2f} | {mis(s):3d} {wrong(s):3d} {rmse(s):5.2f} | {mis(b):3d} {wrong(b):3d}")
avg = np.nanmean([arr(n) for n in MRPS], 0); s = shift(avg, true_r)
print(f"\nmean of 9 MRPs: as published {mis(avg)} {wrong(avg)} {rmse(avg):.2f} | shape at true votes {mis(s)} {wrong(s)} {rmse(s):.2f}  seats {dict(zip(COLS, np.bincount(s.argmax(1), minlength=8)))}")
for w in (0.25, 0.5, 0.75):
    b = w * s + (1 - w) * base; print(f"   blend weight {w} on MRP shape: misallocated {mis(b)}, wrong {wrong(b)}, rmse {rmse(b):.2f}")
# leave-one-forecaster robustness and earliest-MRP (stale pattern) check
for stale in ("yougov_0603", "moreincommon_0603"):
    pass
# under the actual 2024 final-poll error (Con -3.1, Lab +4.1, LD -1.3, Grn -0.2, Ref +1.5), applied flat in every region
err = np.zeros(8); err[COLS.index("con")] = -3.1; err[COLS.index("lab")] = 4.1; err[COLS.index("lib")] = -1.3; err[COLS.index("grn")] = -0.2; err[COLS.index("ref")] = 1.5
polled_r = np.maximum(true_r + err, 0)
polled_r[:, COLS.index("oth")] = np.maximum(polled_r[:, COLS.index("oth")] - err.sum(), 0)
b0 = rule(polled_r); s1 = shift(avg, polled_r)
print(f"\nwith 2024's final-poll error added to every region: rule {mis(b0)} (wrong {wrong(b0)}) | MRP-mean shape {mis(s1)} (wrong {wrong(s1)}) | 50:50 {mis((b0+s1)/2)} (wrong {wrong((b0+s1)/2)})")
print("  rule seats", dict(zip(COLS, np.bincount(b0.argmax(1), minlength=8)))); print("  shape seats", dict(zip(COLS, np.bincount(s1.argmax(1), minlength=8))))
np.save(D + "../mrp_shape_resid.npy", s - base)
# what is in the pattern? residual of MRP shape vs rule, by 2019 winner and runner-up
o = np.argsort(-p0, 1); a, b2 = o[:, 0], o[:, 1]
print("\nmean (MRP-mean shape minus rule) and (actual minus rule), points, by 2019 first/second:")
for fa in ("con",):
    for fb in ("lab", "lib"):
        m = (a == COLS.index(fa)) & (b2 == COLS.index(fb))
        print(f"  {fa}/{fb} n={m.sum()}: MRP-rule " + " ".join(f"{k} {v:+.1f}" for k, v in zip(COLS, (s - base)[m].mean(0)) if abs(v) > .3) + "  || actual-rule " + " ".join(f"{k} {v:+.1f}" for k, v in zip(COLS, (p1 - base)[m].mean(0)) if abs(v) > .3))
m = a == COLS.index("lab"); print(f"  lab-held n={m.sum()}: MRP-rule " + " ".join(f"{k} {v:+.1f}" for k, v in zip(COLS, (s - base)[m].mean(0)) if abs(v) > .3) + "  || actual-rule " + " ".join(f"{k} {v:+.1f}" for k, v in zip(COLS, (p1 - base)[m].mean(0)) if abs(v) > .3))
print("correlation of (MRP shape - rule) with (actual - rule), by party:", {k: round(float(np.corrcoef((s - base)[:, i], (p1 - base)[:, i])[0, 1]), 2) for i, k in enumerate(COLS) if k not in ("pc", "snp")})
