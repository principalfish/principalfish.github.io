"""2026 Senate: how good were the state polls, and how good was each ingredient? Read-only."""
import sqlite3, collections, datetime as dt, numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from us1 import load, D, R
con = sqlite3.connect("file:/home/philiph/dbs/elections.db?mode=ro", uri=True)
act = load(106328); model = load(104623); prev = load(100037); pres = load(100024)
def m2(d):  # two-party margin
    dv, rv = d["votes"].get(D, 0), d["votes"].get(R, 0)
    return 100 * (dv - rv) / (dv + rv) if dv > 0 and rv > 0 else None
tracked = {}
try:
    for seat, mu, mode in con.execute("select s.seat_name, t.matchup, t.mode from tracked_matchups t join seats s on s.id=t.seat_id where s.map_id=23"):
        tracked[seat] = (mu, mode)
except sqlite3.OperationalError as e:
    print("tracked_matchups columns:", [r[1] for r in con.execute("pragma table_info(tracked_matchups)")])
polls = collections.defaultdict(list)
for pid, seat, mu, end, n in con.execute("select p.id, s.seat_name, p.matchup, p.fieldwork_end, p.sample_size from polls p join seats s on s.id=p.seat_id where p.map_id=23 and p.fieldwork_end>='2026-10-01' and p.fieldwork_end<='2026-11-03'"):
    sh = dict(con.execute("select party_id, sum(percentage) from poll_rows where poll_id=? group by party_id", (pid,)))
    if D in sh and R in sh and sh[D] + sh[R] > 0:
        polls[(seat, mu)].append((end, 100 * (sh[D] - sh[R]) / (sh[D] + sh[R]), sh[D] - sh[R]))
rows = []
for seat in act:
    a = m2(act[seat])
    if a is None: continue
    cands = {k: v for k, v in polls.items() if k[0] == seat}
    if not cands: continue
    key = (seat, tracked[seat][0]) if seat in tracked and (seat, tracked[seat][0]) in cands else max(cands, key=lambda k: len(cands[k]))
    v = cands[key]
    rows.append((seat, len(v), np.mean([x[1] for x in v]), a, m2(model[seat]), m2(prev[seat]) if seat in prev else None, m2(pres[seat]) if seat in pres else None))
print(f"2026 Senate races with polls in October–November (tracked or most-polled pairing): {len(rows)}")
err = np.array([r[2] - r[3] for r in rows]); n = np.array([r[1] for r in rows])
print(f"  poll average minus result, two-party margin: mean {err.mean():+.2f}, SD {err.std():.2f}, RMSE {np.sqrt((err**2).mean()):.2f}, median abs {np.median(np.abs(err)):.2f}")
big = n >= 4
print(f"  races with 4+ polls (n={big.sum()}): mean {err[big].mean():+.2f}, SD {err[big].std():.2f}, RMSE {np.sqrt((err[big]**2).mean()):.2f}")
me = np.array([r[4] - r[3] for r in rows]); print(f"  model's final run in the same races: mean {me.mean():+.2f}, RMSE {np.sqrt((me**2).mean()):.2f}")
wrongp = sum(np.sign(r[2]) != np.sign(r[3]) for r in rows); wrongm = sum(np.sign(r[4]) != np.sign(r[3]) for r in rows)
print(f"  wrong winners: polls alone {wrongp}, model {wrongm}")
for r in sorted(rows, key=lambda r: abs(r[3]))[:16]:
    print(f"    {r[0]:<15} polls n={r[1]:>2} avg {r[2]:+6.1f}  result {r[3]:+6.1f}  model {r[4]:+6.1f}")
