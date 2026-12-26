import sys, xlrd
sh = xlrd.open_workbook(sys.argv[1]).sheet_by_index(0)
hdr = [str(h) for h in sh.row_values(0)]; ix = {h: i for i, h in enumerate(hdr)}
want = sys.argv[2].split("|")
for r in range(1, sh.nrows):
    row = sh.row_values(r)
    if any(w.lower() in str(row[ix["seat"]]).lower() for w in want):
        print(row[ix["seat"]], "| 92:", [row[ix[c]] for c in ["win92","convt92","labvt92","ldvt92","natvt92","othvt92","totvt92","con92","lab92","ld92"]], "| 97:", [row[ix[c]] for c in ["convt97","labvt97","ldvt97"]], "| 01:", [row[ix[c]] for c in ["win01","convt01","labvt01","ldvt01","snpvt01","pcvt01","othvt01","totvt01"]])
