"""End-to-end backtest: the site's own campaign polls (regional breakdowns, from the repo's git
history) -> regional swings -> seats, for 2017, 2019 and 2024. Scratch analysis only.
Variants separate (a) the poll level error from (b) the regional pattern and (c) the swing rule."""
import ast, csv, datetime as dt, io, contextlib, re, sys
import numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import bt1
from bt1 import proj
from ukdata import load_pair, area_shares, NAMES, NI

RKEY = {"northeastengland": "North East England", "northwestengland": "North West England", "yorkshireandthehumber": "Yorkshire and The Humber",
        "eastmidlands": "East Midlands", "westmidlands": "West Midlands", "eastofengland": "East of England", "london": "London",
        "southeastengland": "South East England", "southwestengland": "South West England", "scotland": "Scotland", "wales": "Wales", "northernireland": NI}
COLS = ["conservative", "labour", "libdems", "ukip", "green", "snp", "plaidcymru", "other"]
DEDICATED = {"yougovscotland", "survationscotland", "panelbasescotland", "yougovwales", "yougovlondon", "yougovregional", "lucidtalk"}
CFG = {2017: dict(day=dt.date(2017, 6, 8), base=3, target=4, alias=None, sep=",", ukip=14),
       2019: dict(day=dt.date(2019, 12, 12), base=4, target=5, alias=None, sep=",", ukip=14),
       2024: dict(day=dt.date(2024, 7, 4), base=2522, target=1, alias={14: 2}, sep="\t", ukip=2)}

def load_polls(year):
    c = CFG[year]
    src = open(f"oldsite/polling_regions_{year}.py.txt").read()
    regmap = ast.literal_eval(src[src.index("{"): src.rindex("}") + 1])
    polls = {}
    for row in csv.DictReader(open(f"oldsite/polls_{year}.csv"), delimiter=c["sep"]):
        try: date = dt.date(int(row["year"]), int(row["month"]), int(row["day"]))
        except (ValueError, TypeError): continue
        p = polls.setdefault(row["code"], dict(company=row["company"], date=date, areas={}))
        p["areas"][row["region"]] = {k: float(row[k] or 0) for k in COLS + ["total"]}
    out = []
    for code, p in polls.items():
        co, a = p["company"], p["areas"]
        if co in ("me",) or code == "1001" or co not in regmap: continue
        try:
            if co == "icm":
                for k in COLS + ["total"]:
                    a["North"][k] -= a["Scotland"][k]; a["Midlands"][k] -= a["Wales"][k]
            if co == "mori":
                for k in COLS + ["total"]:
                    if year == 2024: a["Wales"][k] = a["South"][k] + a["Midlands"][k] + a["North"][k] + a["London"][k] - a["England"][k]
                    else: a["Wales"][k] = a["South"][k] + a["Midlands"][k] + a["North"][k] - a["England"][k]
                    a["Midlands"][k] -= a["Wales"][k]
                    if year != 2024: a["South"][k] -= a["London"][k]
                del a["England"]
        except KeyError:
            continue
        areas = {}
        for area, v in a.items():
            if area not in regmap[co]: continue
            s = sum(max(v[k], 0) for k in COLS)
            if s <= 0: continue
            areas[area] = ({k: 100 * max(v[k], 0) / s for k in COLS}, [RKEY[r] for r in regmap[co][area]])
        if areas: out.append(dict(company=co, date=p["date"], areas=areas))
    return out

def regional_swing(base, polls, day, half_life, window, use_dedicated, pid_of):
    names = base.region_names; ng = len(names); K = len(base.parties)
    votes_r = np.zeros((ng, K)); np.add.at(votes_r, base.region, base.votes)
    num = np.zeros((ng, K)); den = np.zeros(ng); used = 0; comps = {}
    for p in polls:
        age = (day - p["date"]).days
        if age < 0 or age > window: continue
        ded = p["company"] in DEDICATED
        if p["company"] == "general" or (ded and not use_dedicated): continue
        w = 0.5 ** (age / half_life) * (4.0 if ded else 1.0)
        used += 1; comps[p["company"]] = comps.get(p["company"], 0) + 1
        for area, (sh, regs) in p["areas"].items():
            idx = [names.index(r) for r in regs if r in names and r != NI]
            if not idx: continue
            tot = votes_r[idx].sum(axis=0); base_sh = 100 * tot / tot.sum()
            sw = np.zeros(K)
            for col, pid in pid_of.items():
                if pid in base.parties: sw[base.parties.index(pid)] += sh[col]
            sw -= base_sh
            for i in idx: num[i] += w * sw; den[i] += w
    return np.divide(num, den[:, None], out=np.zeros_like(num), where=den[:, None] > 0), used, comps

