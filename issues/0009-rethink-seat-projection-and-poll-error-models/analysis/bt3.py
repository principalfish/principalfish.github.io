"""Given actual regional votes: is the single central projection or the mean over seat-level
noise closer to the real seat totals? Also the effect of noisy regional inputs. Scratch only."""
import numpy as np
from ukdata import NAMES
from bt1 import PAIRS, build, proj, load_pair
rng = np.random.default_rng(7)

def scale(p):
    q = np.clip(p, 0, 100) / 100
    return np.sqrt(q * (1 - q)) / np.sqrt(0.21)

def noisy_mean(base, d, p0a, lam, sigma_seat, sims=300):
    """Mean seats over seat-level noise, centred across parties in proportion to share."""
    x0 = proj(base, d, p0a, lam)
    p0 = base.shares
    ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    le = np.where(p0a > 0, lam, 0.0)
    raw = p0 + (1 - le) * d + le * d * ratio
    sd = sigma_seat * scale(x0); w = x0 / x0.sum(axis=1, keepdims=True)
    acc = np.zeros(p0.shape[1])
    for _ in range(sims):
        e = rng.standard_normal(p0.shape) * sd
        e -= w * e.sum(axis=1, keepdims=True)
        x = np.maximum(0, raw + e)
        win = x.argmax(axis=1)
        acc += np.bincount(win[mask], minlength=p0.shape[1])
    return acc / sims

tot = {"central": 0, "mean": 0, "central_pl": 0, "mean_pl": 0}
for label, b, t, alias in PAIRS:
    base, target = load_pair(b, t, alias); mask = base.gb_mask()
    actual = np.bincount(target.winner[mask], minlength=len(base.parties))
    d, p0a = build(base, target, "Regions11")
    show = [k for k in range(len(base.parties)) if actual[k] > 0 and base.parties[k] != 15]
    print(f"\n{label}: " + " ".join(f"{NAMES.get(base.parties[k], base.parties[k]):>6}" for k in show) + "   sum|err|/2")
    print(f"{'actual':<34}" + " ".join(f"{actual[k]:>6}" for k in show))
    for name, lam in (("additive", 0.0), ("losers proportional", None)):
        lamv = lam if lam is not None else np.where(d < 0, 1.0, 0.0)
        c = np.bincount(proj(base, d, p0a, lamv).argmax(axis=1)[mask], minlength=len(base.parties))
        m = noisy_mean(base, d, p0a, lamv, 4.9)
        for tag, v, key in ((f"{name}: central", c, "central" if lam == 0.0 else "central_pl"), (f"{name}: mean over seat noise", m, "mean" if lam == 0.0 else "mean_pl")):
            e = np.abs(v - actual).sum() / 2; tot[key] += e
            print(f"{tag:<34}" + " ".join(f"{v[k]:>6.0f}" for k in show) + f"   {e:6.1f}")
print("\nTotal net seats misallocated over four transitions:", {k: round(v, 1) for k, v in tot.items()})

# Cost of noisy regional inputs: add N(0, s^2) error (centred) to each region-party swing
print("\nNoise in regional swings (additive rule, truth + noise, 200 draws): mean net seats misallocated, sum of 4 transitions")
for s in (0.0, 0.75, 1.5, 2.5):
    tot_s = 0.0
    for label, b, t, alias in PAIRS:
        base, target = load_pair(b, t, alias); mask = base.gb_mask()
        actual = np.bincount(target.winner[mask], minlength=len(base.parties))
        d, p0a = build(base, target, "Regions11")
        ng = len(base.region_names); errs = []
        for _ in range(200 if s else 1):
            e = rng.standard_normal((ng, d.shape[1])) * s
            e -= e.mean(axis=1, keepdims=True)
            x = proj(base, d + e[base.region] * (p0a > 0), p0a, 0.0)
            errs.append(np.abs(np.bincount(x.argmax(axis=1)[mask], minlength=len(base.parties)) - actual).sum() / 2)
        tot_s += np.mean(errs)
    print(f"  regional noise SD {s:.2f} pts: {tot_s:6.1f}   (for comparison: nations-only truth 164, GB-only truth 200)")
