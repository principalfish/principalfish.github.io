"""Checks on pairs.json: published totals, regions, pair matching, odd seats.

Usage: python -I checks.py <pairs.json>

Published figures are the UK totals on the English Wikipedia general election
pages (and the 2005 results template), less the Northern Ireland valid vote and
the Northern Ireland Conservative vote from the matching "in Northern Ireland"
pages. Labour totals there leave the Speaker out in 1997, 2001 and 2005.
"""

import collections
import json
import statistics
import sys

KEYS = ["con", "lab", "ld", "snp", "plaid", "other"]

PUBLISHED = {
    "1983": {
        "seats": {"con": 397, "lab": 209, "ld": 23, "snp": 2, "plaid": 2},
        "votes": {"con": 13012316, "lab": 8456934, "ld": 7780949, "snp": 331975, "plaid": 125309},
        "total": 30671137 - 764925,
    },
    "1987": {
        "seats": {"con": 376, "lab": 229, "ld": 22, "snp": 3, "plaid": 3},  # con includes the Speaker
        "votes": {"con": 13760583, "lab": 10029807, "ld": 7341633, "snp": 416473, "plaid": 123599},
        "total": 32529578 - 730152,
    },
    "1992": {
        "seats": {"con": 336, "lab": 271, "ld": 20, "snp": 3, "plaid": 4},
        "votes": {"con": 14093007 - 44608, "lab": 11560484, "ld": 5999606, "snp": 629564, "plaid": 154947},
        "total": 33614074 - 785093,
    },
    "1997": {
        "seats": {"con": 165, "lab": 418 + 1, "ld": 46, "snp": 6, "plaid": 4, "other": 1},  # lab plus the Speaker
        "votes": {"con": 9600943 - 9858, "lab": 13518167, "ld": 5242947, "snp": 621550, "plaid": 161030},
        "total": 31286284 - 790762,
    },
    "2001": {
        "seats": {"con": 166, "lab": 412 + 1, "ld": 52, "snp": 5, "plaid": 4, "other": 1},
        "votes": {"con": 8357615 - 2422, "lab": 10724953, "ld": 4814321, "snp": 464314, "plaid": 195893},
        "total": 26367383 - 810374,
    },
    "2005": {
        "seats": {"con": 198, "lab": 355 + 1, "ld": 62, "snp": 6, "plaid": 3, "other": 3},
        "votes": {"con": 8784915 - 2718, "lab": 9552376, "ld": 5985454, "snp": 412267, "plaid": 174838},
        "total": 27148510 - 717602,
    },
}
# Notional seat totals quoted on the 1997 and 2005 Wikipedia pages (GB parties).
NOTIONAL_SEATS = {
    "1992n": {"con": 343, "lab": 273, "ld": 18, "snp+plaid+other": 7},
    "2001n": {"con": 165, "lab": 403, "ld": 51, "snp": 4, "plaid+other": 5},
}
# Which published election each file entry is compared with.
COMPARE = {"1983": "1983", "1987": "1987", "1987r": "1987", "1992": "1992", "1992n": "1992", "1997": "1997", "2001n": "2001", "2005": "2005"}


def totals(seats):
    tot = collections.Counter()
    win = collections.Counter()
    reg = collections.Counter()
    for s in seats.values():
        for k in KEYS:
            tot[k] += s["votes"][k]
        win[s["winner"]] += 1
        reg[s["region"]] += 1
    return tot, win, reg


def shares(v):
    t = sum(v.values())
    return {k: 100 * v[k] / t for k in KEYS}