def run(year, half_life, window, use_dedicated, verbose=True):
    c = CFG[year]; base, target = load_pair(c["base"], c["target"], c["alias"]); m = base.gb_mask()
    pid_of = dict(conservative=4, labour=1, libdems=5, ukip=c["ukip"], green=6, snp=8, plaidcymru=3, other=15)
    polls = load_polls(year)
    sw, used, comps = regional_swing(base, polls, c["day"], half_life, window, use_dedicated, pid_of)
    g = base.region; ng = len(base.region_names); K = len(base.parties)
    ba = area_shares(base, g, ng); ta = area_shares(target, g, ng)
    one = np.where(m, 0, 1); bn, tn = area_shares(base, one, 2)[0], area_shares(target, one, 2)[0]
    wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m]); wt /= wt.sum()
    gb_sw = (wt[:, None] * sw).sum(axis=0)                       # GB swing implied by the polls
    lvl_err = gb_sw - (tn - bn)                                   # poll error on the GB level
    true_sw = ta - ba
    for pid in (8, 3):                                            # nationalists: no swing outside their nation
        if pid in base.parties:
            k = base.parties.index(pid); sw[:, k] = np.where(ba[:, k] > 0, sw[:, k], 0)
    variants = {
        "polls, regional (the model)": sw,
        "polls, GB swing only": np.where(ba > 0, gb_sw[None, :], 0) + 0 * sw,
        "true GB level, polls' regional pattern": sw - lvl_err[None, :] * (ba > 0),
        "true regional votes": true_sw,
    }
    for pid in (8, 3):
        if pid in base.parties:
            k = base.parties.index(pid); nat = [i for i, n in enumerate(base.region_names) if ba[i, k] > 0]
            variants["polls, GB swing only"][:, k] = 0
            for i in nat: variants["polls, GB swing only"][i, k] = sw[i, k]
    actual = np.bincount(target.winner[m], minlength=K)
    top = [k for k in np.argsort(-actual) if base.parties[k] != 15][:6]
    res = {}
    if verbose:
        print(f"\n=== {year}: {used} polls in the last {window} days (half-life {half_life}d, dedicated nation polls {'on' if use_dedicated else 'off'}); pollsters {comps}")
        print("   poll-implied GB share minus result: " + "  ".join(f"{NAMES.get(base.parties[k], base.parties[k])} {lvl_err[k]:+.1f}" for k in top if abs(lvl_err[k]) > 0.05))
        pat = (sw - gb_sw[None, :]) ; tpat = (true_sw - (tn - bn)[None, :])
        keep = [i for i, n in enumerate(base.region_names) if n != NI]
        for pid in (1, 4, 5):
            k = base.parties.index(pid); r = np.corrcoef(pat[keep, k], tpat[keep, k])[0, 1]
            print(f"   regional pattern of the swing, polls vs result, {NAMES[pid]}: correlation {r:+.2f}, RMS error {np.sqrt(((pat - tpat)[keep, k] ** 2).mean()):.1f} pts (true spread {tpat[keep, k].std():.1f})")
        print(f"   {'':<40}{'rule':<22}" + "".join(f"{NAMES.get(base.parties[k], base.parties[k]):>6}" for k in top) + "   net")
        print(f"   {'RESULT':<62}" + "".join(f"{actual[k]:>6}" for k in top))
    for vn, s in variants.items():
        d = s[g]; p0a = ba[g]
        for rn, lam in (("flat", 0.0), ("fallers proportional", None)):
            x = proj(base, d, p0a, np.where(d < 0, 1.0, 0.0) if lam is None else lam)
            pred = np.bincount(x.argmax(axis=1)[m], minlength=K); net = int(np.abs(pred - actual).sum() // 2)
            res[(vn, rn)] = net
            if verbose: print(f"   {vn:<40}{rn:<22}" + "".join(f"{pred[k]:>6}" for k in top) + f"{net:>6}")
    return res

if __name__ == "__main__":
    tot = {}
    for y in (2017, 2019, 2024):
        r = run(y, 15, 60, False)
        for k, v in r.items(): tot.setdefault(k, []).append(v)
    print("\nNet seats misallocated, [2017, 2019, 2024] and total (today's settings: 60-day window, 15-day half-life)")
    for k, v in tot.items(): print(f"   {k[0]:<40}{k[1]:<22}{v}  {sum(v)}")
    for hl, win, ded, label in ((4, 21, False, "campaign settings: 21-day window, 4-day half-life"), (4, 21, True, "campaign settings + dedicated Scotland/Wales/London polls")):
        tot = {}
        for y in (2017, 2019, 2024):
            r = run(y, hl, win, ded, verbose=False)
            for k, v in r.items(): tot.setdefault(k, []).append(v)
        print(f"\n{label}")
        for k, v in tot.items(): print(f"   {k[0]:<40}{k[1]:<22}{v}  {sum(v)}")
