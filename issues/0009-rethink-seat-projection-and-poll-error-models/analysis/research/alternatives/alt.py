"""Standalone leave-one-election-out test of alternative vote-to-seat rules.
Reads two JSON files read-only; writes nothing. Given the ACTUAL regional votes."""
import json, sys
import numpy as np
FIX = "/home/philiph/workspace/principalfish.github.io/.claude/worktrees/hopeful-hofstadter-a3a35d/data/tests/fixtures/westminster_backtest/pairs.json"
EXT = "/home/philiph/dbs/westminster-backtest/historical-pairs.json"
PK = ["con", "lab", "ld", "snp", "plaid", "green", "ukip", "reform", "other"]
OTH = PK.index("other")
ORDER = ["1983→1987", "1987r→1992", "1992n→1997", "1997→2001", "2001n→2005", "2005n→2010", "2010→2015", "2015→2017", "2017→2019", "2019n→2024"]
LAND = {"1992n→1997", "2019n→2024"}

class Pair: pass
def load():
    out = {}
    for path in (FIX, EXT):
        d = json.load(open(path))
        for p in d["pairs"]:
            b, t = d["elections"][p["base"]]["seats"], d["elections"][p["target"]]["seats"]
            names = sorted(b.keys() & t.keys())
            regs = sorted({b[n]["region"] for n in names})
            P = Pair(); P.label = p["label"]; P.regs = regs
            P.reg = np.array([regs.index(b[n]["region"]) for n in names])
            P.v0 = np.array([[b[n]["votes"].get(k, 0) for k in PK] for n in names], float)
            P.v1 = np.array([[t[n]["votes"].get(k, 0) for k in PK] for n in names], float)
            P.win = np.array([PK.index(t[n]["winner"]) for n in names])
            P.win0 = np.array([PK.index(b[n]["winner"]) for n in names])
            P.p0 = 100 * P.v0 / P.v0.sum(1, keepdims=True); P.p1 = 100 * P.v1 / P.v1.sum(1, keepdims=True)
            R = len(regs)
            a0 = np.array([P.v0[P.reg == r].sum(0) for r in range(R)]); a1 = np.array([P.v1[P.reg == r].sum(0) for r in range(R)])
            P.A0 = 100 * a0 / a0.sum(1, keepdims=True); P.A1 = 100 * a1 / a1.sum(1, keepdims=True)
            P.D = (P.A1 - P.A0)[P.reg]; P.P0 = P.A0[P.reg]; P.P1 = P.A1[P.reg]
            P.w = P.v0.sum(1)
            out[P.label] = P
    return [out[l] for l in ORDER]

def norm(x):
    x = np.maximum(x, 0.0); return 100 * x / x.sum(1, keepdims=True)
def applies(P):
    a = P.P0 > 0; a[:, OTH] = False; return a
def frac_rule(P, lo=0.10, hi=0.40):
    a = applies(P); falls = a & (P.D < 0)
    fall = np.where(falls, np.minimum(-P.D / np.where(falls, P.P0, 1), 1), 0)
    return np.clip((fall - lo) / (hi - lo), 0, 1)
def prop_dev(P):
    a = applies(P); return np.where(a, P.D * (P.p0 / np.where(a, P.P0, 1) - 1), 0.0)
def flat(P): return norm(P.p0 + P.D)
def current(P): return norm(P.p0 + P.D + frac_rule(P) * prop_dev(P))
def transfer(P):
    """Transition style: fallers lose in proportion; each seat's freed votes go to the risers in proportion to regional gains."""
    a = P.P0 > 0; fallm = (P.D < 0) & a
    loss = np.where(fallm, P.p0 * (-P.D) / np.where(a, P.P0, 1), 0.0)
    loss = np.minimum(loss, P.p0)
    gain = np.where(P.D > 0, P.D, 0.0); gs = gain.sum(1, keepdims=True)
    # fallers with no regional baseline (cannot be proportional) fall flat
    flatfall = np.where((P.D < 0) & ~a, P.D, 0.0)
    pool = loss.sum(1, keepdims=True)
    return norm(P.p0 - loss + flatfall + np.where(gs > 0, pool * gain / np.where(gs > 0, gs, 1), 0))
