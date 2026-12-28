"""(1) Nested leave-one-out: the feature set is itself chosen without the held-out election.
(2) Expected error when the national poll level is wrong by a random amount."""
import copy, numpy as np, alt
from alt import *
PAIRS = load(); alt.PAIRS = PAIRS
SETS = {"all10": list(range(10)), "prop only": [0, 1, 2], "prop+transfer": [0, 1, 2, 3], "prop+holder": [0, 1, 2, 4, 5], "prop+tactical": [0, 1, 2, 6, 7, 8, 9], "all but transfer": [0, 1, 2, 4, 5, 6, 7, 8, 9]}
hdr = f"{'':<34}" + "".join(f"{P.label[-4:]:>6}" for P in PAIRS) + "  total  97+24 other8"
res, picks = [], []
for i, P in enumerate(PAIRS):
    tr = [Q for j, Q in enumerate(PAIRS) if j != i]; best = None
    for s, cols in SETS.items():
        sc = sum(net(Q, learned(Q, fit([R for R in tr if R is not Q], cols), cols)) for Q in tr)
        if best is None or sc < best[0]: best = (sc, s)
    cols = SETS[best[1]]; res.append(net(P, learned(P, fit(tr, cols), cols))); picks.append(best[1])
print("NESTED LOO (feature set chosen on the other nine)"); print(hdr); row("nested LOO regression", res); print("picked:", picks)

def perturb(P, e):
    Q = copy.copy(Q0 := P); Q.D = P.D + e[None, :] * (P.P0 > 0); return Q
def scale(p):
    q = np.clip(p, 0.5, 99.5) / 100; return np.sqrt(q * (1 - q)) / np.sqrt(0.21)
SIMS = 150
cols = SETS["prop+tactical"]
out = {"flat regional": [], "current rule (10%-40%)": [], "transfer (transition)": [], "LOO regression: prop+tactical": [], "LOO regression: all10": []}
for i, P in enumerate(PAIRS):
    tn = 100 * P.v1.sum(0) / P.v1.sum(); sig = 2.94 * scale(tn) * (tn > 0.5)
    rng = np.random.default_rng(17); e = rng.standard_normal((SIMS, len(PK))) * sig
    e -= (sig ** 2 / (sig ** 2).sum())[None, :] * e.sum(1, keepdims=True)
    tr = [Q for j, Q in enumerate(PAIRS) if j != i]; b1 = fit(tr, cols); b2 = fit(tr, SETS["all10"])
    acc = {k: 0.0 for k in out}
    for s in range(SIMS):
        Q = perturb(P, e[s])
        acc["flat regional"] += net(P, flat(Q)); acc["current rule (10%-40%)"] += net(P, current(Q)); acc["transfer (transition)"] += net(P, transfer(Q))
        acc["LOO regression: prop+tactical"] += net(P, learned(Q, b1, cols)); acc["LOO regression: all10"] += net(P, learned(Q, b2, SETS["all10"]))
    for k in out: out[k].append(acc[k] / SIMS)
print("\nEXPECTED NET MISALLOCATED with a random national poll error (SD 2.94 at 30%)"); print(hdr)
for k, v in out.items(): row(k, v, "{:>6.0f}")
