"""Would correcting the final polls for their past average miss have helped?
For 1992-2024: true regional votes + the actual final-poll error (PollBase averages in the repo's
uk_final_poll_errors.json) added uniformly to every region, then the current seat rule.
Corrections: subtract the mean error of (a) earlier elections only, (b) all other elections (LOO),
at full and half strength. Only Con/Lab/LD are corrected; remaining parties absorb pro rata."""
import json
from lib import *
d = json.load(open(W + "/models/westminster/uk_final_poll_errors.json"))
E = {}
for e in d["elections"]:
    E[e["year"]] = {k: v["average"] - v["result"] for k, v in e["parties"].items()}
years = [1992, 1997, 2001, 2005, 2010, 2015, 2017, 2019, 2024]
pairs = load()[1:]
MAIN = ["con", "lab", "ld"]
err = np.array([[E[y][p] for p in MAIN] for y in years])
print("final-poll error (poll minus result), Con Lab LD:"); print(np.round(err, 1))
print("mean", np.round(err.mean(0), 2), "sd", np.round(err.std(0, ddof=1), 2), " lead(Con-Lab) err mean %.2f sd %.2f" % ((err[:,0]-err[:,1]).mean(), (err[:,0]-err[:,1]).std(ddof=1)))

def run(pair, e3, full_err=None):
    rt = pair.rt.copy()
    idx = [PI[p] for p in MAIN]
    rest = [k for k in range(len(PARTIES)) if k not in idx]
    for r in range(rt.shape[0]):
        rt[r, idx] += e3
        tot = rt[r, rest].sum()
        if tot > 0: rt[r, rest] *= max(0, (tot - e3.sum())) / tot
    rt = np.maximum(rt, 0)
    return seats(project(pair, rswing=rt - pair.rb))

def variants(i):
    e = err[i]
    prior = err[:i].mean(0) if i >= 2 else np.zeros(3)
    loo = np.delete(err, i, 0).mean(0)
    # lead-only: shift Con up and Lab down by half the mean lead error each
    lead = (np.delete(err, i, 0)[:, 0] - np.delete(err, i, 0)[:, 1]).mean()
    lead_v = np.array([lead / 2, -lead / 2, 0])
    lead_prior = ((err[:i, 0] - err[:i, 1]).mean() if i >= 2 else 0.0); lp = np.array([lead_prior / 2, -lead_prior / 2, 0])
    return {"true votes": e * 0, "polls as they were": e, "minus prior mean": e - prior, "minus half prior mean": e - prior / 2,
            "minus prior lead-only": e - lp, "minus half prior lead-only": e - lp / 2,
            "minus LOO mean": e - loo, "minus half LOO mean": e - loo / 2, "minus LOO lead-only": e - lead_v}
tot = {}; per = {}
for i, (y, p) in enumerate(zip(years, pairs)):
    for name, v in variants(i).items():
        m = misalloc(run(p, v), p.actual); tot[name] = tot.get(name, 0) + m; per.setdefault(name, []).append(m)
        if name not in ("true votes",):
            per.setdefault(name + " |vote err|", []).append(np.abs(v).sum())
print("\nseats misallocated per election", years)
for name in variants(0):
    print(f"  {name:28s} {per[name]}  total {tot[name]}  from 2001: {sum(per[name][2:])}" + ("" if name == "true votes" else f"   mean abs vote error (sum of 3 parties) {np.mean(per[name+' |vote err|']):.2f}, from 2001: {np.mean(per[name+' |vote err|'][2:]):.2f}"))
