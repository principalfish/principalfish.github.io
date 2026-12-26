"""Pollster house effects in the Westminster national toplines, last 12 months. Read-only.
House effect = pollster's share minus the average of the OTHER pollsters' polls within +-14 days."""
import sqlite3, collections, datetime as dt, numpy as np
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
PART = {1: "Lab", 4: "Con", 2: "Ref", 5: "LD", 6: "Grn"}
polls = con.execute("select p.id, ps.name, p.fieldwork_end from polls p join pollsters ps on ps.id=p.pollster_id where p.map_id=2 and p.fieldwork_end>='2025-12-22'").fetchall()
sh = collections.defaultdict(dict)
for pid, party, pct in con.execute("select poll_id, party_id, percentage from poll_rows where region_id is null"):
    sh[pid][party] = pct
P = [(i, n, dt.date.fromisoformat(e)) for i, n, e in polls if 1 in sh[i]]
eff = collections.defaultdict(lambda: collections.defaultdict(list))
for i, n, e in P:
    others = [j for j, m, f in P if m != n and abs((f - e).days) <= 14]
    if len(others) < 4: continue
    for k in PART:
        if k in sh[i]:
            eff[n][k].append(sh[i][k] - np.mean([sh[j][k] for j in others if k in sh[j]]))
print(f"{'pollster':<22}{'polls':>6}" + "".join(f"{v:>8}" for v in PART.values()) + "   Ref-Lab")
for n, d in sorted(eff.items(), key=lambda x: -len(x[1][1])):
    c = len(d[1])
    if c < 3: continue
    print(f"{n:<22}{c:>6}" + "".join(f"{np.mean(d[k]):>+8.1f}" for k in PART) + f"   {np.mean(d[2]) - np.mean(d[1]):>+6.1f}")
# share of the model's weight by pollster on the latest run date
import math
as_of = dt.date(2026, 12, 22); w = collections.Counter()
for i, n, e in P:
    days = (as_of - e).days
    if 0 <= days <= 60: w[n] += math.exp(-math.log(2) * days / 15)
tot = sum(w.values())
print("\nShare of the poll-average weight on 2026-12-22:", ", ".join(f"{n} {100*v/tot:.0f}%" for n, v in w.most_common()))
print("Kish effective number of polls:", round(tot ** 2 / sum(math.exp(-math.log(2) * (as_of - e).days / 15) ** 2 for i, n, e in P if 0 <= (as_of - e).days <= 60), 1))
