"""End-to-end ranges: real campaign polls -> regional swings -> simulated seats with national,
regional and seat errors (approximating the engine's scales), for 2017, 2019, 2024.
Compares today's swing-type treatment with a party-specific one. Scratch only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import e2e
from e2e import CFG, load_polls, regional_swing
from ukdata import load_pair, area_shares, NAMES, NI
rng = np.random.default_rng(3)
SIMS = 500
def scale(p):
    q = np.clip(p, 0.5, 99.5) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)

def sim(year, mode, half_life=15, window=60, sig_nat=2.94, sig_reg=1.5, sig_seat=4.9):
    c = CFG[year]; base, target = load_pair(c["base"], c["target"], c["alias"]); m = base.gb_mask()
    pid_of = dict(conservative=4, labour=1, libdems=5, ukip=c["ukip"], green=6, snp=8, plaidcymru=3, other=15)
    sw, _, _ = regional_swing(base, load_polls(year), c["day"], half_life, window, False, pid_of)
    g = base.region; ng = len(base.region_names); K = len(base.parties)
    ba = area_shares(base, g, ng); p0 = base.shares; p0a = ba[g]
    for pid in (8, 3):
        if pid in base.parties:
            k = base.parties.index(pid); sw[:, k] = np.where(ba[:, k] > 0, sw[:, k], 0)
    one = np.where(m, 0, 1); bn = area_shares(base, one, 2)[0]
    wt = np.zeros(ng); np.add.at(wt, g[m], base.turnout[m]); wt /= wt.sum()
    pn = bn + (wt[:, None] * sw).sum(axis=0)                     # polled GB shares
    sn = sig_nat * scale(pn) * (pn > 0.5); pr = ba + sw; sr = sig_reg * scale(pr) * (ba > 0)
    ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    out = np.zeros((SIMS, K), dtype=int)
    for s in range(SIMS):
        en = rng.standard_normal(K) * sn; en -= sn ** 2 / (sn ** 2).sum() * en.sum()
        er = rng.standard_normal((ng, K)) * sr; er -= sr ** 2 / np.maximum((sr ** 2).sum(axis=1, keepdims=True), 1e-9) * er.sum(axis=1, keepdims=True)
        d = (sw + en[None, :] * (ba > 0) + er)[g]
        if mode == "today": lam = np.full(d.shape, rng.normal(0, 0.38))
        elif mode == "flat-fixed": lam = np.zeros(d.shape)
        else:
            lf = np.clip(rng.normal(mode[0], mode[1], K), -0.2, 1.4); lg = rng.normal(0.0, 0.25, K)
            lam = np.where(d < 0, lf[None, :], lg[None, :])
        lam = np.where(p0a > 0, lam, 0.0)
        x0 = np.maximum(0, p0 + (1 - lam) * d + lam * d * ratio); x0 = 100 * x0 / np.maximum(x0.sum(axis=1, keepdims=True), 1e-9)
        e = rng.standard_normal(p0.shape) * sig_seat * scale(x0) * (x0 > 0); e -= (x0 / 100) * e.sum(axis=1, keepdims=True)
        x = np.maximum(0, x0 + e)
        out[s] = np.bincount(x.argmax(axis=1)[m], minlength=K)
    actual = np.bincount(target.winner[m], minlength=K)
    top = [k for k in np.argsort(-actual) if base.parties[k] != 15][:5]
    lo, med, hi = np.percentile(out, [5, 50, 95], axis=0)
    cells = [(NAMES.get(base.parties[k], base.parties[k]), int(actual[k]), int(lo[k]), int(med[k]), int(hi[k])) for k in top]
    return cells

MODES = {"today (flat centre, shared swing type)": "today", "fallers 0.5±0.4 proportional": (0.5, 0.4), "fallers 0.8±0.4 proportional": (0.8, 0.4)}
for settings, hl, win in (("today's poll average (60-day window, 15-day half-life)", 15, 60), ("faster campaign average (21 days, 4-day half-life)", 4, 21)):
    print(f"\n##### {settings}: result [5%, median, 95%]; * = outside the 90% range")
    for name, mode in MODES.items():
        inside = 0; n = 0; lines = []
        for y in (2017, 2019, 2024):
            cells = sim(y, mode, hl, win)
            ok = [lo <= a <= hi for _, a, lo, _, hi in cells]; inside += sum(ok); n += len(ok)
            lines.append(f"   {y}: " + "  ".join(f"{p} {a} [{lo},{md},{hi}]{'' if o else '*'}" for (p, a, lo, md, hi), o in zip(cells, ok)))
        print(f"{name}: {inside}/{n} inside"); print("\n".join(lines))
