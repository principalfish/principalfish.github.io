import sys, re
d = sys.argv[1]
for y in ["1983","1987","1992","1997","2001","2005"]:
    t = open(f"{d}/ge_{y}.wikitext", encoding="utf-8").read()
    blocks = re.findall(r"\{\{[Ee]lection summary (?:net )?party\s*\|(.*?)\n\}\}", t, flags=re.S)
    print(f"== {y}: {len(blocks)} party blocks")
    tot = 0
    for b in blocks:
        f = dict(re.findall(r"\|\s*([a-z %_]+?)\s*=\s*([^\n|]*)", "|" + b))
        v = re.sub(r"[^0-9]", "", f.get("votes", "") )
        v = int(v) if v else 0
        tot += v
        if v > 20000 or f.get("seats", "0").strip() not in ("0", ""):
            print("  ", f.get("party", "?").strip()[:40].ljust(40), "seats", f.get("seats", "").strip().ljust(5), "votes", v)
    print("   sum of votes in blocks:", tot)
    for m in re.finditer(r"[Ee]lection summary[^\n]*(total|turnout)[^\n]*", t): print("   ", m.group(0)[:200])
