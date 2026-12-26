"""Compare the 1983, 1987 and 1992 seat results in pairs.json with Wikipedia election boxes.

Usage: python -I wiki_compare.py <pairs.json> <wiki cache dir> [min diff to list]
"""

import glob
import json
import re
import sys

KEYS = ["con", "lab", "ld", "snp", "plaid", "other"]


def classify(party, year):
    p = party.lower().strip()
    p = re.sub(r"[\[\]{}]", "", p)
    if p.startswith("conservative") or p.startswith("scottish conservative") or p.startswith("welsh conservative"):
        return "con"
    if p.startswith("labour") or p.startswith("scottish labour") or p.startswith("welsh labour"):
        return "lab"
    if "scottish national" in p or p == "snp":
        return "snp"
    if "plaid" in p:
        return "plaid"
    if year in (1983, 1987):
        if p.startswith(("liberal party", "social democratic party", "sdp", "liberal/sdp", "alliance")) or p == "liberal":
            return "ld"
    else:
        if p.startswith(("liberal democrat", "scottish liberal democrat", "welsh liberal democrat")):
            return "ld"
    return "other"


def boxes(text):
    """Yield (year, {key: votes}, [(party, votes)]) for each general election box."""
    for m in re.finditer(r"\{\{\s*[Ee]lection box begin(.*?)\{\{\s*[Ee]lection box end", text, flags=re.S):
        block = m.group(1)
        parts = re.split(r"\{\{\s*[Ee]lection box ", block)
        head = parts[0]
        ym = re.search(r"[Gg]eneral election[^:\n]{0,40}?\b(19[89][0-9])\b|\b(19[89][0-9]) United Kingdom general election", head)
        if not ym or "by-election" in head.lower():
            continue
        year = int(ym.group(1) or ym.group(2))
        cands = []
        for part in parts[1:]:
            if not re.match(r"(winning )?candidate", part):
                continue
            pm = re.search(r"\|\s*party\s*=\s*([^\n|}]+)", part)
            vm = re.search(r"\|\s*votes\s*=\s*([0-9][0-9,]*)", part)
            if pm and vm:
                cands.append((pm.group(1).strip(), int(vm.group(1).replace(",", ""))))
        if cands:
            votes = dict.fromkeys(KEYS, 0)
            for party, v in cands:
                votes[classify(party, year)] += v
            yield year, votes, cands


def main():
    doc = json.load(open(sys.argv[1], encoding="utf-8"))
    cache = sys.argv[2]
    lim = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    titles = json.load(open(f"{cache}/titles.json", encoding="utf-8"))
    pages = {}
    for f in glob.glob(f"{cache}/pages/*.json"):
        d = json.load(open(f, encoding="utf-8"))
        pages[d["title"]] = d["text"]
    parsed = {t: list(boxes(x)) for t, x in pages.items()}
    for ekey, year in (("1983", 1983), ("1987", 1987), ("1992", 1992)):
        seats = {**doc["elections"][ekey]["seats"], **doc.get("dropped", {}).get(ekey, {})}
        same = 0
        nobox = []
        diffs = []
        for sid, s in seats.items():
            found = None
            for t in titles.get(sid, []):
                for y, votes, cands in parsed.get(t, []):
                    if y == year:
                        # several boxes for one year can share a page; prefer an exact match
                        if found is None or votes == s["votes"]:
                            found = (t, votes, cands)
            if found is None:
                nobox.append(s["name"])
                continue
            t, votes, cands = found
            d = {k: s["votes"][k] - votes[k] for k in KEYS if s["votes"][k] != votes[k]}
            main_d = {k: v for k, v in d.items() if k != "other"}
            if not d:
                same += 1
            else:
                diffs.append((max(abs(v) for v in d.values()), s["name"], d, [s["votes"][k] for k in KEYS], [votes[k] for k in KEYS], cands if main_d else None))
        diffs.sort(key=lambda x: -x[0])
        print(f"=== {ekey}: {len(seats)} seats; identical {same}; differ {len(diffs)}; no Wikipedia box {len(nobox)}")
        print("   no box:", nobox)
        for d in diffs:
            if d[0] >= lim:
                print(f"   {d[1]}: file-wiki {d[2]}\n       file {d[3]}\n       wiki {d[4]}  {d[5] if d[5] else ''}")
        small = [d for d in diffs if d[0] < lim]
        print(f"   ({len(small)} smaller differences not listed)")


if __name__ == "__main__":
    main()
