"""Do a poll's regional crossbreaks add back up to its own headline? Read-only.
For each poll with both, GB share implied by its crossbreaks (regions weighted by 2024 votes)
minus its own national headline, by party."""
import sqlite3, collections, numpy as np
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
PART = {1: "Lab", 4: "Con", 2: "Ref", 5: "LD", 6: "Grn"}
reg = {i: n for i, n in con.execute("select id,name from regions where map_id=2")}
w = {rid: v for rid, v in con.execute("select s.region_id, sum(v.vote_total) from votes v join seats s on s.id=v.seat_id where v.election_id=1 group by 1")}
gb = [r for r in reg if reg[r] != "Northern Ireland"]
rows = collections.defaultdict(dict)
for poll_id, rid, pid, pct in con.execute("select r.poll_id, r.region_id, r.party_id, r.percentage from poll_rows r join polls p on p.id=r.poll_id where p.map_id=2 and p.fieldwork_end>='2025-01-01'"):
    rows[poll_id][(rid, pid)] = rows[poll_id].get((rid, pid), 0) + pct
meta = {i: (n, e) for i, n, e in con.execute("select p.id, ps.name, p.fieldwork_end from polls p join pollsters ps on ps.id=p.pollster_id where p.map_id=2")}
diff = collections.defaultdict(lambda: collections.defaultdict(list))
for poll_id, r in rows.items():
    have = [x for x in gb if any(k[0] == x for k in r) and sum(v for k, v in r.items() if k[0] == x) > 0]
    if len(have) < 11: continue
    for k in PART:
        if (None, k) not in r: continue
        implied = sum(w[x] * r.get((x, k), 0) for x in gb) / sum(w[x] for x in gb)
        diff[meta[poll_id][0]][k].append(implied - r[(None, k)]); diff["ALL"][k].append(implied - r[(None, k)])
print("Crossbreak-implied GB share minus the same poll's headline (points): mean (SD)")
print(f"{'pollster':<20}{'polls':>6}" + "".join(f"{v:>14}" for v in PART.values()))
for n, d in sorted(diff.items(), key=lambda x: -len(x[1][1])):
    if len(d[1]) < 4: continue
    print(f"{n:<20}{len(d[1]):>6}" + "".join(f"{np.mean(d[k]):>+7.2f} ({np.std(d[k]):.1f})" for k in PART))
