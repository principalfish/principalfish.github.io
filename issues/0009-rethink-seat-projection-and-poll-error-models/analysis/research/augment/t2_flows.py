"""Voter flows: seat share = last time's seat shares pushed through a national flow table
(share of each party's previous voters going to each party now), then a flat shift inside each
region to the true regional votes. Flow tables: YouGov 'How Britain voted' post-election surveys
(2019: n=41,995; 2024: n=42,119), i.e. measured AFTER the election - an upper bound on what
pre-election poll crossbreaks by past vote could give. Non-voters and new voters are ignored."""
from lib import *
P = PARTIES  # lab reform plaid con ld green snp ukip other
def table(cols, rows):
    T = np.zeros((len(P), len(P)))
    for frm, vals in cols.items():
        for to, v in zip(rows, vals): T[PI[frm], PI[to]] += v
    return T
# 2017 vote -> 2019 vote. rows in order: con lab ld snp green brexit(ukip key) plaid other
T19 = table({"con": [85, 4, 7, 0, 1, 2, 0, 1], "lab": [11, 72, 9, 2, 3, 2, 0, 1], "ld": [14, 20, 59, 1, 4, 1, 0, 1],
             "ukip": [67, 5, 3, 0, 1, 19, 0, 4], "green": [10, 34, 15, 6, 30, 1, 1, 3], "snp": [5, 4, 1, 87, 1, 0, 0, 0],
             "plaid": [28, 15, 4, 0, 1, 3, 46, 2], "other": [42, 15, 13, 4, 7, 5, 1, 13]},
            ["con", "lab", "ld", "snp", "green", "ukip", "plaid", "other"])
# 2019 vote -> 2024 vote. rows: con lab ld snp plaid reform green other
R24 = ["con", "lab", "ld", "snp", "plaid", "reform", "green", "other"]
T24 = table({"con": [53, 10, 7, 0, 0, 25, 2, 3], "lab": [2, 71, 8, 1, 1, 3, 10, 4], "ld": [10, 30, 49, 0, 0, 2, 5, 2],
             "snp": [1, 22, 4, 60, 0, 3, 5, 4], "plaid": [7, 20, 7, 0, 52, 6, 3, 4], "green": [7, 28, 14, 2, 1, 7, 36, 6]}, R24)
brx = [9, 8, 4, 0, 1, 69, 3, 6]
pairs = {p.label: p for p in load()}
def run(label, T):
    p = pairs[label]; T = T.copy()
    for k in range(len(P)):  # previous-vote groups with no column: half stay, half go as the country went
        if T[k].sum() == 0:
            nat = p.tv.sum(0) / p.tv.sum() * 100; T[k] = 50 * (np.arange(len(P)) == k) + 0.5 * nat
    T = T / T.sum(1, keepdims=True)
    y = p.p0 @ T
    w = p.tv.sum(1)
    def rs(x): return np.array([(x[p.region == r] * w[p.region == r, None]).sum(0) / w[p.region == r].sum() for r in range(len(p.regions))])
    tr = rs(p.p1)
    def shift(x):
        x = x.copy()
        for _ in range(4):
            x = x + (tr - rs(x))[p.region]; x = np.maximum(x, 0); x = 100 * x / x.sum(1, keepdims=True)
        return x
    f = shift(y); base = project(p)
    def rep(name, x): print(f"  {name:38s} misallocated {misalloc(seats(x), p.actual):3d}  wrong seats {(x.argmax(1) != p.winner).sum():3d}  share RMSE {np.sqrt(((x - p.p1) ** 2).mean()):.2f}  " + " ".join(f"{k} {v}" for k, v in zip(P, seats(x)) if v))
    print(label, "actual", " ".join(f"{k} {v}" for k, v in zip(P, p.actual) if v))
    print("   GB share implied by the flow table before any shift:", {k: round(float((y[:, PI[k]] * w).sum() / w.sum()), 1) for k in ("con", "lab", "ld", "reform", "ukip", "green")}, " actual:", {k: round(float(p.tv[:, PI[k]].sum() / p.tv.sum() * 100), 1) for k in ("con", "lab", "ld", "reform", "ukip", "green")})
    rep("rule at true votes", base); rep("flat swing at true votes", project(p, start=1, full=2)); rep("flows + flat shift to true votes", f)
    rep("50:50 flows and rule", (f + base) / 2)
    return f - base
print("which key holds the 2019 Brexit Party on 2024 boundaries:", {k: round(float(pairs["2019n→2024"].bv[:, PI[k]].sum() / pairs["2019n→2024"].bv.sum() * 100), 2) for k in ("ukip", "reform", "other")})
run("2017→2019", T19)
bk = "reform" if pairs["2019n→2024"].bv[:, PI["reform"]].sum() > pairs["2019n→2024"].bv[:, PI["ukip"]].sum() else "ukip"
T24[PI[bk]] = 0
for to, v in zip(R24, brx): T24[PI[bk], PI[to]] += v
run("2019n→2024", T24)
