"""Compare the Scottish 2001 notional results in the Electoral Calculus file with the Norris database."""
import csv, re, sys, xlrd
dl = sys.argv[1]
def ec(y):
    rows = list(csv.reader(open(f"{dl}/electdata_{y}.txt", encoding="latin-1"), delimiter=";"))[1:]
    return [r for r in rows if r[2] == "2"]
def norm(name):
    n = name.lower().replace("&", " and ")
    n = re.sub(r"\(.*?\)", " ", n)
    n = re.sub(r"[^a-z0-9 ]+", " ", n)
    return " ".join(sorted(t for t in n.split() if t not in ("the",)))
ob, nb = ec("2001ob"), ec("2001nb")
def tots(rows):
    t = [sum(int(r[i]) for r in rows) for i in range(5, 11)]
    return dict(zip(["con", "lab", "ld", "snp", "min", "oth"], t)), sum(t)
print("EC 2001 actual Scotland (72):", tots(ob))
print("EC 2001 notional Scotland (59):", tots(nb))
sh = xlrd.open_workbook(f"{dl}/norris_bpc_1992_2005.xls").sheet_by_index(0)
hdr = [str(h) for h in sh.row_values(0)]; ix = {h: i for i, h in enumerate(hdr)}
nor = {}
for r in range(1, sh.nrows):
    row = sh.row_values(r)
    if row[ix["region"]] == 11.0:
        nor[norm(str(row[ix["seat"]]))] = row
print("Norris Scottish rows:", len(nor))
ALIAS = {
    "Cumbernauld, Kilsyth and Kirkintilloch East": "Cumbernauld, Kilsyth and Kirkintilloch",
    "East Kilbride, Strathaven and Lesmahagow": "East Kilbride, Strathaven and Lesmahago",
    "Kirkcaldy and Cowdenbeath": "Kirkaldy and Cowdenbeath",
    "Livingston": "Livingstone",
    "Na h-Eileanan An Iar (Western Isles)": "Na h-Eileanan an lar",
}
tn = dict(con=0, lab=0, ld=0, snp=0, oth=0); big = []; un = []
used = set()
for r in nb:
    k = norm(ALIAS.get(r[0], r[0]))
    row = nor.get(k)
    if row is None:
        un.append(r[0]); continue
    used.add(k)
    mine = dict(con=int(r[5]), lab=int(r[6]), ld=int(r[7]), snp=int(r[8]), oth=int(r[9]) + int(r[10]))
    th = dict(con=row[ix["convt01"]], lab=row[ix["labvt01"]], ld=row[ix["ldvt01"]], snp=row[ix["snpvt01"]],
              oth=sum(float(row[ix[c]] or 0) for c in ["othvt01", "ukipvt01", "grnvt01", "bnpvt01"]))
    for p in tn: tn[p] += th[p]
    tm, tt = sum(mine.values()), sum(th.values())
    d = {p: round(100 * (mine[p] / tm - th[p] / tt), 1) for p in mine}
    big.append((max(abs(x) for x in d.values()), r[0], d, tm, round(tt), row[ix["totvt01"]]))
print("unmatched EC names:", un, "; unused Norris:", sorted(set(nor) - used))
print("Norris Scottish notional totals (matched seats):", {k: round(v) for k, v in tn.items()}, round(sum(tn.values())))
big.sort(reverse=True)
print("share-point differences EC minus Norris, largest first:")
for b in big[:25]: print("  ", b)
print("seats with max share diff >2 pts:", sum(1 for b in big if b[0] > 2), "; >1 pt:", sum(1 for b in big if b[0] > 1), "of", len(big))
