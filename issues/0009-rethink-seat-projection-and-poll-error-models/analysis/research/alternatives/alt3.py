"""Is the challenger ('tactical') pattern present outside the two landslides? Coefficients fitted one election at a time."""
import numpy as np, alt
from alt import *
PAIRS = load(); cols = [0, 1, 2, 6, 7, 8, 9]; names = [FN[c] for c in cols]
print(f"{'fitted on':<22}" + "".join(f"{n[:16]:>18}" for n in names))
for P in PAIRS: print(f"{P.label:<22}" + "".join(f"{v:>18.3f}" for v in fit([P], cols)))
print(f"{'eight ordinary':<22}" + "".join(f"{v:>18.3f}" for v in fit([P for P in PAIRS if P.label not in LAND], cols)))
print(f"{'all ten':<22}" + "".join(f"{v:>18.3f}" for v in fit(PAIRS, cols)))
# holder's party and how far it fell, per election (GB vote-weighted mean of holder's regional swing)
b8 = fit([P for P in PAIRS if P.label not in LAND], cols)
print("\nScored with coefficients from the eight ordinary elections only (landslides never seen):")
for P in PAIRS:
    if P.label in LAND: print(P.label, "current", net(P, current(P)), "regression", net(P, learned(P, b8, cols)), "seats", dict(zip(PK, seats(P, learned(P, b8, cols)))), "actual", dict(zip(PK, np.bincount(P.win, minlength=len(PK)))))
P = PAIRS[-1]; b = fit(PAIRS[:-1], cols)
for nm, x in (("flat", flat(P)), ("current", current(P)), ("transfer", transfer(P)), ("LOO prop+tactical", learned(P, b, cols))): print("2024", nm, dict(zip(PK, seats(P, x))))
