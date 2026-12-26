"""Holyrood: does the falling-parties-proportional rule help? Three election pairs given the
actual Scotland-wide votes (constituency and list), full AMS seat count, plus an end-to-end
run on the stored polls for 2026. Read-only; scratch analysis."""
import sqlite3, collections, datetime as dt, numpy as np
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
PN = dict(con.execute("select id, name from parties"))
def short(pid): return {8: "SNP", 1: "Lab", 4: "Con", 5: "LD", 6: "Grn", 2: "Ref", 15: "Oth"}.get(pid, (PN.get(pid) or str(pid))[:5])
def load(gen_id, list_id):
    map_id = con.execute("select map_id from elections where id=?", (gen_id,)).fetchone()[0]
    seats = con.execute("select id, seat_name, region_id from seats where map_id=? order by id", (map_id,)).fetchall()
    cons = [s for s in seats if " List " not in s[1]]; lists = [s for s in seats if " List " in s[1]]
    regs = sorted({s[2] for s in seats})
    def rows(eid): return [(s, 15 if p == 7 else p, v or 0, e) for s, p, v, e in con.execute("select seat_id, party_id, vote_total, elected from votes where election_id=? and party_id is not null", (eid,))]
    return dict(cons=cons, lists=lists, regs=regs, gen=rows(gen_id), lst=rows(list_id))
def arrays(b, t):
    parties = sorted({p for d in (b, t) for k in ("gen", "lst") for _, p, _, _ in d[k]})
    pi = {p: i for i, p in enumerate(parties)}; K = len(parties); regs = b["regs"]
    def mat(d):
        ci = {s[0]: i for i, s in enumerate(d["cons"])}; v = np.zeros((len(ci), K)); win = np.full(len(ci), -1)
        for s, p, x, e in d["gen"]:
            if s in ci:
                v[ci[s], pi[p]] += x
                if e: win[ci[s]] = pi[p]
        first = {}
        for s in d["lists"]: first.setdefault(s[2], s[0])
        lv = np.zeros((len(regs), K)); lw = np.zeros((len(regs), K), dtype=int); lid = {s[0]: regs.index(s[2]) for s in d["lists"]}
        for s, p, x, e in d["lst"]:
            if s in lid:
                if first[regs[lid[s]]] == s: lv[lid[s], pi[p]] += x
                if e: lw[lid[s], pi[p]] += 1
        creg = np.array([regs.index(s[2]) for s in d["cons"]])
        return v, win, lv, lw, creg
    return parties, mat(b), mat(t)
def share(v): 
    t = v.sum(axis=-1, keepdims=True); return 100 * v / np.where(t > 0, t, 1)
def apply(p0, d, p0a, lam_fall):
    lam = np.where((d < 0) & (p0a > 0), lam_fall, 0.0); ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    x = np.maximum(0, p0 + (1 - lam) * d + lam * d * ratio); t = x.sum(axis=1, keepdims=True)
    return 100 * x / np.where(t > 0, t, 1)
def dhondt(votes, start, n=7):
    won = start.copy().astype(float); out = np.zeros(len(votes), dtype=int)
    for _ in range(n):
        k = int(np.argmax(votes / (won + 1))); won[k] += 1; out[k] += 1
    return out
def project(parties, B, dc, dl, lam):
    v, win, lv, lw, creg = B; K = len(parties); R = lv.shape[0]
    p0 = share(v); nat = share(v.sum(axis=0)); x = apply(p0, np.tile(dc, (len(p0), 1)), np.tile(nat, (len(p0), 1)), lam)
    cw = np.zeros((R, K), dtype=int); np.add.at(cw, (creg, x.argmax(axis=1)), 1)
    l0 = share(lv); lnat = share(lv.sum(axis=0)); lx = apply(l0, np.tile(dl, (R, 1)), np.tile(lnat, (R, 1)), lam)
    tot = cw.sum(axis=0).copy()
    for r in range(R): tot += dhondt(lx[r] * lv[r].sum() / 100, cw[r])
    return tot, cw.sum(axis=0)
def actual(T, K):
    v, win, lv, lw, creg = T
    return np.bincount(win[win >= 0], minlength=K) + lw.sum(axis=0), np.bincount(win[win >= 0], minlength=K)
