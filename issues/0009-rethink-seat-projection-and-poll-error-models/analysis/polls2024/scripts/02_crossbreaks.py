"""Run the repo's pure poll parsers over the indexed 2024 polls.

Reads ../index.json, writes ../parsed.json: one record per non-MRP poll with
status ok/fail/skip, the reason, the tables URL used, and the parsed figures in
a neutral shape (canonical party names, source region keys + region map).

Nothing here touches the database through the repo (runlib disables
core.db.Database); the only database use is a read-only sqlite3 connection in
03_build.py.
"""
from __future__ import annotations

import json
import re
import sys
import traceback
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runlib  # noqa: E402
from links import table_links  # noqa: E402

fetchlib = runlib.fetchlib
M = runlib.MODULES
OUT = fetchlib.ROOT / "parsed.json"
NAT = "__national__"

# ---------------------------------------------------------------------------
# Small in-memory adaptations for 2024 table formats (the repo is not edited).
# ---------------------------------------------------------------------------

# Survation 2024: VI question worded "which party would you vote for" /
# "which of the following candidates are you most likely to vote for".
_sv = M["survation"]
_sv_orig_find = _sv._find_vi_table_start


def _sv_find(sheet: Any) -> int:
    try:
        return _sv_orig_find(sheet)
    except ValueError:
        starts, preferred = [], []
        for row in range(1, sheet.max_row + 1):
            h = _sv._cell_text(sheet.cell(row, 1).value).lower()
            if "table_" not in h or "vote for" not in h:
                continue
            starts.append(row)
            base = _sv._cell_text(sheet.cell(row + 1, 1).value).lower()
            if "undecided" in base and "remove" in base:
                preferred.append(row)
        if preferred:
            return preferred[-1]
        if starts:
            return starts[-1]
        raise


_sv._find_vi_table_start = _sv_find
_sv.SOURCE_REGION_TO_INTERNAL = {
    **_sv.SOURCE_REGION_TO_INTERNAL,
    "Yorkshire and the Humber": "Yorkshire and The Humber",
    "Yorkshire & Humber": "Yorkshire and The Humber",
}
_sv.PARTY_NAME_MAP = {**_sv.PARTY_NAME_MAP, "Plaid": "Plaid Cymru"}

# Opinium 2024: SNP and Plaid Cymru are rows of the headline sheet.
_op = M["opinium"]
_op.PARTY_NAME_MAP = {
    **_op.PARTY_NAME_MAP,
    "SNP": "Scottish National Party",
    "Plaid Cymru": "Plaid Cymru",
    "Plaid": "Plaid Cymru",
    "Greens": "Green",  # label on the 'HeadlineVIConstituency' (campaign method) sheet
}
_op_orig_sheet = _op._find_headline_sheet
_OP_SHEET: dict[str, str | None] = {"name": None}


def _op_sheet(workbook: Any) -> Any:
    if _OP_SHEET["name"] and _OP_SHEET["name"] in workbook.sheetnames:
        return workbook[_OP_SHEET["name"]]
    return _op_orig_sheet(workbook)


_op._find_headline_sheet = _op_sheet

# Deltapoll 2024: some PDFs label Plaid Cymru "PC"; the final poll's
# cross-month fieldwork line ("29th June - 3rd July 2024") is not parsed.
_dp = M["deltapoll"]
_dp.PARTY_LABEL_TO_CANONICAL = {**_dp.PARTY_LABEL_TO_CANONICAL, "PC": "Plaid Cymru"}
_dp_orig_fw = _dp._parse_fieldwork
_DP_FALLBACK: dict[str, Any] = {"dates": None, "used": False}


def _dp_fw(lines: list[str]) -> tuple[date, date]:
    try:
        return _dp_orig_fw(lines)
    except ValueError:
        if _DP_FALLBACK["dates"] is None:
            raise
        _DP_FALLBACK["used"] = True
        return _DP_FALLBACK["dates"]


_dp._parse_fieldwork = _dp_fw


# ---------------------------------------------------------------------------
# Normalising a ParsedPoll into a neutral record
# ---------------------------------------------------------------------------


