"""Swing-form variants given ACTUAL area shares: per-direction lambda and a
proportional-loss transfer (PLT) rule. Scratch analysis only."""
import numpy as np
from ukdata import load_pair, area_shares, NAMES
from bt1 import PAIRS, build, proj, score

def proj_dir(base, d, p0a, lam_loss, lam_gain):
    """Blend with different lambda for falling and rising parties (per area)."""
    lam = np.where(d < 0, lam_loss, lam_gain)
    return proj(base, d, p0a, lam)

def proj_plt(base, d, p0a, gain_mix=0.0):
    """Losers lose proportionally; the votes they free in each seat go to the
    gainers in proportion to the gainers' area-level gains. gain_mix blends the
    gainers' share of freed votes with a flat (additive) gain."""
    p0 = base.shares
    loser = d < 0
    ratio = np.divide(p0a + d, p0a, out=np.ones_like(p0), where=p0a > 0)   # P1/P0
    lost = np.where(loser, p0 * (1 - ratio), 0.0)
    freed = lost.sum(axis=1, keepdims=True)
    gain = np.where(~loser, d, 0.0)
    gsum = gain.sum(axis=1, keepdims=True)
    gshare = np.divide(gain, gsum, out=np.zeros_like(gain), where=gsum > 0)
    x = p0 - lost + (1 - gain_mix) * gshare * freed + gain_mix * gain
    x = np.maximum(0.0, x)
    tot = x.sum(axis=1, keepdims=True)
    return np.where(tot > 0, 100 * x / np.where(tot > 0, tot, 1), p0)

if __name__ == "__main__":
    tot = {}
    for label, b, t, alias in PAIRS:
        base, target = load_pair(b, t, alias)
        mask = base.gb_mask()
        print(f"\n=== {label} ===")
        hdr = None
        for gname in ("GB", "Regions11"):
            d, p0a = build(base, target, gname)
            variants = {
                "additive": proj(base, d, p0a, 0.0),
                "loss0.5/gain0": proj_dir(base, d, p0a, 0.5, 0.0),
                "loss1/gain0": proj_dir(base, d, p0a, 1.0, 0.0),
                "loss1/gain0.3": proj_dir(base, d, p0a, 1.0, 0.3),
                "PLT": proj_plt(base, d, p0a, 0.0),
                "PLT mix0.5": proj_plt(base, d, p0a, 0.5),
            }
            for name, x in variants.items():
                actual, pred, wrong, rmse = score(base, target, x, mask)
                show = [k for k in range(len(base.parties)) if actual[k] + pred[k] > 0]
                if hdr is None:
                    hdr = "  ".join(f"{NAMES.get(base.parties[k], base.parties[k]):>4}" for k in show)
                    print(f"{'method':<28}{hdr}   net  wrong  rmse")
                    print(f"{'ACTUAL':<28}" + "  ".join(f"{actual[k]:>4}" for k in show))
                net = int(np.abs(pred - actual).sum() // 2)
                print(f"{gname+' '+name:<28}" + "  ".join(f"{pred[k]:>4}" for k in show) + f"   {net:>3}  {wrong:>5}  {rmse:.2f}")
                tot.setdefault((gname, name), []).append((net, wrong, rmse))
    print("\n=== Totals over 4 transitions ===")
    for (g, name), v in tot.items():
        print(f"{g:<10} {name:<16} net={sum(a for a,_,_ in v):>4}  wrong={sum(b for _,b,_ in v):>4}  rmse={np.mean([c for *_,c in v]):.2f}   net={[a for a,_,_ in v]} wrong={[b for _,b,_ in v]}")