def logit(P, iters=200):
    """Multiplicative (log-ratio) swing: every party scaled by a regional factor, seat renormalised; factors fitted so regional shares match."""
    x = np.zeros_like(P.p0)
    for r in range(len(P.regs)):
        m = P.reg == r; p0 = P.p0[m].copy(); w = P.w[m][:, None]; tgt = P.A1[r]
        # a party with regional target >0 but zero seat base gets a small floor so it can grow
        new = (tgt > 0) & (P.A0[r] < 0.5 * tgt) ; 
        base = p0.copy()
        for k in np.where(new)[0]: base[:, k] = np.maximum(base[:, k], 0.25 * tgt[k])
        f = np.ones(len(PK))
        for _ in range(iters):
            y = base * f; y = 100 * y / y.sum(1, keepdims=True)
            cur = (y * w).sum(0) / w.sum()
            f *= np.where(cur > 0, tgt / np.where(cur > 0, cur, 1), 1.0)
        x[m] = y
    return x

def feats(P):
    """Seat-party features for the deviation from flat swing; all known before the election plus the regional swings."""
    a = applies(P); pd = prop_dev(P)
    fr = frac_rule(P, 0.0, 1.0)   # raw fall fraction
    holder = np.zeros_like(P.p0); holder[np.arange(len(P.win0)), P.win0] = 1
    rank = (-P.p0).argsort(1).argsort(1)
    second = (rank == 1).astype(float); third = (rank >= 2).astype(float) * (P.p0 > 0)
    hD = P.D[np.arange(len(P.win0)), P.win0][:, None]          # regional swing of the seat's holder
    hfall = np.minimum(hD, 0.0)
    tr = transfer(P) - flat(P)
    riser = (P.D > 0) & a
    F = [pd * (P.D < 0),                       # proportional term, fallers
         pd * (P.D < 0) * fr,                  # ... growing with size of fall
         pd * (P.D > 0),                       # proportional term, risers
         np.where(a, tr, 0) * riser,           # transfer term for risers (gain more where fallers were strong)
         holder * a,                           # holder bonus
         holder * a * P.D,                     # holder x own swing
         second * a * hfall,                   # challenger gains when holder falls
         third * a * hfall,                    # third party squeezed/boosted when holder falls
         third * a * P.D,                      # third-placed party x own swing
         second * a]
    return np.stack(F, -1), a
FN = ["prop_fall", "prop_fall*frac", "prop_rise", "transfer_rise", "holder", "holder*D", "second*holderfall", "third*holderfall", "third*D", "second"]
def fit(train, cols, ridge=1.0):
    X, y, w = [], [], []
    for P in train:
        F, a = feats(P); F = F[..., cols]
        yy = (P.p1 - P.p0) - P.D
        ok = a & ((P.p0 > 0) | (P.p1 > 0))
        X.append(F[ok]); y.append(yy[ok]); w.append(np.full(ok.sum(), 1.0 / ok.sum()))  # each election equal weight
    X = np.concatenate(X); y = np.concatenate(y); w = np.concatenate(w)[:, None]
    sd = X.std(0) + 1e-9; Xs = X / sd
    beta = np.linalg.solve((Xs * w).T @ Xs + ridge * 1e-3 * np.eye(Xs.shape[1]), (Xs * w).T @ y) / sd
    return beta
def learned(P, beta, cols):
    F, a = feats(P)
    return norm(P.p0 + P.D + np.where(a, F[..., cols] @ beta, 0.0))

