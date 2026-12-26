import sys, csv, collections
dl = sys.argv[1]
def load(y):
    rows = list(csv.reader(open(f"{dl}/electdata_{y}.txt", encoding="latin-1"), delimiter=";"))
    return [r for r in rows[1:] if r[2] != "1"]
D = {y: load(y) for y in ["1983","1987","1992ob","1992nb","1997","2001ob","2001nb","2005ob"]}
for a, b in [("1983","1987"),("1987","1992ob"),("1992nb","1997"),("1997","2001ob"),("2001nb","2005ob")]:
    A = {r[0]: r for r in D[a]}; B = {r[0]: r for r in D[b]}
    print(f"== {a} vs {b}: {len(D[a])} / {len(D[b])}; unique names {len(A)} / {len(B)}")
    print("   only in", a, sorted(set(A) - set(B)))
    print("   only in", b, sorted(set(B) - set(A)))
    diff = [(n, A[n][2], A[n][3], B[n][2], B[n][3]) for n in A if n in B and (A[n][2], A[n][3]) != (B[n][2], B[n][3])]
    print("   area/county differs:", diff)
    # electorate change outliers
    big = []
    for n in A:
        if n in B:
            ea, eb = int(A[n][4]), int(B[n][4])
            if ea and abs(eb/ea - 1) > 0.12: big.append((n, ea, eb, round(eb/ea, 3)))
    print("   electorate change >12%:", big)
# county -> area consistency
for y, rows in D.items():
    m = collections.defaultdict(set)
    for r in rows: m[r[3]].add(r[2])
    bad = {k: v for k, v in m.items() if len(v) > 1}
    print(y, "counties:", len(m), "multi-area counties:", bad)
allc = collections.defaultdict(set)
for y, rows in D.items():
    for r in rows: allc[r[2]].add(r[3])
for a in sorted(allc, key=int): print(a, sorted(allc[a]))
for y in ["1987","1992ob"]:
    for r in D[y]:
        if "Milton Keynes" in r[0] or r[0].startswith("Buckingham"): print(y, r)
