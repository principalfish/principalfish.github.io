"""Conditional backtest: given ACTUAL vote shares at national / nation / region level,
how well does each swing rule reproduce seats? Scratch analysis only."""
import numpy as np
from ukdata import load_pair, area_shares, NAMES, NI

PAIRS = [("2010→2015", 2, 3, None), ("2015→2017", 3, 4, None), ("2017→2019", 4, 5, None),
         ("2019n→2024", 2522, 1, {14: 2})]
NATIONALIST = {8: "Scotland", 3: "Wales"}

def groupings(e):
    rn = e.region_names
    nat = np.zeros(len(e.seat_ids), dtype=int)                       # one GB group (NI its own)
    nat[e.region == rn.index(NI)] = 1
    n3 = np.array([{"Scotland": 1, "Wales": 2, NI: 3}.get(rn[r], 0) for r in e.region])
    return {"GB": (nat, 2), "Nations3": (n3, 4), "Regions11": (e.region, len(rn))}

def build(base, target, gname):
    """Per-seat swing D and area baseline P0 for a grouping; SNP/PC always by their nation."""
    g = groupings(base)
    grp, ng = g[gname]
    ba, ta = area_shares(base, grp, ng), area_shares(target, grp, ng)
    d = (ta - ba)[grp]; p0a = ba[grp]
    n3, _ = g["Nations3"]
    ba3, ta3 = area_shares(base, n3, 4), area_shares(target, n3, 4)
    for pid, nation in NATIONALIST.items():
        if pid in base.parties:
            k = base.parties.index(pid)
            d[:, k] = (ta3 - ba3)[n3][:, k]; p0a[:, k] = ba3[n3][:, k]
            # no swing where the party has no baseline in the nation
            d[:, k] = np.where(p0a[:, k] > 0, d[:, k], 0.0)
    return d, p0a

def proj(base, d, p0a, lam):
    p0 = base.shares
    ratio = np.divide(p0, p0a, out=np.ones_like(p0), where=p0a > 0)
    le = np.where(p0a > 0, lam, 0.0)
    x = np.maximum(0.0, p0 + (1 - le) * d + le * d * ratio)
    tot = x.sum(axis=1, keepdims=True)
    return np.where(tot > 0, 100 * x / np.where(tot > 0, tot, 1), p0)

def score(base, target, x, mask):
    actual = np.bincount(target.winner[mask], minlength=len(base.parties))
    pred = np.bincount(x.argmax(axis=1)[mask], minlength=len(base.parties))
    wrong = int((x.argmax(axis=1)[mask] != target.winner[mask]).sum())
    main = [base.parties.index(p) for p in (1, 4, 5) if p in base.parties]
    rmse = float(np.sqrt(((x - target.shares)[mask][:, main] ** 2).mean()))
    return actual, pred, wrong, rmse

if __name__ == "__main__":
    tot = {}
    for label, b, t, alias in PAIRS:
        base, target = load_pair(b, t, alias)
        mask = base.gb_mask()
        print(f"\n=== {label} (GB seats {mask.sum()}) ===")
        hdr = None
        for gname in ("GB", "Nations3", "Regions11"):
            d, p0a = build(base, target, gname)
            for lam in (0.0, 0.34, 0.5, 1.0):
                x = proj(base, d, p0a, lam)
                actual, pred, wrong, rmse = score(base, target, x, mask)
                show = [k for k in range(len(base.parties)) if actual[k] + pred[k] > 0]
                if hdr is None:
                    hdr = "  ".join(f"{NAMES.get(base.parties[k], base.parties[k]):>4}" for k in show)
                    print(f"{'method':<22}{hdr}   net  wrong  rmse")
                    print(f"{'ACTUAL':<22}" + "  ".join(f"{actual[k]:>4}" for k in show))
                net = int(np.abs(pred - actual).sum() // 2)
                print(f"{gname+' λ='+str(lam):<22}" + "  ".join(f"{pred[k]:>4}" for k in show) + f"   {net:>3}  {wrong:>5}  {rmse:.2f}")
                tot.setdefault((gname, lam), []).append((net, wrong, rmse))
    print("\n=== Totals over 4 transitions: net seats misallocated / seats called wrong / mean RMSE ===")
    for (g, lam), v in tot.items():
        print(f"{g:<10} λ={lam:<5} net={sum(a for a,_,_ in v):>4}  wrong={sum(b for _,b,_ in v):>4}  rmse={np.mean([c for *_,c in v]):.2f}   per-pair net={[a for a,_,_ in v]} wrong={[b for _,b,_ in v]}")
