"""Look for likely typos in the source files: odd turnout, and a party share that jumps
away from the seat's level in the elections either side (after removing the regional move)."""
import csv, statistics, sys
dl = sys.argv[1]
COLS = ["CON", "LAB", "LIB", "NAT", "MIN", "OTH"]
def load(y):
    out = {}
    for r in list(csv.reader(open(f"{dl}/electdata_{y}.txt", encoding="latin-1"), delimiter=";"))[1:]:
        if r[2] == "1": continue
        v = [int(x) for x in r[5:]]
        if y in ("1983", "1987"): v = [v[0], v[1], v[2] + v[4], v[3], 0, v[5]]
        else: v = [v[0], v[1], v[2], v[3], 0, v[4] + v[5]]
        out[r[0].lower()] = dict(name=r[0], area=r[2], elec=int(r[4]), v=v, tot=sum(v))
    return out
def turnout_flags(y, d, lim=9.0):
    by = {}
    for s in d.values(): by.setdefault(s["area"], []).append(100 * s["tot"] / s["elec"])
    med = {a: statistics.median(x) for a, x in by.items()}
    return {k: 100 * s["tot"] / s["elec"] - med[s["area"]] for k, s in d.items()}
def rel(d):
    # share minus regional median share, per party
    sh = {k: [100 * x / s["tot"] for x in s["v"]] for k, s in d.items()}
    med = {}
    for a in {s["area"] for s in d.values()}:
        ks = [k for k in d if d[k]["area"] == a]
        med[a] = [statistics.median(sh[k][i] for k in ks) for i in range(6)]
    return {k: [sh[k][i] - med[d[k]["area"]][i] for i in range(6)] for k in d}
for trio in (("1983", "1987", "1992ob"), ("1992nb", "1997", "2001ob")):
    D = [load(y) for y in trio]
    R = [rel(d) for d in D]
    T = [turnout_flags(y, d) for y, d in zip(trio, D)]
    common = set(D[0]) & set(D[1]) & set(D[2])
    print(f"=== {trio}: {len(common)} common seats")
    print("-- middle election share off the mean of its neighbours by >8 pts (or neighbours agree within 6 and the middle is off by >6):")
    rows = []
    for k in common:
        for i in (0, 1, 2):
            a, b, c = R[0][k][i], R[1][k][i], R[2][k][i]
            dev = b - (a + c) / 2
            if abs(dev) > 8 or (abs(a - c) < 6 and abs(dev) > 6):
                rows.append((round(abs(dev), 1), D[1][k]["name"], COLS[i], [D[j][k]["v"][:4] + [D[j][k]["v"][5]] for j in range(3)]))
    for r in sorted(rows, reverse=True): print("  ", r)
    print("-- turnout relative to region: seat-level jump in one election vs the other two (>6 pts):")
    rows = []
    for k in common:
        t = [T[j][k] for j in range(3)]
        for j in range(3):
            others = [t[m] for m in range(3) if m != j]
            dev = t[j] - sum(others) / 2
            if abs(dev) > 6 and abs(others[0] - others[1]) < abs(dev):
                rows.append((round(abs(dev), 1), trio[j], D[j][k]["name"], [round(x, 1) for x in t], [D[m][k]["tot"] for m in range(3)], [D[m][k]["elec"] for m in range(3)]))
    for r in sorted(rows, reverse=True)[:40]: print("  ", r)
