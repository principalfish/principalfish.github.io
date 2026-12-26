"""Six pairs, regional swings from the actual votes: compare candidate within-region rules.
Adds the Strong Transition Model (piecewise proportional with a 'weak vote' threshold) and the
proportional-loss transfer rule to the earlier table. Scratch analysis only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
    from bt2 import proj_plt
from bt4 import pairs, build, proj
from ukdata import NAMES

def proj_stm(base, d, p0a, thr):
    """Each party's seat vote splits into weak (first thr points) and strong (the rest).
    A falling party loses from its weak vote first, pro rata to weak vote in the area;
    only if the fall exceeds the area's weak vote does the strong vote go, pro rata.
    Freed votes go to rising parties in proportion to their area gains."""
    p0 = base.shares; g = base.region; ng = len(base.region_names)
    w = base.turnout[:, None]
    weak = np.minimum(p0, thr); strong = p0 - weak
    def area(v):
        num = np.zeros((ng, v.shape[1])); den = np.zeros((ng, 1))
        np.add.at(num, g, v * w); np.add.at(den, g, w)
        return (num / den)[g]
    wa, sa = area(weak), area(strong)
    loss = np.where(d < 0, -d, 0.0)
    from_weak = np.minimum(loss, wa); from_strong = loss - from_weak
    lost = weak * np.divide(from_weak, wa, out=np.zeros_like(wa), where=wa > 0) + strong * np.divide(from_strong, sa, out=np.zeros_like(sa), where=sa > 0)
    freed = lost.sum(axis=1, keepdims=True)
    gain = np.where(d > 0, d, 0.0); gs = gain.sum(axis=1, keepdims=True)
    x = p0 - lost + np.divide(gain, gs, out=np.zeros_like(gain), where=gs > 0) * freed
    x = np.maximum(0, x); t = x.sum(axis=1, keepdims=True)
    return 100 * x / np.where(t > 0, t, 1)

RULES = {
    "flat (today)": lambda b, d, a: proj(b, d, a, 0.0),
    "fallers proportional": lambda b, d, a: proj(b, d, a, np.where(d < 0, 1.0, 0.0)),
    "fallers 0.7 proportional": lambda b, d, a: proj(b, d, a, np.where(d < 0, 0.7, 0.0)),
    "transfer (fallers prop.)": lambda b, d, a: proj_plt(b, d, a, 0.0),
    "transfer, gains half flat": lambda b, d, a: proj_plt(b, d, a, 0.5),
    "strong transition 20": lambda b, d, a: proj_stm(b, d, a, 20.0),
    "strong transition 25": lambda b, d, a: proj_stm(b, d, a, 25.0),
    "strong transition 30": lambda b, d, a: proj_stm(b, d, a, 30.0),
}
print(f"{'rule (regional swings)':<28}" + "".join(f"{l:>12}" for l, _, _ in pairs) + "   total | wrong seats | seat-share RMSE")
for name, fn in RULES.items():
    net, wrong, rm = [], [], []
    for label, base, target in pairs:
        d, p0a = build(base, target, "Regions11"); m = base.gb_mask(); x = fn(base, d, p0a)
        actual = np.bincount(target.winner[m], minlength=len(base.parties)); pred = np.bincount(x.argmax(axis=1)[m], minlength=len(base.parties))
        net.append(int(np.abs(pred - actual).sum() // 2)); wrong.append(int((x.argmax(axis=1)[m] != target.winner[m]).sum()))
        big = [k for k, pid in enumerate(base.parties) if pid in (1, 4, 5)]
        rm.append(float(np.sqrt(((x - target.shares)[m][:, big] ** 2).mean())))
    print(f"{name:<28}" + "".join(f"{v:>12}" for v in net) + f"{sum(net):>8} | {sum(wrong):>6} ({wrong[-1]} in 2024) | {np.mean(rm):.2f} ({rm[-1]:.2f} in 2024)")
