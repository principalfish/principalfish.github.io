"""2019: YouGov's final MRP (10 Dec 2019) seat shares, shifted flat inside each region to the
true regional votes, against the seat rule at the true regional votes. Pair 2017→2019 from the repo fixture."""
import sys, re, unicodedata
sys.path.insert(0, "/tmp/claude-1000/-home-philiph-workspace-principalfish-github-io/5e142196-7307-4262-92bd-ba3a5715bc0f/scratchpad/research/augment")
import openpyxl
from lib import *
pair = [p for p in load() if p.label == "2017→2019"][0]
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z]", "", s)
ws = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True).worksheets[0]
rows = list(ws.iter_rows(values_only=True)); hdr = rows[0]
col = {"Con": "con", "Lab": "lab", "LD": "ld", "Brexit": sys.argv[2], "Green": "green", "SNP": "snp", "PC": "plaid", "Other": "other"}
yg = {norm(r[1]): r for r in rows[1:] if r[1]}
M = np.zeros_like(pair.p0); miss = []
for i, n in enumerate(pair.names):
    r = yg.get(norm(n))
    if r is None: miss.append(n); continue
    for j, h in enumerate(hdr):
        if h in col: M[i, PI[col[h]]] += float(r[j] or 0)
print("unmatched", miss)
ok = M.sum(1) > 0
base = project(pair)
M[~ok] = base[~ok]; M = 100 * M / M.sum(1, keepdims=True)
w = pair.tv.sum(1)
def rshare(x): return np.array([(x[pair.region == r] * w[pair.region == r, None]).sum(0) / w[pair.region == r].sum() for r in range(len(pair.regions))])
def shift(x, tr):
    y = x.copy()
    for _ in range(4):
        y = y + (tr - rshare(y))[pair.region]; y = np.maximum(y, 0); y = 100 * y / y.sum(1, keepdims=True)
    return y
tr = rshare(pair.p1)
s = shift(M, tr)
def rep(name, x): print(f"{name:34s} misallocated {misalloc(seats(x), pair.actual):3d}  wrong seats {(x.argmax(1) != pair.winner).sum():3d}  share RMSE {np.sqrt(((x - pair.p1) ** 2).mean()):.2f}  " + " ".join(f"{k} {v}" for k, v in zip(PARTIES, seats(x)) if v))
print("actual", " ".join(f"{k} {v}" for k, v in zip(PARTIES, pair.actual) if v))
print("which party key holds the Brexit Party in the fixture: ukip share 2019 %.2f, reform %.2f, other %.2f" % tuple((pair.tv[:, PI[k]].sum() / pair.tv.sum() * 100) for k in ("ukip", "reform", "other")))
rep("rule at true votes", base); rep("YouGov MRP as published", M); rep("YouGov shape at true votes", s)
for wt in (0.25, 0.5, 0.75): rep(f"blend {wt} MRP shape", wt * s + (1 - wt) * base)
np.save("mrp2019_resid.npy", s - base)
print("correlation of (MRP shape - rule) with (actual - rule):", {k: round(float(np.corrcoef((s - base)[:, PI[k]], (pair.p1 - base)[:, PI[k]])[0, 1]), 2) for k in ("con", "lab", "ld", "green")})