def by_region(party_regions: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for party, vals in party_regions.items():
        for region, share in vals.items():
            out.setdefault(region, {})[party] = share
    return out


def bases_of(p: Any) -> list[dict[str, Any]]:
    return [
        {
            "regions": list(b.regions),
            "unweighted_n": b.unweighted_n,
            "weighted_n": b.weighted_n,
            "kind": str(getattr(b.kind, "value", b.kind)),
        }
        for b in getattr(p, "bases", [])
    ]


def neutral(p: Any, *, region_map: dict[str, list[str]] | None) -> dict[str, Any]:
    """Turn any importer's ParsedPoll into {national, regions_src, region_map, bases...}."""
    d: dict[str, Any] = {
        "fieldwork_start": p.fieldwork_start.isoformat(),
        "fieldwork_end": p.fieldwork_end.isoformat(),
        "sample_size": p.sample_size,
        "bases": bases_of(p),
    }
    pr = getattr(p, "party_macro_percentages", None) or getattr(p, "party_region_percentages", None) or {}
    regions = by_region(pr)
    national = regions.pop(NAT, None)
    if national is None and getattr(p, "party_percentages", None):
        national = dict(p.party_percentages)
    d["national"] = national
    d["regions_src"] = regions
    d["region_map"] = region_map if region_map is not None else {r: [r] for r in regions}
    return d


def is_tweet(url: str) -> bool:
    return urlsplit(url).netloc.lower() in {"x.com", "twitter.com", "www.x.com", "www.twitter.com"}


class Skip(Exception):
    """A poll whose tables are not reachable in one obvious hop."""


# ---------------------------------------------------------------------------
# Per-pollster handlers: return (tables_url, neutral record, notes)
# ---------------------------------------------------------------------------


def h_yougov(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["yougov"]
    url = row["source_url"]
    notes: list[str] = []
    if is_tweet(url):
        raise Skip("source link is a tweet; tables file not one hop away")
    if "_pubapis" in url:
        raise Skip("source link is YouGov's tracker download (xlsx of headline trend, no crossbreaks)")
    try:
        p = m.fetch_parsed_poll(url)
    except ValueError as e:
        if "isolate Westminster headline" not in str(e):
            raise
        # 3-4 June layout: section is headed "HEADLINE VOTING INTENTION" only.
        text = m.extract_pdf_text(url).replace("HEADLINE VOTING INTENTION", "Westminster Voting Intention", 1)
        p = m.parse_poll(text)
        notes.append("adapted: 'HEADLINE VOTING INTENTION' heading rewritten so the repo parser finds the section")
        if not p.bases:
            # Two unlabelled count rows (weighted, then unweighted); last six columns are the macro regions.
            rows = [ln for ln in text.splitlines()[:12] if re.fullmatch(r"\d+(?: \d+){20,}", ln.strip())]
            if len(rows) >= 2:
                w = [int(x) for x in rows[0].split()]
                u = [int(x) for x in rows[1].split()]
                order = ["Wales", "Scotland", "North", "Midlands", "London", "Rest of South"]
                extra = [{"regions": [], "unweighted_n": u[0], "weighted_n": w[0], "kind": "all_adults"}]
                for i, macro in enumerate(order):
                    extra.append(
                        {
                            "regions": m.MACRO_TO_INTERNAL_REGIONS[macro],
                            "unweighted_n": u[-6 + i],
                            "weighted_n": w[-6 + i],
                            "kind": "all_adults",
                        }
                    )
                rec = neutral(p, region_map=m.MACRO_TO_INTERNAL_REGIONS)
                rec["bases"] = extra
                notes.append("bases read from the two unlabelled count rows (weighted, unweighted) of page 1")
                return url, rec, notes
    return url, neutral(p, region_map=m.MACRO_TO_INTERNAL_REGIONS), notes


def h_survation(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["survation"]
    url = row["source_url"]
    if "list-manage.com" in url:
        links = [h for h, _ in table_links(url)]
        raise Skip(
            "link redirects to the final-poll article, which links only the MRP update workbook "
            f"({', '.join(links)[:160]}); no VI tables file one hop away"
        )
    p = m.fetch_parsed_poll(url, year_hint=2024)
    rec = neutral(p, region_map=None)
    notes = ["adapted: VI table located by 2024 question wording; 'Plaid' and 'Yorkshire and the Humber' label aliases added"]
    # Macro columns (North/Midlands/South) are copied to their regions by the parser:
    # rebuild the macro grouping from the multi-region bases.
    rmap: dict[str, list[str]] = {}
    src: dict[str, dict[str, float]] = {}
    grouped = [b["regions"] for b in rec["bases"] if len(b["regions"]) > 1]
    used: set[str] = set()
    for group in grouped:
        key = "+".join(group)
        present = [r for r in group if r in rec["regions_src"]]
        if not present:
            continue
        rmap[key] = group
        src[key] = rec["regions_src"][present[0]]
        used.update(group)
    for r, shares in rec["regions_src"].items():
        if r not in used:
            rmap[r] = [r]
            src[r] = shares
    rec["regions_src"], rec["region_map"] = src, rmap
    return url, rec, notes


def h_more_in_common(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["more_in_common"]
    p = m.fetch_parsed_poll(row["source_url"], year_hint=2024)
    return row["source_url"], neutral(p, region_map=None), []


def h_opinium(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["opinium"]
    url = row["source_url"]
    if is_tweet(url):
        raise Skip("source link is a tweet; tables file not one hop away")
    if "substack.com" in url:
        links = [h for h, _ in table_links(url)]
        if not links:
            raise Skip("source link is a Substack article with no link to a tables file")
        url = links[0]
    notes = ["adapted: 'SNP'/'Plaid Cymru'/'Greens' row labels added to the party map"]
    wb = m.extract_workbook(url)
    headline_sheets = [n for n in wb.sheetnames if "headline" in n.lower()]
    best: tuple[float, str, Any] | None = None
    for name in headline_sheets:
        _OP_SHEET["name"] = name
        try:
            p = m.parse_poll(wb, source_url=url, fieldwork_year_hint=2024)
        except ValueError:
            continue
        finally:
            _OP_SHEET["name"] = None
        nat = {party: v[NAT] for party, v in p.party_macro_percentages.items()}
        wiki = row["national"]
        key = {"Conservative": "con", "Labour": "lab", "Liberal Democrats": "ld", "Reform UK": "reform", "Green": "green"}
        dist = sum(abs(nat[k] - (wiki[v] or 0)) for k, v in key.items())
        if best is None or dist < best[0]:
            best = (dist, name, p)
    if best is None:
        raise ValueError("no headline sheet parsed")
    if len(headline_sheets) > 1:
        notes.append(
            f"workbook has headline sheets {headline_sheets}; used '{best[1]}' (closest to the published headline, "
            f"sum |diff| over 5 parties = {best[0]:g})"
        )
    return url, neutral(best[2], region_map=m.MACRO_TO_INTERNAL_REGIONS), notes


def h_deltapoll(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["deltapoll"]
    url = row["source_url"]
    _DP_FALLBACK["dates"] = (date.fromisoformat(row["fieldwork_start"]), date.fromisoformat(row["fieldwork_end"]))
    _DP_FALLBACK["used"] = False
    pdf = m._resolve_pdf_url(url)
    p = m.fetch_parsed_poll(pdf)
    notes = []
    if _DP_FALLBACK["used"]:
        notes.append("adapted: fieldwork line not parsed by the repo parser; dates taken from Wikipedia")
    rec = neutral(p, region_map=m.MACRO_TO_INTERNAL_REGIONS)
    if not rec["regions_src"]:
        notes.append(
            "regional block not parsed: this PDF's extracted text separates row labels from the regional "
            "figures (label 'PC' alias added so the national table parses)"
        )
    return pdf, rec, notes


def h_techne(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["techne"]
    notes = ["Techne importer reads national shares only (no regional table)"]
    url = row["source_url"]
    try:
        p = m.fetch_parsed_poll(url, year_hint=2024)
    except ValueError:
        archived = [u for u in row["extra_links"] if "web.archive.org" in u]
        if not archived:
            raise
        url = archived[0]
        p = m.fetch_parsed_poll(url, year_hint=2024)
        notes.append("live PDF gone; read from the archive link Wikipedia lists")
    return url, neutral(p, region_map={}), notes


# BMG 2024: the "other" row is labelled "Another party" (lower-case p).
_bmg = M["bmg_research"]
_bmg.PARTY_NAME_MAP = {**_bmg.PARTY_NAME_MAP, "Another party": "Other"}
# The i articles do not link the tables. BMG's own release for campaign week 3 lives at
# /news/week-3-of-general-election-voting-intention/ and links exactly one workbook; the
# other weeks follow the same slug. Each match is verified against Wikipedia's fieldwork end.
# In the weeks 2-4 workbooks the Region block starts one column earlier (East Midlands in
# column 33), left of where the repo's column scan begins, so East Midlands was dropped.
_bmg_orig_cols = _bmg._region_columns


def _bmg_cols(sheet: Any, regional_start: int) -> dict[str, int]:
    cols = _bmg_orig_cols(sheet, regional_start)
    for col in range(30, 34):
        header = _bmg._normalize_header(_bmg._cell_text(sheet.cell(regional_start + 3, col).value))
        internal = _bmg.SOURCE_REGION_TO_INTERNAL.get(header)
        if internal is not None and internal not in cols:
            cols[internal] = col
    return cols


_bmg._region_columns = _bmg_cols
_BMG_WEEK = {"2024-06-05": 2, "2024-06-12": 3, "2024-06-19": 4, "2024-06-26": 5}


def h_bmg(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["bmg_research"]
    url = row["source_url"]
    notes: list[str] = [
        "adapted: 'Another party' row label added to the party map; region column scan widened by 4 columns "
        "(East Midlands sits left of the repo scan range in the weeks 2-4 workbooks)"
    ]
    host = urlsplit(url).netloc.lower()
    guessed = False
    if not url.lower().endswith(".xlsx"):
        page = url
        if "inews" in host:
            week = _BMG_WEEK.get(row["fieldwork_end"])
            if week is None:
                raise Skip("source link is the i article, which does not link the tables")
            page = f"https://bmgresearch.com/news/week-{week}-of-general-election-voting-intention/"
            guessed = True
        try:
            links = [h for h, _ in table_links(page) if h.lower().split("?")[0].endswith(".xlsx")]
        except RuntimeError as e:
            raise Skip(f"release page not retrievable ({e}); tables not one hop away") from e
        links = list(dict.fromkeys(links))
        if len(links) != 1:
            raise Skip(f"release page {page} links {len(links)} workbooks; tables not one obvious hop away")
        notes.append(
            f"tables workbook taken from BMG release page {page}"
            + (" (page found by the campaign-week slug pattern, since the i article links no tables)" if guessed else "")
        )
        url = links[0]
    p = m.fetch_parsed_poll(url, year_hint=2024)
    if guessed:
        if p.fieldwork_end.isoformat() != row["fieldwork_end"] or p.sample_size != row["sample_size"]:
            raise Skip(
                f"workbook on guessed release page has fieldwork ending {p.fieldwork_end} and sample "
                f"{p.sample_size}, not {row['fieldwork_end']} / {row['sample_size']}; not used"
            )
        notes.append("guessed page verified: workbook's fieldwork end and sample size equal Wikipedia's")
    return url, neutral(p, region_map=None), notes


def h_ipsos(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["ipsos"]
    url = row["source_url"]
    try:
        p = m.fetch_parsed_poll(url)
    except ValueError as e:
        if "combined voting intention (ALL)" not in str(e):
            raise
        text = m.extract_pdf_text(url)
        text = re.sub(r"(COMBINED VOTING INTENTION) - WESTMINSTER - TOTAL", r"\1 - ALL", text)
        text = re.sub(r"(COMBINED VOTING INTENTION) - WESTMINSTER - (LIKELY TO VOTE)", r"\1 - \2", text)
        try:
            p = m.parse_poll(text)
        except ValueError as e2:
            raise ValueError(
                "2024 Ipsos tables differ from the layout the repo parser reads: tables are titled "
                "'... - WESTMINSTER - TOTAL/LIKELY TO VOTE', carry an extra 'UnWgt Total' column, and the "
                "'ONS Regions' block has no Wales column (North excl Scot / Midlands / South excl London / "
                f"Greater London / England / Scot). After retitling: {e2}"
            ) from e2
    return url, neutral(p, region_map=m.MACRO_REGION_TO_INTERNAL), []


def h_focaldata(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["focaldata"]
    url = row["source_url"]
    notes: list[str] = []
    if is_tweet(url):
        raise Skip("source link is a tweet; tables file not one hop away")
    low = url.lower().split("?")[0]
    if not low.endswith((".xlsx", ".xls")) and "docs.google.com" not in url:
        page = url.split("?")[0]
        links = [h for h, _ in table_links(page) if re.search(r"docs\.google\.com/spreadsheets|\.xlsx?(\?|$)", h, re.I)]
        if not links:
            raise Skip("source link is an article with no link to a tables file")
        notes.append(f"tables found one hop from {page}")
        url = links[0]
    try:
        p = m.fetch_parsed_poll(url, year_hint=2024, fieldwork_label=row["date_label"] + " 2024")
    except ValueError as e:
        if "401" in str(e) and "docs.google.com" in url:
            raise Skip(f"article links a Google Sheet of tables that is no longer public (HTTP 401): {url}") from e
        raise
    return url, neutral(p, region_map=m.MACRO_TO_INTERNAL_REGIONS), notes


def h_lord_ashcroft(row: dict[str, Any]) -> tuple[str, dict[str, Any], list[str]]:
    m = M["lord_ashcroft"]
    xls = m._resolve_xls_url(row["source_url"])
    try:
        p = m.parse_poll_from_xls_url(xls)
    except ValueError as e:
        if "VOTING INTENTION block not found" in str(e):
            raise ValueError(
                "2024 campaign tables have no voting-intention question table: VI appears only as a banner "
                "(derived from the 0-100 likelihood-to-vote-for-each-party question), so there is no "
                f"party-by-region table to read ({xls})"
            ) from e
        raise
    return xls, neutral(p, region_map=None), []


HANDLERS = {
    "yougov": h_yougov,
    "survation": h_survation,
    "more_in_common": h_more_in_common,
    "opinium": h_opinium,
    "deltapoll": h_deltapoll,
    "techne": h_techne,
    "bmg_research": h_bmg,
    "ipsos": h_ipsos,
    "focaldata": h_focaldata,
    "lord_ashcroft": h_lord_ashcroft,
}


def main() -> None:
    only = set(sys.argv[1:])
    idx = json.loads((fetchlib.ROOT / "index.json").read_text())
    prev = {}
    if OUT.exists():
        prev = {r["key"]: r for r in json.loads(OUT.read_text())}
    out = []
    for row in idx:
        if row["is_mrp"]:
            continue
        key = f"{row['pollster_id']}|{row['fieldwork_end']}|{row['sample_size']}|{row['client']}"
        rec: dict[str, Any] = {"key": key, "status": "no_importer", "reason": "", "tables_url": "", "notes": []}
        handler = HANDLERS.get(row["pollster_id"])
        if handler is None:
            rec["reason"] = "no importer module for this pollster"
        elif only and row["pollster_id"] not in only and key in prev:
            rec = prev[key]
        else:
            runlib.SERVED_FROM.clear()
            try:
                tables_url, parsed, notes = handler(row)
                rec.update(status="ok", tables_url=tables_url, parsed=parsed, notes=notes)
            except Skip as e:
                rec.update(status="skip", reason=str(e))
            except Exception as e:  # noqa: BLE001 - every failure is recorded with its reason
                rec.update(status="fail", reason=f"{type(e).__name__}: {str(e)[:500]}")
                if "-v" in sys.argv:
                    traceback.print_exc()
            if runlib.SERVED_FROM:
                rec["wayback"] = dict(runlib.SERVED_FROM)
            print(f"{rec['status']:5} {row['pollster_id']:15} {row['fieldwork_end']} {rec['reason'][:150]}", flush=True)
        out.append(rec)
        OUT.write_text(json.dumps(out, indent=1))
    OUT.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