def seats(P, x): return np.bincount(x.argmax(1), minlength=len(PK))
def net(P, x): return int(np.abs(seats(P, x) - np.bincount(P.win, minlength=len(PK))).sum() // 2)
def wrong(P, x): return int((x.argmax(1) != P.win).sum())
def rmse(P, x):
    m = (P.p0 > 0) | (P.p1 > 0); m[:, OTH] = False
    return float(np.sqrt(((x - P.p1)[m] ** 2).mean()))
def expected_net(P, x, sd, sims=400, seed=3):
    rng = np.random.default_rng(seed); K = len(PK); tot = np.zeros(K)
    for _ in range(sims):
        y = x + rng.standard_normal(x.shape) * sd * (x > 0)
        tot += np.bincount(y.argmax(1), minlength=K)
    return float(np.abs(tot / sims - np.bincount(P.win, minlength=K)).sum() / 2)

def row(name, vals, fmt="{:>6}"):
    ls = sum(v for v, P in zip(vals, PAIRS) if P.label in LAND); t = sum(vals)
    f2 = fmt.replace("6", "7")
    print(f"{name:<34}" + "".join(fmt.format(v) for v in vals) + f2.format(t) + f2.format(ls) + f2.format(t - ls))

if __name__ == "__main__":
    PAIRS = load()
    hdr = f"{'':<34}" + "".join(f"{P.label[-4:]:>6}" for P in PAIRS) + "  total  97+24 other8"
    SETS = {"all10": list(range(10)), "prop only": [0, 1, 2], "prop+transfer": [0, 1, 2, 3], "prop+holder": [0, 1, 2, 4, 5], "prop+tactical": [0, 1, 2, 6, 7, 8, 9], "all but transfer": [0, 1, 2, 4, 5, 6, 7, 8, 9]}
    models = {"flat regional": [flat(P) for P in PAIRS], "current rule (10%-40%)": [current(P) for P in PAIRS],
              "transfer (transition)": [transfer(P) for P in PAIRS], "multiplicative/logit": [logit(P) for P in PAIRS]}
    betas = {}
    for sname, cols in SETS.items():
        xs = []
        for i, P in enumerate(PAIRS):
            b = fit([Q for j, Q in enumerate(PAIRS) if j != i], cols); xs.append(learned(P, b, cols)); betas[(sname, P.label)] = b
        models[f"LOO regression: {sname}"] = xs
        b = fit(PAIRS, cols); models[f"in-sample regression: {sname}"] = [learned(P, b, cols) for P in PAIRS]; betas[(sname, "ALL")] = b
    models["avg(current, transfer)"] = [(a + b) / 2 for a, b in zip(models["current rule (10%-40%)"], models["transfer (transition)"])]
    models["avg(current, LOO all10)"] = [(a + b) / 2 for a, b in zip(models["current rule (10%-40%)"], models["LOO regression: all10"])]
    models["avg(current, transfer, LOO all10)"] = [(a + b + c) / 3 for a, b, c in zip(models["current rule (10%-40%)"], models["transfer (transition)"], models["LOO regression: all10"])]
    for title, fn, fmt in (("NET SEATS MISALLOCATED (seat count = leader in each seat)", net, "{:>6}"), ("SEATS CALLED WRONG (individual seats)", wrong, "{:>6}"), ("SEAT SHARE RMSE, points", rmse, "{:>6.2f}")):
        print("\n" + title); print(hdr)
        for name, xs in models.items(): row(name, [fn(P, x) for P, x in zip(PAIRS, xs)], fmt)
    print("\nNET MISALLOCATED when seats are counted as summed win chances (seat noise SD 4.9)"); print(hdr)
    for name in ("flat regional", "current rule (10%-40%)", "transfer (transition)", "LOO regression: all10", "avg(current, transfer)"):
        row(name, [expected_net(P, x, 4.9) for P, x in zip(PAIRS, models[name])], "{:>6.0f}")
    print("\nCoefficients, all10 set, by held-out election (stability check)")
    print(f"{'':<12}" + "".join(f"{n[:16]:>18}" for n in FN))
    for P in PAIRS + [None]:
        l = P.label if P else "ALL"; print(f"{l:<12}" + "".join(f"{v:>18.3f}" for v in betas[("all10", l)]))
