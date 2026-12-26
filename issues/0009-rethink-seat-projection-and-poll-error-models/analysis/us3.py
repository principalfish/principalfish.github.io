"""US backtests from stored results: how far does 'last result + uniform swing' get, and do
presidential lean or incumbency add anything? Read-only scratch analysis."""
import sqlite3, numpy as np, re
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
D, R = 20, 21
def load(eid):
    out = {}
    for name, pid, v, el, cand in con.execute("SELECT s.seat_name, v.party_id, v.vote_total, v.elected, v.candidate_name FROM votes v JOIN seats s ON s.id=v.seat_id WHERE v.election_id=?", (eid,)):
        d = out.setdefault(name, {"D": 0.0, "R": 0.0, "T": 0.0, "win": None, "wname": None})
        v = v or 0
        if pid == D: d["D"] += v
        if pid == R: d["R"] += v
        d["T"] += v
        if el: d["win"] = pid; d["wname"] = cand
        d.setdefault("names", {})[pid] = cand
    return out
def two(d): return 100 * (d["D"] - d["R"]) / (d["D"] + d["R"]) if d["D"] > 0 and d["R"] > 0 and (d["D"] + d["R"]) > 0.8 * d["T"] else None
def norm(n): return re.sub(r"[^a-z]", "", (n or "").lower().split(",")[0].split()[-1]) if n else ""

print("HOUSE: uniform swing given the TRUE mean swing, seats contested by both parties at both elections")
for label, b, t in (("2018→2020", 106320, 106323), ("2022→2024", 101101, 101102)):
    B, T = load(b), load(t)
    rows = [(s, two(B[s]), two(T[s]), B[s], T[s]) for s in B if s in T and two(B[s]) is not None and two(T[s]) is not None]
    x = np.array([r[1] for r in rows]); y = np.array([r[2] for r in rows]); sw = y - x; res = sw - sw.mean()
    wrong = int(np.sum(np.sign(x + sw.mean()) != np.sign(y)))
    # incumbency: did the previous winner (surname match) stand again?
    inc = np.array([1 if norm(r[3]["wname"]) and norm(r[3]["wname"]) in {norm(n) for n in r[4].get("names", {}).values()} else 0 for r in rows])
    held_d = np.array([1 if r[3]["win"] == D else -1 for r in rows])
    # swing toward the party that held the seat: retiring incumbents should cost that party
    toward_holder = res * held_d
    slope = np.polyfit(x, sw, 1)[0]
    print(f"  {label}: n={len(rows)} mean swing {sw.mean():+.2f}; residual SD {res.std():.2f}, median abs {np.median(np.abs(res)):.2f}; wrong winners {wrong}; "
          f"swing slope vs prior margin {slope:+.3f}; incumbent stood again in {inc.mean():.0%}; "
          f"residual toward holder: incumbent {toward_holder[inc==1].mean():+.2f}, open seat {toward_holder[inc==0].mean():+.2f}")

print("\nSENATE: predicting each state's two-party margin")
pres = {2020: load(100036), 2024: load(100024), 2016: load(100035)}
natp = {y: 100 * (sum(d["D"] for d in e.values()) - sum(d["R"] for d in e.values())) / sum(d["D"] + d["R"] for d in e.values()) for y, e in pres.items()}
for label, b, t, py in (("2018→2024", 106321, 100025, 2020), ("2020→2026", 100037, 106328, 2024)):
    B, T, P = load(b), load(t), pres[py]
    rows = [(s, two(B[s]), two(T[s]), two(P[s]) if s in P else None) for s in T if s in B and two(B[s]) is not None and two(T[s]) is not None]
    rows = [r for r in rows if r[3] is not None]
    prev = np.array([r[1] for r in rows]); act = np.array([r[2] for r in rows]); lean = np.array([r[3] for r in rows]) - natp[py]
    def fit(pred):  # best-case: free intercept (the true national environment)
        e = act - pred; e = e - e.mean(); return e.std(), int(np.sum(np.sign(pred + (act - pred).mean()) != np.sign(act)))
    for name, pred in (("previous Senate result + uniform swing", prev), ("presidential lean + national environment", lean), ("50/50 blend", (prev + lean) / 2)):
        sd, wrong = fit(pred)
        print(f"  {label} n={len(rows)}: {name:<42} residual SD {sd:5.2f}  wrong winners {wrong}")
    A = np.c_[prev, lean, np.ones(len(rows))]; coef = np.linalg.lstsq(A, act, rcond=None)[0]
    print(f"      least-squares weights: previous Senate {coef[0]:.2f}, presidential lean {coef[1]:.2f}")

print("\nPRESIDENT: state two-party margin from the previous election + uniform national swing (50 states + DC)")
ids = [r for r in con.execute("SELECT id, year FROM elections WHERE type='us_presidential' ORDER BY year")]
prevE = None
for eid, yr in ids:
    E = load(eid)
    if prevE is not None:
        rows = [(two(prevE[s]), two(E[s])) for s in E if s in prevE and "CD" not in s and two(prevE[s]) is not None and two(E[s]) is not None]
        a = np.array(rows); sw = a[:, 1] - a[:, 0]; res = sw - sw.mean()
        wrong = int(np.sum(np.sign(a[:, 0] + sw.mean()) != np.sign(a[:, 1])))
        print(f"  {yr}: n={len(rows)} residual SD {res.std():5.2f}  median abs {np.median(np.abs(res)):4.2f}  wrong winners {wrong}")
    prevE = E
