"""Build pairs.json from the Electoral Calculus historical flat files.

Usage: python -I build.py <download dir> <output json>

Source files (semicolon-separated, one header row):
  Name;MP;Area;County;Electorate;CON;LAB;LIB;NAT;MIN;OTH
Area is 1 (Northern Ireland) to 12 (South East): the modern regions (the old
European Parliament constituencies), so the region comes straight from it.
"""

import collections
import csv
import json
import re
import sys

BASE_URL = "https://www.electoralcalculus.co.uk/"

REGION = {
    "2": "Scotland",
    "3": "North East England",
    "4": "North West England",
    "5": "Yorkshire and The Humber",
    "6": "Wales",
    "7": "West Midlands",
    "8": "East Midlands",
    "9": "East of England",
    "10": "South West England",
    "11": "London",
    "12": "South East England",
}
KEYS = ["con", "lab", "ld", "snp", "plaid", "other"]

# election key -> (flat file, boundary-set prefix, notional, MIN column is the SDP)
ELECTIONS = {
    "1983": ("electdata_1983.txt", "b83", False, True),
    "1987": ("electdata_1987.txt", "b83", False, True),
    "1987r": ("electdata_1987.txt", "b83", False, True),
    "1992": ("electdata_1992ob.txt", "b83", False, False),
    "1992n": ("electdata_1992nb.txt", "b97", True, False),
    "1997": ("electdata_1997.txt", "b97", False, False),
    "2001n": ("electdata_2001nb.txt", "b05", True, False),
    "2005": ("electdata_2005ob.txt", "b05", False, False),
}

# Seats left out of the 1987 -> 1992 pair: the 1990 interim review split Milton
# Keynes in two and moved its Buckingham wards into Milton Keynes South West.
DROP_1987_1992 = {
    "b83-buckingham",
    "b83-milton-keynes",
    "b83-milton-keynes-north-east",
    "b83-milton-keynes-south-west",
}

PAIRS = [
    ("1992n", "1997"),
    ("1987r", "1992"),
    ("1983", "1987"),
    ("2001n", "2005"),
]

# Seats where the sitting Speaker stood; the source files count the Speaker's
# votes under the party he or she was first elected for.
SPEAKER = {
    "1987": {"b83-croydon-north-east": "con"},
    "1987r": {"b83-croydon-north-east": "con"},
    "1997": {"b97-west-bromwich-west": "lab"},
    "2001n": {"b05-glasgow-north-east": "lab"},
    "2005": {"b05-glasgow-north-east": "lab"},
}

