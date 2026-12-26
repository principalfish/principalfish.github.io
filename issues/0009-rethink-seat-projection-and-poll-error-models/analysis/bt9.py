"""Ten pairs given actual votes: three nations vs eleven regions vs half-way, under each rule."""
import io, contextlib, numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import bt7
from bt7 import ALL, LAND, labels, net
from bt8 import lam_size
from bt1 import build, proj
print(f"{'areas, rule':<34}" + "".join(f"{l[-4:]:>6}" for l in labels) + "  total  landslides  other eight")
for grp in ("Nations3", "half", "Regions11"):
    for rn, lam in (("flat", None), ("fallers 0.6", 0.6), ("fallers 1.0", 1.0), ("by size of fall", (0.10, 0.40))):
        r = []
        for label, base, target in ALL:
            if grp == "half":
                d1, a1 = build(base, target, "Nations3"); d2, a2 = build(base, target, "Regions11"); d, p0a = (d1 + d2) / 2, a2
            else: d, p0a = build(base, target, grp)
            L = 0.0 if lam is None else (lam_size(d, p0a, *lam) if isinstance(lam, tuple) else np.where(d < 0, lam, 0.0))
            r.append(net(base, target, proj(base, d, p0a, L)))
        ls = sum(x for x, l in zip(r, labels) if l in LAND)
        name = {"Nations3": "three nations", "half": "half-way between", "Regions11": "eleven regions"}[grp]
        print(f"{name + ', ' + rn:<34}" + "".join(f"{x:>6}" for x in r) + f"{sum(r):>7}{ls:>12}{sum(r) - ls:>13}")
