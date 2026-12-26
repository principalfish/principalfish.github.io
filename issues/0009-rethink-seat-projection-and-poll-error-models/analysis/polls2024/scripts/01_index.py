"""Parse the 2024 Wikipedia polling table (own parser: rowspans + inline source links).

Writes ../index.json: every GB/UK poll with fieldwork ending 2024-06-01..2024-07-03.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetchlib  # noqa: E402
from bs4 import BeautifulSoup, Tag  # noqa: E402

from importers.polls.westminster.wikipedia_index import normalize_pollster_name  # noqa: E402
from importers.polls.wikipedia_common import clean_text, match_date_range_unchecked  # noqa: E402

WIKI = "https://en.wikipedia.org/wiki/Opinion_polling_for_the_2024_United_Kingdom_general_election"
OUT = fetchlib.ROOT / "index.json"
LO, HI = date(2024, 6, 1), date(2024, 7, 3)
COLS = ["date", "pollster", "client", "area", "sample", "con", "lab", "ld", "snp", "green", "reform", "pc", "other", "lead"]


def expand(table: Tag) -> list[list[Tag | None]]:
    """Expand rowspans/colspans into a rectangular grid of cells."""
    grid: list[list[Tag | None]] = []
    carry: dict[int, tuple[Tag, int]] = {}
    for tr in table.find_all("tr"):
        cells = tr.find_all(["td", "th"], recursive=False)
        row: list[Tag | None] = []
        col = 0
        it = iter(cells)
        while True:
            if col in carry:
                cell, left = carry[col]
                row.append(cell)
                if left > 1:
                    carry[col] = (cell, left - 1)
                else:
                    del carry[col]
                col += 1
                continue
            cell = next(it, None)
            if cell is None:
                if any(c >= col for c in carry):
                    row.append(None)
                    col += 1
                    continue
                break
            rs = int(cell.get("rowspan") or 1)
            cs = int(cell.get("colspan") or 1)
            for _ in range(cs):
                row.append(cell)
                if rs > 1:
                    carry[col] = (cell, rs - 1)
                col += 1
        grid.append(row)
    return grid


def pct(cell: Tag | None) -> float | None:
    if cell is None:
        return None
    t = clean_text(re.sub(r"\[[^\]]+\]", "", cell.get_text()))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*%", t)
    return float(m.group(1)) if m else None


def main() -> None:
    html = fetchlib.fetch(WIKI).decode("utf-8", "replace")
    soup = BeautifulSoup(html, "lxml")
    sec = soup.find(id="2024").find_parent("section")
    table = sec.find("table", class_="wikitable")
    out = []
    skipped = []
    for row in expand(table):
        if len(row) < 14 or row[0] is None or row[0].name == "th":
            continue
        dlabel = clean_text(re.sub(r"\[[^\]]+\]", "", row[0].get_text()))
        dlabel = re.sub(r"\s*([–—-])\s*", r"\1", dlabel)
        rng = match_date_range_unchecked(dlabel if re.search(r"20\d\d", dlabel) else f"{dlabel} 2024")
        if rng is None:
            skipped.append(dlabel)
            continue
        start, end = rng
        if not (LO <= end <= HI):
            continue
        pcell = row[1]
        if pcell is row[0] or pcell is row[2]:
            continue  # full-width event row (leadership change etc.)
        plabel = clean_text(re.sub(r"\[[^\]]+\]", "", pcell.get_text()))
        links = [a.get("href") for a in pcell.select("a.external") if a.get("href")]
        first = pcell.select_one("a.external")
        if first is not None and "Archived" in plabel:
            plabel = clean_text(first.get_text())
        client = clean_text(re.sub(r"\[[^\]]+\]", "", row[2].get_text()))
        area = clean_text(row[3].get_text())
        sample = clean_text(re.sub(r"\[[^\]]+\]", "", row[4].get_text()))
        m = re.search(r"[\d,]+", sample)
        shares = {k: pct(row[i]) for i, k in enumerate(COLS) if 5 <= i <= 12}
        other_text = clean_text(row[12].get_text(" "))
        is_mrp = bool(re.search(r"\bMRP\b|\bSRP\b|multilevel|seat", plabel + " " + client, re.I))
        out.append(
            {
                "pollster": re.sub(r"\s*\((MRP|SRP)\)", "", plabel).strip(),
                "pollster_label": plabel,
                "pollster_id": normalize_pollster_name(plabel),
                "client": client,
                "area": area,
                "date_label": dlabel,
                "fieldwork_start": start.isoformat(),
                "fieldwork_end": end.isoformat(),
                "sample_size": int(m.group(0).replace(",", "")) if m else None,
                "source_url": links[0] if links else "",
                "extra_links": links[1:],
                "national": shares,
                "other_text": other_text,
                "is_mrp": is_mrp,
            }
        )
    OUT.write_text(json.dumps(out, indent=1))
    print(f"rows in window: {len(out)}; unparsed date rows: {skipped[:10]}")
    for r in out:
        print(
            r["fieldwork_end"], r["area"], f"{r['pollster_label'][:28]:28}", f"{r['client'][:22]:22}",
            r["sample_size"], "MRP" if r["is_mrp"] else "   ",
            " ".join(f"{k}={v:g}" if v is not None else f"{k}=-" for k, v in r["national"].items()),
            "|", r["source_url"][:70],
        )


if __name__ == "__main__":
    main()