# Corrections to the source rows, keyed by (file, seat name). Each gives the six
# vote columns (CON, LAB, LIB, NAT, MIN, OTH) as they stand in the file and as
# they should be; the build stops if the file no longer holds the "before" row.
CORRECTIONS = {
    # Conservative and Liberal Democrat votes are transposed in the source: the
    # Liberal Democrats were second with 20,500 (1987: Alliance 22,922, Con 10,396;
    # 1997: LD 13,699, Con 7,707). The seat was unchanged in the 1995 review, so the
    # notional file repeats the error. The Norris database has Con 11,640, LD 20,500.
    ("electdata_1992ob.txt", "Sheffield Hillsborough"): ([20500, 27568, 11640, 0, 0, 0], [11640, 27568, 20500, 0, 0, 0]),
    ("electdata_1992nb.txt", "Sheffield Hillsborough"): ([20500, 27568, 11640, 0, 0, 0], [11640, 27568, 20500, 0, 0, 0]),
    # A dropped digit: the Rallings and Thrasher notional Conservative vote is
    # 27,159 (Norris database), which also restores a plausible turnout.
    ("electdata_1992nb.txt", "Shropshire North"): ([17159, 13978, 12283, 0, 0, 0], [27159, 13978, 12283, 0, 0, 0]),
    # The 3,095 "NAT" votes are the Orkney and Shetland Movement candidate; the
    # SNP did not stand in 1987.
    ("electdata_1987.txt", "Orkney and Shetland"): ([4959, 3995, 8881, 3095, 0, 389], [4959, 3995, 8881, 0, 0, 3484]),
    # The rest are single-figure errors in the 1983, 1987 and 1992 actual files,
    # found by comparing every seat with the Wikipedia election boxes. Each is
    # changed only where the Wikipedia figure agrees with that box's majority,
    # percentages and turnout, and the source figure gives an odd turnout or swing.
    # SDP 5,579, not 12,579 (which would put turnout 14 points above 1983 and 1992).
    ("electdata_1987.txt", "Norwood"): ([13636, 18359, 0, 0, 12579, 322], [13636, 18359, 0, 0, 5579, 322]),
    # Labour and Liberal transposed: the Liberal was second with 20,508.
    ("electdata_1987.txt", "Stroud"): ([32883, 20508, 12145, 0, 0, 0], [32883, 12145, 20508, 0, 0, 0]),
    # Labour 11,371, not 7,371.
    ("electdata_1987.txt", "Reading East"): ([28515, 7371, 0, 0, 12298, 792], [28515, 11371, 0, 0, 12298, 792]),
    # Conservative 30,248 (majority 10,380), not 32,400.
    ("electdata_1987.txt", "Taunton"): ([32400, 8754, 0, 0, 19868, 0], [30248, 8754, 0, 0, 19868, 0]),
    # Labour 13,874, not 13,230 (the least certain of these corrections).
    ("electdata_1987.txt", "Staffordshire South East"): ([25115, 13230, 14230, 0, 0, 0], [25115, 13874, 14230, 0, 0, 0]),
    # Labour 10,125, not 7,125 (the notional file's 9,529 on a smaller seat agrees).
    ("electdata_1992ob.txt", "Hertford and Stortford"): ([35716, 7125, 15506, 0, 0, 780], [35716, 10125, 15506, 0, 0, 780]),
    # Conservative 25,543 (majority 3,045), not 26,543.
    ("electdata_1992ob.txt", "Exeter"): ([26543, 22498, 12059, 0, 0, 1981], [25543, 22498, 12059, 0, 0, 1981]),
    # Liberal Democrat 3,858, not 2,858.
    ("electdata_1992ob.txt", "Streatham"): ([16608, 18925, 2858, 0, 0, 839], [16608, 18925, 3858, 0, 0, 839]),
    # Conservative 13,229 (majority 3,022), not 13,455.
    ("electdata_1992ob.txt", "Walthamstow"): ([13455, 16251, 5142, 0, 0, 929], [13229, 16251, 5142, 0, 0, 929]),
    # Labour 7,569 (majority 13,369), not 7,969.
    ("electdata_1992ob.txt", "City of London and Westminster South"): ([20938, 7969, 5392, 0, 0, 813], [20938, 7569, 5392, 0, 0, 813]),
    # Conservative 7,262 (majority 15,612), not 7,622.
    ("electdata_1983.txt", "Birmingham Small Heath"): ([7622, 22874, 0, 0, 5722, 0], [7262, 22874, 0, 0, 5722, 0]),
}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def load(dl, key):
    fname, prefix, notional, min_is_sdp = ELECTIONS[key]
    with open(f"{dl}/{fname}", encoding="latin-1", newline="") as fh:
        rows = list(csv.reader(fh, delimiter=";"))
    header, rows = rows[0], rows[1:]
    assert header == ["Name", "MP", "Area", "County", "Electorate", "CON", "LAB", "LIB", "NAT", "MIN", "OTH"], header
    seats = {}
    mismatched = []
    applied = []
    for r in rows:
        assert len(r) == 11, r
        name, _mp, area, county, electorate = r[:5]
        if area == "1":
            continue  # Northern Ireland
        cols = [int(x) for x in r[5:]]
        fix = CORRECTIONS.get((fname, name))
        if fix:
            assert cols == fix[0], f"correction no longer applies: {fname} {name} {cols}"
            cols = list(fix[1])
            applied.append(name)
        con, lab, lib, nat, mino, oth = cols
        assert min(con, lab, lib, nat, mino, oth) >= 0
        if nat and area not in ("2", "6"):
            raise ValueError(f"NAT votes outside Scotland/Wales: {r}")
        votes = {
            "con": con,
            "lab": lab,
            "ld": lib + (mino if min_is_sdp else 0),
            "snp": nat if area == "2" else 0,
            "plaid": nat if area == "6" else 0,
            "other": oth + (0 if min_is_sdp else mino),
        }
        # The winner comes from the source columns, where the largest minor
        # party sits apart from the summed "other" candidates.
        top = max(range(6), key=lambda i: cols[i])
        assert sorted(cols)[-1] > sorted(cols)[-2], f"tie in {r}"
        col_key = [
            "con",
            "lab",
            "ld",
            "snp" if area == "2" else "plaid",
            "ld" if min_is_sdp else "other",
            "other",
        ][top]
        merged_top = max(KEYS, key=lambda k: votes[k])
        if merged_top != col_key:
            mismatched.append((name, col_key, merged_top, votes))
        sid = f"{prefix}-{slug(name)}"
        assert sid not in seats, sid
        seats[sid] = {
            "name": name,
            "region": REGION[area],
            "county": county,
            "votes": votes,
            "winner": col_key,
        }
        if sid in SPEAKER.get(key, {}):
            seats[sid]["speaker"] = True
    assert len(applied) == sum(1 for f, _ in CORRECTIONS if f == fname), (fname, applied)
    dropped = {}
    if key in ("1987r", "1992"):
        for sid in DROP_1987_1992:
            if sid in seats:
                dropped[sid] = seats.pop(sid)
    return {"notional": notional, "source": BASE_URL + fname, "seats": seats}, mismatched, dropped