def main():
    doc = json.load(open(sys.argv[1], encoding="utf-8"))
    el = doc["elections"]
    regions = sorted({s["region"] for e in el.values() for s in e["seats"].values()})
    assert len(regions) == 11, regions

    print("=== elections against published GB results ===")
    for key, e in el.items():
        seats = dict(e["seats"])
        extra = doc.get("dropped", {}).get(key, {})
        full = {**seats, **extra}
        tot, win, _ = totals(full)
        pub = PUBLISHED[COMPARE[key]]
        gb = sum(tot.values())
        note = f" (+{len(extra)} dropped seats added back for this comparison)" if extra else ""
        print(f"\n{key}: {len(seats)} seats in file{note}; notional={e['notional']}")
        for s in seats.values():
            assert set(s["votes"]) == set(KEYS) and s["winner"] in KEYS
            assert s["winner"] == max(KEYS, key=lambda k: s["votes"][k]), s
        print(f"  GB valid votes: file {gb:,}  published {pub['total']:,}  diff {gb - pub['total']:+,}")
        for k in KEYS:
            pv = pub["votes"].get(k)
            ps = pub["seats"].get(k, 0)
            if e["notional"]:
                seat_txt = f"seats {win[k]:>3}"
            else:
                seat_txt = f"seats {win[k]:>3} (published {ps:>3}){'' if win[k] == ps else '  <-- DIFFERS'}"
            if pv is None:
                print(f"  {k:<6} {100 * tot[k] / gb:5.2f}%  votes {tot[k]:>10,}  {seat_txt}")
            else:
                print(
                    f"  {k:<6} {100 * tot[k] / gb:5.2f}% (published {100 * pv / pub['total']:5.2f}%)  "
                    f"votes {tot[k]:>10,} (published {pv:>10,}, diff {tot[k] - pv:+,})  {seat_txt}"
                )
        if key in NOTIONAL_SEATS:
            got = {}
            for label in NOTIONAL_SEATS[key]:
                got[label] = sum(win[p] for p in label.split("+"))
            print(f"  notional seats: file {got}  published {NOTIONAL_SEATS[key]}  {'OK' if got == NOTIONAL_SEATS[key] else 'DIFFERS'}")
        sp = [s["name"] for s in seats.values() if s.get("speaker")]
        if sp:
            print(f"  Speaker seat (votes under former party): {sp}")

    print("\n=== seats per region ===")
    print(" " * 26 + "".join(f"{k:>7}" for k in el))
    for r in regions:
        print(f"{r:<26}" + "".join(f"{sum(1 for s in e['seats'].values() if s['region'] == r):>7}" for e in el.values()))
    print(f"{'total':<26}" + "".join(f"{len(e['seats']):>7}" for e in el.values()))

    print("\n=== pairs ===")
    for p in doc["pairs"]:
        b, t = el[p["base"]]["seats"], el[p["target"]]["seats"]
        same = set(b) == set(t)
        names = sum(1 for sid in b if b[sid]["name"].lower() != t[sid]["name"].lower())
        regs = sum(1 for sid in b if b[sid]["region"] != t[sid]["region"])
        print(f"\n{p['label']}: base {len(b)}, target {len(t)}, ids identical: {same}, name mismatches {names}, region mismatches {regs}")
        # Odd seats: a share change far from the region's median change, a big
        # change in votes cast, or a main party absent in one of the two.
        change = {}
        for sid in b:
            sb, st = shares(b[sid]["votes"]), shares(t[sid]["votes"])
            change[sid] = {k: st[k] - sb[k] for k in KEYS}
        med = {}
        for r in regions:
            ids = [sid for sid in b if b[sid]["region"] == r]
            med[r] = {k: statistics.median(change[sid][k] for sid in ids) for k in KEYS}
        odd = []
        for sid in b:
            r = b[sid]["region"]
            resid = {k: change[sid][k] - med[r][k] for k in KEYS}
            worst = max(KEYS, key=lambda k: abs(resid[k]))
            ratio = sum(t[sid]["votes"].values()) / sum(b[sid]["votes"].values())
            missing = [f"{k} absent in {y}" for y, e in ((p["base"], b), (p["target"], t)) for k in ("con", "lab", "ld") if e[sid]["votes"][k] == 0]
            if abs(resid[worst]) > 15 or not 0.75 < ratio < 1.25 or missing:
                odd.append((abs(resid[worst]), b[sid]["name"], f"{worst} {resid[worst]:+.1f} vs region median", f"votes x{ratio:.2f}", "; ".join(missing)))
        odd.sort(reverse=True)
        print(f"  odd seats ({len(odd)}):")
        for o in odd:
            print(f"    {o[1]:<40} {o[2]:<34} {o[3]:<12} {o[4]}")


if __name__ == "__main__":
    main()
