"""Cross-check pairs.json against the Norris constituency database (1992 notional, 1997, 2001)."""
import collections, json, re, sys, xlrd

doc = json.load(open(sys.argv[1], encoding="utf-8"))
sh = xlrd.open_workbook(sys.argv[2]).sheet_by_index(0)
hdr = [str(h) for h in sh.row_values(0)]
ix = {h: i for i, h in enumerate(hdr)}

def norm(name):
    n = name.lower().replace("&", " and ").replace("st.", "st ")
    n = re.sub(r"[^a-z0-9 ]+", " ", n)
    return " ".join(sorted(t for t in n.split() if t not in ("the",)))

rows = [sh.row_values(r) for r in range(1, sh.nrows)]
norris = {}
for row in rows:
    k = norm(str(row[ix["seat"]]))
    assert k not in norris, k
    norris[k] = row

WIN = {1.0: "con", 2.0: "lab", 3.0: "ld"}
def compare(ekey, cols, wincol, natcol=None):
    seats = doc["elections"][ekey]["seats"]
    by = {norm(s["name"]): (sid, s) for sid, s in seats.items()}
    matched = unmatched = exact = 0
    diffs = []
    windiff = []
    tot_n = collections.Counter(); tot_e = collections.Counter()
    for k, (sid, s) in by.items():
        row = norris.get(k)
        if row is None or not row[ix[wincol]]:
            unmatched += 1
            continue
        matched += 1
        v = s["votes"]
        mine = {"con": v["con"], "lab": v["lab"], "ld": v["ld"], "nat": v["snp"] + v["plaid"], "other": v["other"]}
        theirs = {p: sum(float(row[ix[c]] or 0) for c in cs) for p, cs in cols.items()}
        for p in mine:
            tot_n[p] += theirs[p]; tot_e[p] += mine[p]
        d = {p: round(mine[p] - theirs[p]) for p in mine if abs(mine[p] - theirs[p]) > 0.6}
        if not d:
            exact += 1
        else:
            diffs.append((max(abs(x) for x in d.values()), s["name"], d))
        w = WIN.get(row[ix[wincol]], "nat/other")
        mw = s["winner"] if s["winner"] in ("con", "lab", "ld") else "nat/other"
        if w != mw:
            windiff.append((s["name"], s["winner"], row[ix[wincol]]))
    diffs.sort(reverse=True)
    print(f"== {ekey}: matched {matched}, not in Norris {unmatched}, all five columns identical in {exact}")
    print("   totals mine  :", dict(tot_e))
    print("   totals Norris:", {k: round(v) for k, v in tot_n.items()})
    print("   seats with a difference:", len(diffs), "; >100 votes:", sum(1 for d in diffs if d[0] > 100), "; >1000:", sum(1 for d in diffs if d[0] > 1000))
    for d in diffs[:12]:
        print("    ", d)
    print("   winner differs:", windiff)
    missing = [s["name"] for k, (sid, s) in by.items() if k not in norris]
    print("   names unmatched:", missing[:30], len(missing))

compare("1992n", {"con": ["convt92"], "lab": ["labvt92"], "ld": ["ldvt92"], "nat": ["natvt92"], "other": ["othvt92"]}, "win92")
compare("1997", {"con": ["convt97"], "lab": ["labvt97"], "ld": ["ldvt97"], "nat": ["snpvt97", "pcvt97"], "other": ["refvt97", "othvt97"]}, "win97")
compare("2001n", {"con": ["convt01"], "lab": ["labvt01"], "ld": ["ldvt01"], "nat": ["snpvt01", "pcvt01"], "other": ["othvt01", "ukipvt01", "grnvt01", "bnpvt01"]}, "win01")
