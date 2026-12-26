"""How much signal is in the polls' regional crossbreaks? Read-only scratch analysis.
dev(poll, region, party) = (regional share - regional 2024 share) - (national share - national 2024 share)."""
import sqlite3, collections, itertools
import numpy as np
from ukdata import load_pair, area_shares, NAMES, NI

con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
PARTIES = [1, 4, 2, 5, 6]
reg = {i: n for i, n in con.execute("select id,name from regions where map_id=2")}
# 2024 baseline by region / GB
base_reg = collections.defaultdict(dict); tot_reg = collections.Counter(); nat = collections.Counter(); tot = 0
for rid, pid, v in con.execute("select s.region_id, v.party_id, sum(v.vote_total) from votes v join seats s on s.id=v.seat_id where v.election_id=1 group by 1,2"):
    pid = 15 if pid == 7 else pid
    base_reg[rid][pid] = base_reg[rid].get(pid, 0) + v; tot_reg[rid] += v
    nat[pid] += v; tot += v          # UK-wide denominator, as the model uses
base_nat = {p: 100 * v / tot for p, v in nat.items()}
base_r = {r: {p: 100 * v / tot_reg[r] for p, v in d.items()} for r, d in base_reg.items()}

polls = con.execute("select p.id, p.fieldwork_end, ps.name from polls p join pollsters ps on ps.id=p.pollster_id where p.map_id=2 and p.fieldwork_end>='2025-01-01'").fetchall()
macro = {(pid, rid) for pid, rid in con.execute("select poll_id, region_id from poll_bases where split_from_macro=1 and region_id is not null")}
regn = {(pid, rid): n for pid, rid, n in con.execute("select poll_id, region_id, coalesce(unweighted_n, weighted_n) from poll_bases where region_id is not null")}
rows = collections.defaultdict(dict)
for poll_id, rid, pid, pct in con.execute("select poll_id, region_id, party_id, percentage from poll_rows"):
    pid = 15 if pid == 7 else pid
    rows[poll_id][(rid, pid)] = rows[poll_id].get((rid, pid), 0) + pct

