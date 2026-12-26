"""Rebuild the model's regional swings from the stored polls (read-only), check they reproduce
the stored central seat totals, then apply other swing rules to the same poll inputs."""
import sqlite3, math, collections, datetime as dt, sys
import numpy as np
from ukdata import load_pair, area_shares, NAMES, NI

con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
base, _ = load_pair(1, 1)
P = base.parties; K = len(P)
reg_id = {n: i for i, n in con.execute("select id,name from regions where map_id=2")}
rid_to_idx = {reg_id[n]: i for i, n in enumerate(base.region_names)}
ni = base.region_names.index(NI)
ashcroft = {i for (i,) in con.execute("select id from pollsters where identifier='lord_ashcroft'")}
allrows = collections.defaultdict(dict)
for poll_id, rid, pid, pct in con.execute("select r.poll_id, r.region_id, r.party_id, r.percentage from poll_rows r join polls p on p.id=r.poll_id where p.map_id=2"):
    pid = 15 if pid == 7 else pid
    allrows[poll_id][(rid, pid)] = allrows[poll_id].get((rid, pid), 0.0) + pct
polls = con.execute("select id, pollster_id, fieldwork_end from polls where map_id=2").fetchall()

def averages(as_of, window=60, half=15.0):
    ws = collections.defaultdict(float); tw = collections.defaultdict(float)
    for poll_id, ps, end in polls:
        e = dt.date.fromisoformat(end); days = (as_of - e).days
        if days < 0 or days > window: continue
        w = math.exp(-math.log(2) * days / half)
        r = {k: v for k, v in allrows.get(poll_id, {}).items() if k[0] is None or reg_id.get(NI) != k[0]}
        tots = collections.defaultdict(float)
        for (rid, _), v in r.items(): tots[rid] += v
        r = {k: v for k, v in r.items() if k[0] is None or tots[k[0]] > 0}
        if ps in ashcroft: r = {k: v / tots[k[0]] * 100 for k, v in r.items() if tots[k[0]] > 0}
        for k, v in r.items(): ws[k] += v * w; tw[k] += w
    return {k: ws[k] / tw[k] for k in ws}

g = base.region; ng = len(base.region_names)
b_reg = area_shares(base, g, ng)
b_nat = 100 * base.votes.sum(axis=0) / base.votes.sum()     # UK-wide, as the model
with_base = b_reg.max(axis=0) > 0

def swings(avg):
    d = np.zeros((ng, K)); src = np.zeros((ng, K), dtype=int)
    for ri, rname in enumerate(base.region_names):
        if rname == NI: continue
        for k, pid in enumerate(P):
            applicable = b_reg[ri, k] > 0 or not with_base[k]
            if not applicable: continue
            key = (reg_id[rname], pid)
            if key in avg: d[ri, k] = avg[key] - b_reg[ri, k]; src[ri, k] = 2
            elif (None, pid) in avg: d[ri, k] = avg[(None, pid)] - b_nat[k]; src[ri, k] = 1
    return d, src

def project(d, lam_loss=0.0, lam_gain=0.0, min_base=1.0):
    p0 = base.shares; dd = d[g]; p0a = b_reg[g]
    lam = np.where(dd < 0, lam_loss, lam_gain)
    lam = np.where(p0a >= min_base, lam, 0.0)
    oth = P.index(15); lam[:, oth] = 0.0
    ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    x = np.maximum(0, p0 + (1 - lam) * dd + lam * dd * ratio)
    tot = x.sum(axis=1, keepdims=True)
    return np.where(tot > 0, 100 * x / np.where(tot > 0, tot, 1), p0)

def seats(x):
    return np.bincount(x.argmax(axis=1), minlength=K)

def natshare(x):
    return (x * base.turnout[:, None]).sum(axis=0) / base.turnout.sum()

show = [P.index(p) for p in (1, 4, 2, 5, 6, 8, 3)]
for d_s in sys.argv[1:] or ["2026-12-22"]:
    as_of = dt.date.fromisoformat(d_s)
    avg = averages(as_of); d, src = swings(avg)
    stored = dict(con.execute("select v.party_id, sum(v.elected) from votes v join elections e on e.id=v.election_id where e.type='model_uns' and e.election_date=? group by 1", (d_s,)))
    print(f"\n=== {d_s} ===  national poll average: " + ", ".join(f"{NAMES[P[k]]} {avg.get((None, P[k]), float('nan')):.1f}" for k in show[:5]))
    print(f"{'rule':<34}" + "".join(f"{NAMES[P[k]]:>6}" for k in show) + "   implied GB vote: Lab/Con/Ref/LD/Grn")
    print(f"{'stored central (model)':<34}" + "".join(f"{stored.get(P[k], 0):>6}" for k in show))
    for name, kw in (("additive (rebuild of model)", {}), ("losers 0.5 proportional", {"lam_loss": 0.5}), ("losers fully proportional", {"lam_loss": 1.0}),
                     ("losers 1.0, gainers 0.2", {"lam_loss": 1.0, "lam_gain": 0.2})):
        x = project(d, **kw); s = seats(x); n = natshare(x)
        print(f"{name:<34}" + "".join(f"{s[k]:>6}" for k in show) + "   " + "/".join(f"{n[k]:.1f}" for k in show[:5]))
    # national-only swing (no crossbreaks), nationalists by their nation's crossbreak
    d2 = d.copy()
    for k, pid in enumerate(P):
        if pid in (8, 3) or (None, pid) not in avg: continue
        for ri, rname in enumerate(base.region_names):
            if rname != NI and (b_reg[ri, k] > 0 or not with_base[k]): d2[ri, k] = avg[(None, pid)] - b_nat[k]
    for name, kw in (("national swing, additive", {}), ("national swing, losers proportional", {"lam_loss": 1.0})):
        x = project(d2, **kw); s = seats(x); n = natshare(x)
        print(f"{name:<34}" + "".join(f"{s[k]:>6}" for k in show) + "   " + "/".join(f"{n[k]:.1f}" for k in show[:5]))
