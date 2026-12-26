"""Build ../polls2024.json from index.json + parsed.json, with the regional sanity check.

The database is opened read-only (sqlite3 URI mode=ro) for two things only:
2024 votes cast per region (election id 1) and region populations (map id 2).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from importers.polls.bases import apportion  # noqa: E402 - pure largest-remainder split

ROOT = Path(__file__).resolve().parent.parent
DB = "file:/home/philiph/dbs/elections.db?mode=ro"
GB_REGIONS = [
    "South East England",
    "West Midlands",
    "North West England",
    "East Midlands",
    "London",
    "Yorkshire and The Humber",
    "East of England",
    "South West England",
    "North East England",
    "Scotland",
    "Wales",
]
CANON = {
    "Conservative": "con",
    "Labour": "lab",
    "Liberal Democrats": "ld",
    "Scottish National Party": "snp",
    "Plaid Cymru": "pc",
    "Green": "green",
    "Reform UK": "reform",
    "Other": "other",
}
KEYS = ["con", "lab", "ld", "snp", "pc", "green", "reform", "other"]
FLAG = 3.0
# Regional blocks removed after review of the sanity check: key -> reason.
DROP_REGIONS: dict[str, str] = {}
DROP_FILE = ROOT / "scripts" / "drop_regions.json"
if DROP_FILE.exists():
    DROP_REGIONS = json.loads(DROP_FILE.read_text())


def db_facts() -> tuple[dict[str, float], dict[str, int], dict[str, float]]:
    con = sqlite3.connect(DB, uri=True)
    try:
        votes = dict(
            con.execute(
                "select r.name, sum(v.vote_total) from votes v join seats s on s.id = v.seat_id "
                "join regions r on r.id = s.region_id where v.election_id = 1 group by r.name"
            ).fetchall()
        )
        pop = dict(con.execute("select name, population from regions where map_id = 2").fetchall())
        party = dict(
            con.execute(
                "select p.name, sum(v.vote_total) from votes v join seats s on s.id = v.seat_id "
                "join regions r on r.id = s.region_id join parties p on p.id = v.party_id "
                "where v.election_id = 1 and r.name != 'Northern Ireland' group by p.name"
            ).fetchall()
        )
    finally:
        con.close()
    gb = sum(votes[r] for r in GB_REGIONS)
    weights = {r: votes[r] / gb for r in GB_REGIONS}
    tot = sum(party.values())
    result = {k: 0.0 for k in KEYS}
    for name, v in party.items():
        result[CANON.get(name, "other")] += 100 * v / tot
    return weights, pop, result


def to_keys(shares: dict[str, float]) -> dict[str, float]:
    out = {k: 0.0 for k in KEYS}
    for party, v in shares.items():
        out[CANON[party]] += float(v)
    return {k: round(v, 2) for k, v in out.items()}


def main() -> None:
    weights, pop, result = db_facts()
    idx = json.loads((ROOT / "index.json").read_text())
    parsed = {r["key"]: r for r in json.loads((ROOT / "parsed.json").read_text())}
    polls: list[dict[str, Any]] = []
    flagged: list[str] = []
    for row in idx:
        if row["is_mrp"]:
            continue
        key = f"{row['pollster_id']}|{row['fieldwork_end']}|{row['sample_size']}|{row['client']}"
        rec = parsed[key]
        notes: list[str] = []
        national = {k: row["national"].get(k) for k in KEYS}
        missing = [k for k, v in national.items() if v is None]
        if missing:
            sep = [k for k in missing if k != "other"]
            if sep:
                notes.append(f"Wikipedia gives no separate figure for {', '.join(sep)} (null; counted in other)")
            if "other" in missing:
                notes.append("Wikipedia gives no figure for other (null)")
        if row["area"] != "GB":
            notes.append(f"Wikipedia area is {row['area']}: headline is UK-wide (other includes Northern Ireland parties)")
        poll: dict[str, Any] = {
            "pollster": row["pollster"],
            "client": None if row["client"] in {"N/A", "", "–"} else row["client"],
            "fieldwork_start": row["fieldwork_start"],
            "fieldwork_end": row["fieldwork_end"],
            "sample_size": row["sample_size"],
            "area": row["area"],
            "source_url": row["source_url"],
            "tables_url": "",
            "national": national,
            "national_source": "wikipedia",
            "regions": {},
            "region_n": {},
            "macro_split": [],
            "crossbreak_status": rec["status"],
        }
        if rec["status"] != "ok":
            notes.append(f"no crossbreaks ({rec['status']}): {rec['reason']}")
        else:
            p = rec["parsed"]
            poll["tables_url"] = rec.get("wayback", {}).get(rec["tables_url"], rec["tables_url"])
            if poll["tables_url"] != rec["tables_url"]:
                notes.append(f"tables no longer live at {rec['tables_url']}; read from the Wayback Machine copy")
            notes.extend(rec["notes"])
            if p["national"]:
                poll["national_tables"] = to_keys(p["national"])
            if p["sample_size"] != row["sample_size"]:
                poll["sample_size_tables"] = p["sample_size"]
                notes.append(
                    f"tables give n={p['sample_size']} (Wikipedia {row['sample_size']}); the tables figure may be "
                    "the voting-intention base rather than the full sample"
                )
            if (p["fieldwork_start"], p["fieldwork_end"]) != (row["fieldwork_start"], row["fieldwork_end"]):
                notes.append(f"tables give fieldwork {p['fieldwork_start']}..{p['fieldwork_end']}")
            regions: dict[str, dict[str, float]] = {}
            macro_raw: dict[str, dict[str, float]] = {}
            for src_key, shares in p["regions_src"].items():
                internal = [r for r in p["region_map"].get(src_key, []) if r in GB_REGIONS]
                if not internal:
                    continue
                vals = to_keys(shares)
                if len(internal) > 1:
                    macro_raw[src_key] = vals
                    poll["macro_split"].extend(internal)
                for r in internal:
                    regions[r] = dict(vals)
            if key in DROP_REGIONS:
                notes.append(f"regional block DROPPED after sanity check: {DROP_REGIONS[key]}")
                regions, macro_raw, poll["macro_split"] = {}, {}, []
            if regions:
                absent = [r for r in GB_REGIONS if r not in regions]
                if absent:
                    notes.append(f"no figures for: {', '.join(absent)}")
                sums = [sum(v.values()) for v in regions.values()]
                mean_sum = sum(sums) / len(sums)
                poll["region_share_sum_mean"] = round(mean_sum, 1)
                if not 97 <= mean_sum <= 103:
                    notes.append(
                        f"regional shares sum to {mean_sum:.1f} on average, not ~100: regional table is on a "
                        "different base from the headline (raw figures kept, not renormalised)"
                    )
                poll["regions"] = {r: regions[r] for r in GB_REGIONS if r in regions}
                poll["macro_split"] = [r for r in GB_REGIONS if r in poll["macro_split"]]
                if macro_raw:
                    poll["macro_regions_raw"] = macro_raw
                # Bases. Normally the unweighted count; but where the regional unweighted counts add to
                # well over the national one (Opinium prints full-sample unweighted counts in the
                # crossbreak columns of its "giving voting intention" base row), use the weighted base.
                nat_b = next((b for b in p["bases"] if not b["regions"]), None)
                reg_b = [b for b in p["bases"] if b["regions"]]
                use_weighted = bool(
                    nat_b
                    and nat_b["unweighted_n"]
                    and reg_b
                    and all(b["unweighted_n"] is not None and b["weighted_n"] is not None for b in reg_b)
                    and sum(b["unweighted_n"] for b in reg_b) > 1.1 * nat_b["unweighted_n"]
                )
                if use_weighted:
                    notes.append(
                        "regional unweighted counts add to more than the national base (they are full-sample "
                        "counts), so region_n holds the weighted base behind the shares"
                    )
                    for b in p["bases"]:
                        b["unweighted_n"] = None
                kinds = set()
                unw = False
                for b in p["bases"]:
                    internal = [r for r in b["regions"] if r in GB_REGIONS and r in regions]
                    if not internal:
                        if not b["regions"]:
                            poll["national_n"] = b["unweighted_n"] or b["weighted_n"]
                        continue
                    n = b["unweighted_n"] if b["unweighted_n"] is not None else b["weighted_n"]
                    unw = unw or b["unweighted_n"] is not None
                    kinds.add(b["kind"])
                    if len(b["regions"]) == 1:
                        poll["region_n"][internal[0]] = n
                    else:
                        full = [r for r in b["regions"] if r in pop]
                        parts = apportion(n, [int(pop[r]) for r in full])
                        for r, part in zip(full, parts, strict=True):
                            if r in regions:
                                poll["region_n"][r] = part
                if poll["region_n"]:
                    poll["region_n_basis"] = (
                        f"{'unweighted' if unw else 'weighted'} base, kind={'/'.join(sorted(kinds))}"
                        + ("; macro-region bases apportioned by region population" if poll["macro_split"] else "")
                    )
                # Sanity: GB share implied by weighting regions by 2024 votes cast.
                have = [r for r in GB_REGIONS if r in regions]
                wsum = sum(weights[r] for r in have)
                implied = {k: round(sum(weights[r] * regions[r][k] for r in have) / wsum, 1) for k in KEYS}
                poll["implied_gb"] = implied
                ref = dict(national)
                for k in KEYS:
                    if ref[k] is None and poll.get("national_tables"):
                        ref[k] = poll["national_tables"][k]
                diffs = {k: round(implied[k] - ref[k], 1) for k in KEYS if ref[k] is not None}
                poll["implied_minus_headline"] = diffs
                bad = {k: d for k, d in diffs.items() if abs(d) > FLAG}
                if bad:
                    flagged.append(f"{row['pollster']} {row['fieldwork_end']} n={row['sample_size']}: {bad}")
                    notes.append(f"sanity check: implied GB differs from headline by >3 points for {bad}")
        if rec["status"] == "ok" and not poll["regions"]:
            poll["crossbreak_status"] = "national_only"
        poll["notes"] = "; ".join(notes)
        polls.append(poll)

    (ROOT / "polls2024.json").write_text(json.dumps(polls, indent=1, ensure_ascii=False))

    # ---- summary -------------------------------------------------------
    from collections import Counter, defaultdict

    print(f"polls: {len(polls)}  with crossbreaks: {sum(1 for p in polls if p['regions'])}")
    per: dict[str, Counter] = defaultdict(Counter)
    for p in polls:
        per[p["pollster"]]["listed"] += 1
        per[p["pollster"]]["xb" if p["regions"] else p["crossbreak_status"]] += 1
    for name in sorted(per):
        print(f"  {name:26} {dict(per[name])}")
    print("flagged (>3 pts):")
    for f in flagged:
        print("  ", f)
    worst = []
    for p in polls:
        if p["regions"]:
            d = p["implied_minus_headline"]
            k = max(d, key=lambda x: abs(d[x]))
            worst.append((abs(d[k]), p["pollster"], p["fieldwork_end"], k, d[k], p.get("region_share_sum_mean")))
    for w in sorted(worst, reverse=True):
        print("   max diff", w)
    print("tables national vs Wikipedia headline (max abs diff, party):")
    for p in polls:
        nt = p.get("national_tables")
        if nt:
            d = {k: round(nt[k] - p["national"][k], 1) for k in KEYS if p["national"][k] is not None}
            k = max(d, key=lambda x: abs(d[x]))
            if abs(d[k]) >= 1.5:
                print("   ", p["pollster"], p["fieldwork_end"], k, d[k])
    final = [p for p in polls if p["fieldwork_end"] >= "2024-06-27"]
    avg = {}
    for k in KEYS:
        vals = [p["national"][k] for p in final if p["national"][k] is not None]
        avg[k] = (round(sum(vals) / len(vals), 1), len(vals))
    print(f"final week (end >= 2024-06-27): {len(final)} polls; unweighted mean:", avg)
    print("2024 GB result:", {k: round(v, 1) for k, v in result.items()})


if __name__ == "__main__":
    main()