def summary(seats):
    tot = collections.Counter()
    win = collections.Counter()
    reg = collections.Counter()
    for s in seats.values():
        for k in KEYS:
            tot[k] += s["votes"][k]
        win[s["winner"]] += 1
        reg[s["region"]] += 1
    return tot, win, reg


def main():
    dl, out = sys.argv[1], sys.argv[2]
    elections = {}
    dropped = {}
    for key in ELECTIONS:
        elections[key], mismatched, gone = load(dl, key)
        if gone:
            dropped[key] = dict(sorted(gone.items()))
        if mismatched:
            print(f"!! {key}: winner differs from the largest merged vote: {mismatched}")

    notes = {
        ("1992n", "1997"): (
            "Both on the 1997 boundaries, 641 GB seats. 1992n is the Rallings and Thrasher notional "
            "result as carried in the Electoral Calculus '1992 (Implied)' file. Speaker Betty Boothroyd "
            "(West Bromwich West, 1997) is counted as lab; Con and LD did not stand there. Tatton 1997: "
            "Lab and LD stood down for Martin Bell, who is in other. The notional ld vote includes about "
            "28,600 votes cast for the two Social Democrat MPs in Greenwich and Woolwich, so Greenwich "
            "and Woolwich shows a large ld fall. After two corrections (see corrections) the 568 English "
            "and Welsh seats agree with the Norris database in all but 18, none by more than 700 votes "
            "bar a Plaid/Green joint candidate in Torfaen. Scotland's 72 notional seats are unchecked."
        ),
        ("1987r", "1992"): (
            "1983 boundaries, 631 GB seats. Dropped: Buckingham and Milton Keynes (1987); Buckingham, "
            "Milton Keynes North East and Milton Keynes South West (1992), because the 1990 interim "
            "review split Milton Keynes and moved Buckingham's Milton Keynes wards. 1987r is 1987 "
            "without those two seats. 1987 ld is the Liberal/SDP Alliance. Speaker Bernard Weatherill "
            "(Croydon North East, 1987) is counted as con. Greenwich and Woolwich 1992: the sitting "
            "Social Democrat MPs are in other and no Liberal Democrat stood. Source errors found are "
            "corrected (see corrections)."
        ),
        ("1983", "1987"): (
            "1983 boundaries, all 633 GB seats. ld is the Liberal/SDP Alliance (Liberal plus SDP "
            "columns). Speaker Bernard Weatherill (Croydon North East, 1987) is counted as con. Source "
            "errors found are corrected (see corrections)."
        ),
        ("2001n", "2005"): (
            "2005 boundaries, 628 GB seats. 2001n is the actual 2001 result in England and Wales and "
            "the Electoral Calculus 'implied' result for the 59 new Scottish seats. That Scottish "
            "notional keeps the actual Scottish party totals and gives the published notional seat "
            "split (Lab 46, LD 9, SNP 4), but its seat shares differ from the Denver, Rallings and "
            "Thrasher figures in the Norris database by more than 2 points in 9 of 57 seats compared "
            "(largest: Dunbartonshire West, Dunbartonshire East, Argyll and Bute). Speaker Michael "
            "Martin (Glasgow North East) is counted as lab in both. Staffordshire South 2005 is the "
            "delayed poll of 23 June 2005."
        ),
    }
    pairs = []
    for base, target in PAIRS:
        b, t = elections[base]["seats"], elections[target]["seats"]
        assert set(b) == set(t), (base, target, sorted(set(b) ^ set(t)))
        for sid in b:
            assert b[sid]["region"] == t[sid]["region"], sid
        speaker = sorted(set(SPEAKER.get(base, {})) | set(SPEAKER.get(target, {})))
        pairs.append(
            {
                "label": f"{base}→{target}",
                "base": base,
                "target": target,
                "seats": len(b),
                "speaker_seats": speaker,
                "notes": notes[(base, target)],
            }
        )

    doc = {
        "source": BASE_URL + "flatfile.html",
        "party_columns": (
            "con=CON, lab=LAB, ld=LIB (plus MIN, the SDP, in 1983 and 1987), snp=NAT in Scotland, "
            "plaid=NAT in Wales, other=OTH (plus MIN from 1992 on). Northern Ireland dropped."
        ),
        "corrections": [
            {"file": f, "seat": n, "columns": "CON,LAB,LIB,NAT,MIN,OTH", "source_row": a, "used": b}
            for (f, n), (a, b) in CORRECTIONS.items()
        ],
        "pairs": pairs,
        "elections": elections,
        "dropped": dropped,
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(f"wrote {out}")
    for key, e in elections.items():
        tot, win, reg = summary(e["seats"])
        total = sum(tot.values())
        print(f"{key}: {len(e['seats'])} seats, winners {dict(win)}, votes {total}")


if __name__ == "__main__":
    main()