recs = []  # (quarter, pollster, region, party, dev, is_macro, n)
for poll_id, end, pollster in polls:
    r = rows.get(poll_id, {})
    regions_here = {rid for (rid, _), _ in r.items() if rid is not None}
    for rid in regions_here:
        if reg.get(rid) == NI: continue
        if sum(v for (rr, _), v in r.items() if rr == rid) <= 0: continue
        for k in PARTIES:
            if (None, k) not in r or (rid, k) not in r: continue
            dev = (r[(rid, k)] - base_r[rid].get(k, 0)) - (r[(None, k)] - base_nat[k])
            q = end[:4] + "Q" + str((int(end[5:7]) - 1) // 3 + 1)
            recs.append((q, pollster, rid, k, dev, (poll_id, rid) in macro, regn.get((poll_id, rid))))
print("records", len(recs), " direct", sum(1 for r in recs if not r[5]), " macro-split", sum(1 for r in recs if r[5]))

def cellmeans(sel):
    acc = collections.defaultdict(list)
    for q, ps, rid, k, dev, m, n in recs:
        if sel(q, ps, rid, k, m): acc[(q, rid, k)].append(dev)
    return {c: (np.mean(v), len(v), np.std(v, ddof=1) if len(v) > 1 else np.nan) for c, v in acc.items()}

# 1. per-poll scatter of a single crossbreak deviation, direct regions only
d_direct = np.array([r[4] for r in recs if not r[5]])
print(f"\n1. One poll's regional deviation from national swing (direct regions): SD {d_direct.std():.2f} pts, mean n {np.mean([r[6] for r in recs if not r[5] and r[6]]):.0f}")
for k in PARTIES:
    x = np.array([r[4] for r in recs if not r[5] and r[3] == k])
    print(f"   {NAMES[k]:<4} SD {x.std():.2f}")

# 2. within-cell (same quarter, region, party) scatter vs between-cell spread of means: direct only
cm = cellmeans(lambda q, ps, rid, k, m: not m)
within = np.nanmean([s ** 2 for _, n, s in cm.values() if n >= 5])
means = np.array([m for m, n, s in cm.values() if n >= 5]); ns = np.array([n for m, n, s in cm.values() if n >= 5])
print(f"\n2. Direct regions, cells with >=5 polls: {len(means)} cells; within-cell poll SD {np.sqrt(within):.2f}; "
      f"SD of cell means {means.std():.2f}; expected noise SD of a cell mean {np.sqrt(np.mean(within / ns)):.2f}; "
      f"implied true-signal SD {np.sqrt(max(0, means.var() - np.mean(within / ns))):.2f}")

# 3. agreement between pollster groups in the same quarter (all rows incl. macro)
groups = {"A": {"Find Out Now", "Survation", "BMG Research", "Lord Ashcroft Polls", "Focaldata"}, "B": {"YouGov", "More in Common", "Opinium", "Ipsos"}}
ca = cellmeans(lambda q, ps, rid, k, m: ps in groups["A"]); cb = cellmeans(lambda q, ps, rid, k, m: ps in groups["B"])
common = [c for c in ca if c in cb and ca[c][1] >= 3 and cb[c][1] >= 3]
xa = np.array([ca[c][0] for c in common]); xb = np.array([cb[c][0] for c in common])
print(f"\n3. Pollster group A vs B, same quarter/region/party: {len(common)} cells, correlation {np.corrcoef(xa, xb)[0,1]:.2f}")
for k in PARTIES:
    cc = [c for c in common if c[2] == k]
    print(f"   {NAMES[k]:<4} r={np.corrcoef([ca[c][0] for c in cc], [cb[c][0] for c in cc])[0,1]:.2f} (n={len(cc)})")
for rname in ("Scotland", "Wales", "London"):
    cc = [c for c in common if reg[c[1]] == rname]
    print(f"   {rname:<9} only: r={np.corrcoef([ca[c][0] for c in cc], [cb[c][0] for c in cc])[0,1]:.2f} (n={len(cc)})")
cc = [c for c in common if reg[c[1]] not in ("Scotland", "Wales", "London")]
print(f"   English regions outside London: r={np.corrcoef([ca[c][0] for c in cc], [cb[c][0] for c in cc])[0,1]:.2f} (n={len(cc)})")

# 4. persistence quarter to quarter (all pollsters)
call = cellmeans(lambda q, ps, rid, k, m: True)
qs = sorted({c[0] for c in call})
pairs = [(call[(q1, r, k)][0], call[(q2, r, k)][0]) for q1, q2 in zip(qs, qs[1:]) for (qq, r, k) in call if qq == q1 and (q2, r, k) in call and call[(q1, r, k)][1] >= 5 and call[(q2, r, k)][1] >= 5]
pa = np.array(pairs); print(f"\n4. Quarter-to-quarter persistence of cell means: r={np.corrcoef(pa[:,0], pa[:,1])[0,1]:.2f} over {len(pa)} cells")

# 5. latest quarter table: mean deviation by region and party
lastq = qs[-1]
print(f"\n5. Mean regional deviation from national swing, {lastq} (points; polls per cell in brackets)")
print(f"{'region':<26}" + "".join(f"{NAMES[k]:>12}" for k in PARTIES))
for rid in sorted(reg, key=lambda r: reg[r]):
    if reg[rid] == NI: continue
    print(f"{reg[rid]:<26}" + "".join(f"{call[(lastq, rid, k)][0]:>+7.1f} ({call[(lastq, rid, k)][1]:>2})" if (lastq, rid, k) in call else f"{'':>12}" for k in PARTIES))

# 6. What real regional deviations looked like at past elections
print("\n6. Actual regional swing minus GB swing at past elections (points): SD across the 11 GB regions")
for label, b, t, alias in [("2010→2015", 2, 3, None), ("2015→2017", 3, 4, None), ("2017→2019", 4, 5, None), ("2019n→2024", 2522, 1, {14: 2})]:
    base, target = load_pair(b, t, alias)
    g = base.region; ng = len(base.region_names)
    sw = area_shares(target, g, ng) - area_shares(base, g, ng)
    gb = base.gb_mask(); one = np.where(gb, 0, 1)
    swn = (area_shares(target, one, 2) - area_shares(base, one, 2))[0]
    keep = [i for i, n in enumerate(base.region_names) if n != NI]
    eng = [i for i in keep if base.region_names[i] not in ("Scotland", "Wales")]
    out = []
    for pid in (1, 4, 5):
        k = base.parties.index(pid)
        out.append(f"{NAMES[pid]} all {np.std(sw[keep, k] - swn[k]):.1f} / English regions {np.std(sw[eng, k] - sw[eng, k].mean()):.1f}")
    print(f"   {label}: " + "; ".join(out))
