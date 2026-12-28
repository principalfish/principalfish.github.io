"""Today: do two current MRPs (YouGov Sept 2026, More in Common July 2026) agree on the seat
pattern, once each is compared with the swing rule run at that MRP's own regional shares?
Base: 2024 result from the Apogee tables. Seats equal-weighted. Aggregates only are printed."""
import csv, json, re, sys, unicodedata
import numpy as np, openpyxl
A = "/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/research/augment/"
COLS = ["con", "lab", "lib", "ref", "grn", "snp", "pc", "oth"]
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z]", "", s)
base = {r["code"]: r for r in csv.DictReader(open(A + "dl_apogee/2024.csv"))}
codes = sorted(base); names = [base[c]["name"] for c in codes]
p0 = np.array([[float(base[c][k]) for k in COLS] for c in codes]); p0 = 100 * p0 / p0.sum(1, keepdims=True)
fx = json.load(open("/home/philiph/workspace/principalfish.github.io/.claude/worktrees/hopeful-hofstadter-a3a35d/data/tests/fixtures/westminster_backtest/pairs.json"))["elections"]["2024"]["seats"]
fxn = {norm(k): v["region"] for k, v in fx.items()}
reg = [fxn[norm(n)] for n in names]; regs = sorted(set(reg)); region = np.array([regs.index(r) for r in reg]); R = len(regs)
ygr = list(csv.DictReader(open(A + "dl_mrp/yg2609.csv"))); ygn = {norm(r["const_name24"]): r for r in ygr}
yg = {c: ygn[norm(base[c]["name"])] for c in codes if norm(base[c]["name"]) in ygn}; print("YouGov unmatched:", [base[c]["name"] for c in codes if c not in yg])
Y = np.array([[float(yg[c]["ConShare"]), float(yg[c]["LabShare"]), float(yg[c]["LibDemShare"]), float(yg[c]["ReformShare"]), float(yg[c]["GreenShare"]), float(yg[c]["SNPShare"]), float(yg[c]["PlaidShare"]), float(yg[c]["RestoreShare"]) + float(yg[c]["OthersShare"])] for c in codes])
ws = openpyxl.load_workbook(A + "dl_mrp/mic2607.xlsx", read_only=True, data_only=True)["Results"]
rows = list(ws.iter_rows(values_only=True)); mic = {norm(r[0]): r for r in rows[1:] if r[0]}
miss = [n for n in names if norm(n) not in mic]; print("MiC unmatched:", len(miss), miss[:8])
M = np.array([[float(mic[norm(n)][j] or 0) for j in (1, 2, 3, 4, 5, 6, 7, 8)] if norm(n) in mic else [np.nan] * 8 for n in names]) * 100
ok = ~np.isnan(M).any(1)
Y = 100 * Y / Y.sum(1, keepdims=True); M = 100 * M / M.sum(1, keepdims=True)
def rshare(x): return np.array([np.nanmean(x[region == r], 0) for r in range(R)])
def rule(tr, start=0.1, full=0.4):
    rb = rshare(p0); d = tr - rb; x = np.empty_like(p0)
    for r in range(R):
        m = region == r; falls = (rb[r] > 0) & (d[r] < 0); falls[COLS.index("oth")] = False
        fall = np.where(falls, np.minimum(-d[r] / np.where(falls, rb[r], 1), 1), 0); f = np.clip((fall - start) / (full - start), 0, 1)
        prop = np.where(rb[r] > 0, d[r] * p0[m] / np.where(rb[r] > 0, rb[r], 1), d[r]); x[m] = p0[m] + d[r] + f * (prop - d[r])
    x = np.maximum(x, 0); return 100 * x / x.sum(1, keepdims=True)
def cnt(x, m=None):
    m = np.ones(len(x), bool) if m is None else m; return dict(zip(COLS, np.bincount(x[m].argmax(1), minlength=8)))
out = {}
for nm, X in (("YouGov Sept 2026", Y), ("More in Common July 2026", M)):
    r = rule(rshare(X)); out[nm] = X - r
    print(f"\n{nm}: GB mean seat share", dict(zip(COLS, np.round(np.nanmean(X, 0), 1))))
    print("   MRP's own seat count      ", cnt(X, ok)); print("   swing rule at its regional shares", cnt(r, ok))
    print("   seats where the two name different winners:", int((X[ok].argmax(1) != r[ok].argmax(1)).sum()), "of", int(ok.sum()), "| net seats different:", int(np.abs(np.bincount(X[ok].argmax(1), minlength=8) - np.bincount(r[ok].argmax(1), minlength=8)).sum() // 2))
    print("   SD of (MRP minus rule) across seats, points:", dict(zip(COLS, np.round(np.nanstd(X - r, 0), 1))))
a, b = out["YouGov Sept 2026"], out["More in Common July 2026"]
print("\ncorrelation between the two MRPs' departures from the rule, by party:", {k: round(float(np.corrcoef(a[ok, i], b[ok, i])[0, 1]), 2) for i, k in enumerate(COLS)})
eng = ok & np.array([r not in ("Scotland", "Wales") for r in reg])
print("England only:", {k: round(float(np.corrcoef(a[eng, i], b[eng, i])[0, 1]), 2) for i, k in enumerate(COLS[:5])})
# what is the common pattern? slope of the MRP-minus-rule gap on the party's own 2024 share (negative = MRP more proportional than the rule)
for nm, d in out.items():
    print(nm, "slope of gap on own 2024 share:", {k: round(float(np.polyfit(p0[eng, i], d[eng, i], 1)[0]), 2) for i, k in enumerate(COLS[:5])})
