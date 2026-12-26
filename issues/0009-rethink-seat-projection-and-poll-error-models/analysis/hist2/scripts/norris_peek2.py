import sys, xlrd, collections
wb = xlrd.open_workbook(sys.argv[1])
sh = wb.sheet_by_index(0)
hdr = [str(h) for h in sh.row_values(0)]
ix = {h: i for i, h in enumerate(hdr)}
cols = ["seatname05","Win05","convt05","labvt05","ldvt05","snpvt05","pcvt05","othvt05","totvt05","region","county","seat","win01","convt01","labvt01","ldvt01","snpvt01","pcvt01","othvt01","totvt01","win97","convt97","labvt97","ldvt97","snpvt97","pcvt97","refvt97","othvt97","totvt97","win92","convt92","labvt92","ldvt92","othvt92","natvt92","totvt92"]
for r in [1, 2, 50, 300, 627, 628]:
    row = sh.row_values(r)
    print({c: row[ix[c]] for c in cols})
for c in ["Win05","win01","win97","win92","region"]:
    print(c, collections.Counter(sh.col_values(ix[c])[1:]).most_common(20))
for c in ["convt05","convt01","convt97","convt92","labvt92","ldvt92","natvt92","othvt92","totvt92","totvt97","totvt01"]:
    v = sh.col_values(ix[c])[1:]
    nums = [x for x in v if isinstance(x, (int, float))]
    print(c, "numeric", len(nums), "nonzero", sum(1 for x in nums if x), "sum", sum(nums), "non-numeric sample", [x for x in v if not isinstance(x, (int, float))][:3])
