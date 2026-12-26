"""Score the final 2026 US House and Senate model runs against the stored results. Read-only."""
import sqlite3, numpy as np
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
D, R = 20, 21
REDRAWN = {"AL","CA","FL","LA","NC","OH","TN","TX","UT"}

def load(eid):
    out = {}
    for name, pid, v, el in con.execute(
        "SELECT s.seat_name, v.party_id, v.vote_total, v.elected FROM votes v JOIN seats s ON s.id=v.seat_id WHERE v.election_id=?", (eid,)):
        d = out.setdefault(name, {"votes": {}, "win": None})
        d["votes"][pid] = d["votes"].get(pid, 0) + (v or 0)
        if el: d["win"] = pid
    return out

def margin(d):  # D minus R, share of all votes, points
    t = sum(d["votes"].values())
    return 100 * (d["votes"].get(D, 0) - d["votes"].get(R, 0)) / t if t else None

def summary(tag, e):
    tot = sum(sum(d["votes"].values()) for d in e.values())
    dv = sum(d["votes"].get(D, 0) for d in e.values()); rv = sum(d["votes"].get(R, 0) for d in e.values())
    wins = {}
    for d in e.values(): wins[d["win"]] = wins.get(d["win"], 0) + 1
    print(f"{tag}: seats {len(e)}  D {wins.get(D,0)} R {wins.get(R,0)} other {sum(v for k,v in wins.items() if k not in (D,R))}  national D {100*dv/tot:.2f} R {100*rv/tot:.2f} margin {100*(dv-rv)/tot:+.2f}")

for chamber, model_id, actual_id, base_id in (("HOUSE", 104621, 106327, 101102), ("SENATE", 104623, 106328, None)):
    print(f"\n===== {chamber} =====")
    m, a = load(model_id), load(actual_id)
    summary("model final", m); summary("actual 2026", a)
    if base_id: summary("baseline 2024", load(base_id))
    common = sorted(set(m) & set(a))
    print("seats in both:", len(common), " model-only:", len(set(m)-set(a)), " actual-only:", len(set(a)-set(m)))
    rows = []
    for s in common:
        mm, am = margin(m[s]), margin(a[s])
        both = all(a[s]["votes"].get(p, 0) > 0 for p in (D, R)) and all(m[s]["votes"].get(p, 0) > 0 for p in (D, R))
        rows.append((s, mm, am, m[s]["win"], a[s]["win"], both, s[:2] in REDRAWN))
    for label, sel in (("all common", lambda r: True), ("contested both, not redrawn", lambda r: r[5] and not r[6]), ("contested both, redrawn states", lambda r: r[5] and r[6])):
        rr = [r for r in rows if sel(r)]
        if not rr: continue
        err = np.array([r[1] - r[2] for r in rr])
        wrong = sum(1 for r in rr if r[3] != r[4])
        print(f"  {label:<32} n={len(rr):>3}  mean err (model-actual, D-R margin) {err.mean():+.2f}  RMSE {np.sqrt((err**2).mean()):.2f}  MAE {np.abs(err).mean():.2f}  SD {err.std():.2f}  wrong winner {wrong}")
    if chamber == "SENATE":
        for r in sorted(rows, key=lambda r: abs(r[2])):
            print(f"    {r[0]:<16} model {r[1]:+6.1f} actual {r[2]:+6.1f} err {r[1]-r[2]:+6.1f} {'WRONG' if r[3]!=r[4] else ''}")
    else:
        bad = [r for r in rows if r[3] != r[4]]
        print("  wrong-winner seats:", ", ".join(f"{r[0]}({r[1]:+.0f}→{r[2]:+.0f})" for r in bad))
