import sys, csv, collections
dl = sys.argv[1]
files = ["1979","1983","1987","1992ob","1992nb","1997","2001ob","2001nb","2005ob"]
for y in files:
    rows = list(csv.reader(open(f"{dl}/electdata_{y}.txt", encoding="latin-1"), delimiter=";"))
    hdr, rows = rows[0], rows[1:]
    bad = [r for r in rows if len(r) != len(hdr)]
    areas = collections.Counter(r[2] for r in rows)
    print(f"== {y}: n={len(rows)} badlen={len(bad)} hdr={hdr}")
    print("   areas:", sorted(areas.items(), key=lambda kv: int(kv[0])))
    gb = [r for r in rows if r[2] != "1"]
    tot = [sum(int(r[i]) for r in gb) for i in range(5, 11)]
    T = sum(tot)
    print("   GB totals:", dict(zip(hdr[5:], tot)), "sum", T)
    print("   GB shares:", {h: round(100*t/T, 2) for h, t in zip(hdr[5:], tot)})
    win = collections.Counter(hdr[5 + max(range(6), key=lambda i: int(r[5+i]))] for r in gb)
    print("   GB winners by column:", dict(win))
    natnon = [(r[0], r[2], r[8]) for r in gb if int(r[8]) > 0 and r[2] not in ("2", "6")]
    print("   NAT>0 outside Scot/Wales:", natnon[:10], len(natnon))
    both = [r for r in gb if int(r[7]) > 0 and int(r[9]) > 0]
    print("   LIB>0 and MIN>0:", len(both), [(r[0], r[7], r[9]) for r in both[:12]])
    minw = [(r[0], r[1], r[5:]) for r in gb if max(range(6), key=lambda i: int(r[5+i])) in (4, 5)]
    print("   MIN/OTH winners:", minw)
    mins = [(r[0], r[9]) for r in gb if int(r[9]) > 0]
    print("   MIN>0 count:", len(mins), mins[:15] if len(mins) < 60 else "")
