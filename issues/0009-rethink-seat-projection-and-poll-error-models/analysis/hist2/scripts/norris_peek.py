import sys, xlrd
wb = xlrd.open_workbook(sys.argv[1])
for sh in wb.sheets():
    print("sheet", repr(sh.name), sh.nrows, sh.ncols)
    hdr = sh.row_values(0)
    print(len(hdr), hdr)
    for i in range(1, 4):
        print(sh.row_values(i)[:60])
