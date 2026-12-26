"""Peek at a cached workbook: sheet names and column-A cells matching a pattern."""
import re
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetchlib  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

url, pat = sys.argv[1], sys.argv[2]
maxcol = int(sys.argv[3]) if len(sys.argv) > 3 else 1
wb = load_workbook(BytesIO(fetchlib.fetch(url)), data_only=True, read_only=True)
print("sheets:", [(n, wb[n].max_row, wb[n].max_column) for n in wb.sheetnames][:40])
for n in wb.sheetnames:
    ws = wb[n]
    hits = 0
    for i, row in enumerate(ws.iter_rows(min_row=1, max_col=maxcol, values_only=True), 1):
        txt = " | ".join("" if v is None else str(v) for v in row)
        if re.search(pat, txt, re.I):
            print(f"  [{n}] r{i}: {txt[:230]}")
            hits += 1
            if hits >= 25:
                break
