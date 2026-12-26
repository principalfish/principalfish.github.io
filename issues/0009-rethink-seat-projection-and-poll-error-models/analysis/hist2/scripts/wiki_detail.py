"""Print file and Wikipedia detail for named seats and years, to adjudicate differences."""
import csv, glob, json, re, sys
dl, cache = sys.argv[1], sys.argv[2]
wanted = [w.split(":") for w in sys.argv[3].split("|")]
FILES = {"1983": "electdata_1983.txt", "1987": "electdata_1987.txt", "1992": "electdata_1992ob.txt"}
rows = {y: {r[0]: r for r in csv.reader(open(f"{dl}/{f}", encoding="latin-1"), delimiter=";")} for y, f in FILES.items()}
doc_titles = json.load(open(f"{cache}/titles.json", encoding="utf-8"))
pages = {}
for f in glob.glob(f"{cache}/pages/*.json"):
    d = json.load(open(f, encoding="utf-8")); pages[d["title"]] = d["text"]
def slug(name): return "b83-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
for name, year in wanted:
    print(f"== {name} {year}")
    for y in ("1983", "1987", "1992"):
        r = rows[y].get(name)
        if r:
            tot = sum(int(x) for x in r[5:])
            print(f"   file {y}: elec {r[4]} C/L/Lib/Nat/Min/Oth {r[5:]} total {tot} turnout {100 * tot / int(r[4]):.1f}%")
    for t in doc_titles.get(slug(name), []):
        for m in re.finditer(r"\{\{\s*[Ee]lection box begin(.*?)\{\{\s*[Ee]lection box end", pages[t], flags=re.S):
            block = m.group(1)
            head = re.split(r"\{\{\s*[Ee]lection box ", block)[0]
            if not re.search(rf"[Gg]eneral election[^:\n]{{0,40}}?\b{year}\b|\b{year} United Kingdom general election", head): continue
            out = []
            for part in re.split(r"\{\{\s*[Ee]lection box ", block)[1:]:
                kind = re.match(r"[a-z ]+", part).group(0).strip()
                pm = re.search(r"\|\s*party\s*=\s*([^\n|}]+)", part)
                vm = re.search(r"\|\s*votes\s*=\s*([0-9][0-9,]*)", part)
                pc = re.search(r"\|\s*percentage\s*=\s*([0-9.]+)", part)
                if vm: out.append(f"{kind[:9]}:{(pm.group(1).strip()[:28] if pm else '')}={vm.group(1)}({pc.group(1) if pc else ''})")
            refs = re.findall(r"https?://[^\s|}\]<]+", head)
            print("   wiki:", "; ".join(out), "| refs:", [r[:60] for r in refs][:2])
