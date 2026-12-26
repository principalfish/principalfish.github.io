"""Does a holder bonus in marginal seats improve the best simple rule? Scratch only."""
import numpy as np, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import bt4
from bt4 import pairs, build, proj

def run(bonus, width, lam_loss=1.0):
    out = []; wrongs = []
    for label, base, target in pairs:
        mask = base.gb_mask(); d, p0a = build(base, target, "Regions11")
        x = proj(base, d, p0a, np.where(d < 0, lam_loss, 0.0))
        p0 = base.shares; order = np.argsort(-p0, axis=1); idx = np.arange(len(p0))
        maj = p0[idx, order[:, 0]] - p0[idx, order[:, 1]]
        w = np.clip(1 - maj / width, 0, 1) * bonus          # tapering bonus
        x[idx, order[:, 0]] += w; x[idx, order[:, 1]] -= np.minimum(w, x[idx, order[:, 1]])
        actual = np.bincount(target.winner[mask], minlength=len(base.parties))
        pred = np.bincount(x.argmax(axis=1)[mask], minlength=len(base.parties))
        out.append(int(np.abs(pred - actual).sum() // 2)); wrongs.append(int((x.argmax(axis=1)[mask] != target.winner[mask]).sum()))
    return out, wrongs
print("labels:", [l for l, *_ in pairs])
for bonus, width in ((0, 10), (1, 10), (2, 10), (3, 10), (2, 20), (3, 20)):
    n, w = run(bonus, width)
    print(f"holder bonus {bonus} pts tapering to 0 at majority {width}: net {n} total {sum(n)};  wrong seats {w} total {sum(w)}")
