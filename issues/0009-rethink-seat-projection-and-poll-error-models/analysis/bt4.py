"""Swing-rule backtest on the older transitions from the fixture (1997→2001, 2005n→2010)
plus the four database transitions, one summary table. Scratch only."""
import json, numpy as np
from ukdata import Election, load_pair, connect, NAMES, NI
from bt1 import PAIRS, build, proj
import bt1

FX = json.load(open("historical-transitions-v1.json"))
KEY = {"lab": 1, "con": 4, "ld": 5, "green": 6, "snp": 8, "plaid": 3, "ukip": 14, "other": 15, "dup": 9, "alliance": 10, "uup": 11, "sdlp": 12, "sf": 13, "speaker": 15}

def fx_election(year, order=None):
    seats = FX["elections"][year]["seats"]
    codes = order or sorted(seats)
    regs = sorted({s["region"] for s in seats.values()})
    parties = sorted(set(KEY.values()))
    votes = np.zeros((len(codes), len(parties))); win = np.zeros(len(codes), dtype=int)
    for i, c in enumerate(codes):
        s = seats[c]
        for k, v in s["votes"].items(): votes[i, parties.index(KEY[k])] += v
        if s.get("speaker_votes"): votes[i, parties.index(15)] += s["speaker_votes"]
        if s.get("unknown_other"): votes[i, parties.index(15)] += s["unknown_other"]
        win[i] = parties.index(KEY[s["winner"]])
    return Election(codes, [seats[c]["name"] for c in codes], np.array([regs.index(seats[c]["region"]) for c in codes]), regs, parties, votes, win), codes

def db_2010_like(base_e):
    con = connect()
    rows = con.execute("SELECT s.seat_name, r.name, v.party_id, v.vote_total, v.elected FROM votes v JOIN seats s ON s.id=v.seat_id JOIN regions r ON r.id=s.region_id WHERE v.election_id=2").fetchall()
    idx = {(n, base_e.region_names[r]): i for i, (n, r) in enumerate(zip(base_e.seat_names, base_e.region))}
    votes = np.zeros_like(base_e.votes); win = np.full(len(base_e.seat_ids), -1); miss = 0
    for n, rg, p, v, el in rows:
        p = 15 if p == 7 else p
        if (n, rg) not in idx: miss += 1; continue
        i = idx[(n, rg)]; votes[i, base_e.parties.index(p)] += v or 0
        if el: win[i] = base_e.parties.index(p)
    assert miss == 0 and (win >= 0).all(), (miss, (win < 0).sum())
    return Election(base_e.seat_ids, base_e.seat_names, base_e.region, base_e.region_names, base_e.parties, votes, win)

pairs = []
b97, codes = fx_election("1997"); t01, _ = fx_election("2001", codes); pairs.append(("1997→2001", b97, t01))
b05, _ = fx_election("2005n"); pairs.append(("2005n→2010", b05, db_2010_like(b05)))
for label, b, t, alias in PAIRS:
    base, target = load_pair(b, t, alias); pairs.append((label, base, target))

RULES = {"GB additive": ("GB", 0.0, 0.0), "Nations additive": ("Nations3", 0.0, 0.0), "Regions additive (model)": ("Regions11", 0.0, 0.0),
         "GB losers prop.": ("GB", 1.0, 0.0), "Nations losers prop.": ("Nations3", 1.0, 0.0), "Regions losers prop.": ("Regions11", 1.0, 0.0),
         "Regions losers 0.7": ("Regions11", 0.7, 0.0), "Regions all prop.": ("Regions11", 1.0, 1.0)}
res = {r: [] for r in RULES}; wr = {r: [] for r in RULES}
for label, base, target in pairs:
    mask = base.gb_mask(); actual = np.bincount(target.winner[mask], minlength=len(base.parties))
    for r, (g, ll, lg) in RULES.items():
        d, p0a = build(base, target, g)
        x = proj(base, d, p0a, np.where(d < 0, ll, lg))
        pred = np.bincount(x.argmax(axis=1)[mask], minlength=len(base.parties))
        res[r].append(int(np.abs(pred - actual).sum() // 2)); wr[r].append(int((x.argmax(axis=1)[mask] != target.winner[mask]).sum()))
print("Net seats misallocated given the ACTUAL votes for each area (lower is better)")
print(f"{'rule':<28}" + "".join(f"{l:>12}" for l, *_ in pairs) + f"{'total':>8}")
for r in RULES: print(f"{r:<28}" + "".join(f"{v:>12}" for v in res[r]) + f"{sum(res[r]):>8}")
print("\nSeats called for the wrong party")
for r in RULES: print(f"{r:<28}" + "".join(f"{v:>12}" for v in wr[r]) + f"{sum(wr[r]):>8}")