PAIRS = [("2011→2016", (4503, 100004), (100001, 4515)), ("2016→2021", (100001, 4515), (100002, 4516)), ("2021n→2026", (100003, 4517), (100015, 101288))]
tot = collections.defaultdict(list); keep = {}
for label, b, t in PAIRS:
    parties, B, T = arrays(load(*b), load(*t)); K = len(parties); keep[label] = (parties, B, T)
    dc = share(T[0].sum(axis=0)) - share(B[0].sum(axis=0)); dl = share(T[2].sum(axis=0)) - share(B[2].sum(axis=0))
    act, actc = actual(T, K); top = [k for k in np.argsort(-act) if act[k] > 0][:6]
    print(f"\n{label}: constituency swing " + ", ".join(f"{short(parties[k])} {dc[k]:+.1f}" for k in top) + " | list swing " + ", ".join(f"{short(parties[k])} {dl[k]:+.1f}" for k in top))
    print(f"   {'result':<26}" + "".join(f"{short(parties[k]):>5}" for k in top) + "   all 129 / 73 constituencies misallocated\n   " + " " * 26 + "".join(f"{act[k]:>5}" for k in top))
    for name, lam in (("flat (today)", 0.0), ("falling parties 0.6", 0.6), ("falling parties 1.0", 1.0)):
        pred, predc = project(parties, B, dc, dl, lam); n = int(np.abs(pred - act).sum() // 2); nc = int(np.abs(predc - actc).sum() // 2)
        tot[name].append((n, nc)); print(f"   {name:<26}" + "".join(f"{pred[k]:>5}" for k in top) + f"   {n:>3} / {nc}")
print("\nTotals over three pairs (all seats / constituencies): " + "; ".join(f"{k}: {sum(a for a, _ in v)} / {sum(c for _, c in v)}" for k, v in tot.items()))

# end to end, 2026, from the stored polls
parties, B, T = keep["2021n→2026"]; K = len(parties); act, actc = actual(T, K); top = [k for k in np.argsort(-act) if act[k] > 0][:6]
ident = dict(con.execute("select id, identifier from pollsters"))
def avg(as_of, suffix_list, half=28.0, window=365):
    num = collections.defaultdict(float); dens = collections.defaultdict(float); n = 0
    for pid, ps, end in con.execute("select id, pollster_id, fieldwork_end from polls where map_id=12 and fieldwork_end<=?", (as_of.isoformat(),)):
        is_list = (ident.get(ps) or "").endswith("_holyrood_list")
        if is_list != suffix_list: continue
        age = (as_of - dt.date.fromisoformat(end)).days
        if age > window: continue
        w = 0.5 ** (age / half); rows = con.execute("select party_id, percentage from poll_rows where poll_id=? and region_id is null", (pid,)).fetchall()
        if not rows: continue
        n += 1
        for p, pct in rows:
            if pct is None: continue
            num[15 if p == 7 else p] += w * pct; dens[15 if p == 7 else p] += w
    return {p: v / dens[p] for p, v in num.items()}, n
as_of = dt.date(2026, 5, 6); ca, nc_ = avg(as_of, False); la, nl_ = avg(as_of, True)
def swing(a, base_v):
    b = share(base_v.sum(axis=0)); d = np.zeros(K)
    for p, v in a.items():
        if p in parties: d[parties.index(p)] = v - b[parties.index(p)]
    return d
dc, dl = swing(ca, B[0]), swing(la, B[2])
tc = share(T[0].sum(axis=0)); tl = share(T[2].sum(axis=0))
print(f"\nEnd to end, 2026: {nc_} constituency and {nl_} list polls in the year to {as_of}")
print("   poll average minus result, constituency: " + ", ".join(f"{short(parties[k])} {ca.get(parties[k], 0) - tc[k]:+.1f}" for k in top) + " | list: " + ", ".join(f"{short(parties[k])} {la.get(parties[k], 0) - tl[k]:+.1f}" for k in top))
print(f"   {'result':<26}" + "".join(f"{short(parties[k]):>5}" for k in top) + "\n   " + " " * 26 + "".join(f"{act[k]:>5}" for k in top))
for name, lam in (("flat (today)", 0.0), ("falling parties 0.6", 0.6), ("falling parties 1.0", 1.0)):
    pred, predc = project(parties, B, dc, dl, lam)
    print(f"   {name:<26}" + "".join(f"{pred[k]:>5}" for k in top) + f"   {int(np.abs(pred - act).sum() // 2):>3} / {int(np.abs(predc - actc).sum() // 2)}")
