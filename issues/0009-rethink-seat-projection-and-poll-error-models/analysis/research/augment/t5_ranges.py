"""Seat-total ranges given the actual votes. Reproduce the engine's 36 of 50 with its two error
sources (independent seat noise, one swing-type draw per party), then add a shared shock per
battleground type: in every seat whose projected top two are (A first, B second), A moves +d and
B moves -d, with one d per type per simulation. SD of d estimated from the OTHER nine elections."""
import sys
from lib import *
pairs = load(); K = len(PARTIES); NS = int(sys.argv[1]) if len(sys.argv) > 1 else 600
REF = np.sqrt(0.3 * 0.7)

def types(x):
    o = np.argsort(-x, 1); return o[:, 0], o[:, 1]

def measure(p, minn=8):
    """Mean half-lead residual per battleground type, weighted list of (type, n, d)."""
    x = project(p); a, b = types(x); res = p.p1 - x; idx = np.arange(len(a)); out = []
    for ta in range(K):
        for tb in range(K):
            m = (a == ta) & (b == tb)
            if m.sum() >= minn: out.append(((ta, tb), int(m.sum()), float((res[idx, a] - res[idx, b])[m].mean() / 2)))
    return out

M = [measure(p) for p in pairs]
print("shared half-lead shock by battleground type (points; + = leader did better than the rule said)")
for p, ms in zip(pairs, M):
    print(" ", p.label, "  ".join(f"{PARTIES[a]}>{PARTIES[b]} n={n} {d:+.1f}" for (a, b), n, d in sorted(ms, key=lambda t: -t[1])[:6]))
def tau(excl):
    v = [(d, n) for i, ms in enumerate(M) if i != excl for _, n, d in ms]
    d = np.array([x[0] for x in v]); n = np.array([x[1] for x in v], float)
    return float(np.sqrt((n * d * d).sum() / n.sum())), float(np.sqrt((d * d).mean()))
print("RMS of the shock, seat-weighted / unweighted, all ten:", tuple(round(t, 2) for t in tau(-1)))

def simulate(p, tau_d, rng, ns=NS, heavy=False):
    x0 = project(p); a, b = types(x0); idx = np.arange(len(a)); out = np.zeros((ns, K), int)
    for s in range(ns):
        z = rng.standard_normal(K)
        x = project(p, frac_noise=z)
        sd = SIG_SEAT * np.sqrt(np.clip(x / 100, 0, 1) * (1 - np.clip(x / 100, 0, 1))) / REF
        x = x + rng.standard_normal(x.shape) * sd
        if tau_d > 0:
            if heavy: d = rng.standard_t(4, (K, K)) * tau_d / np.sqrt(2)
            else: d = rng.standard_normal((K, K)) * tau_d
            x[idx, a] += d[a, b]; x[idx, b] -= d[a, b]
        x = np.maximum(x, 0)
        out[s] = seats(x)
    return out

def cover(variant):
    rng = np.random.default_rng(1); hits = 0; cells = 0; widths = []; detail = []
    for i, p in enumerate(pairs):
        t = {"engine": 0.0, "loo": tau(i)[0], "loo_u": tau(i)[1], "loo_heavy": tau(i)[1], "x1.5": 1.5 * tau(i)[1]}[variant]
        sims = simulate(p, t, rng, heavy=(variant == "loo_heavy"))
        big = [k for k in np.argsort(-p.actual) if k != PI["other"]][:5]
        lo, hi = np.percentile(sims, [5, 95], axis=0)
        h = [(lo[k] <= p.actual[k] <= hi[k]) for k in big]; hits += sum(h); cells += 5
        widths.append(np.mean([hi[k] - lo[k] for k in big[:2]]))
        detail.append(f"{p.label[-4:]}:{sum(h)}")
    return hits, cells, float(np.mean(widths)), " ".join(detail)
for v in ("engine", "loo", "loo_u", "loo_heavy", "x1.5"):
    h, c, w, d = cover(v); print(f"{v:10s} ranges holding {h} of {c}; mean 90% width for the two largest parties {w:.0f} seats;  {d}")
print("LOO tau by held-out election (seat-weighted, unweighted):", [tuple(round(t, 2) for t in tau(i)) for i in range(10)])
