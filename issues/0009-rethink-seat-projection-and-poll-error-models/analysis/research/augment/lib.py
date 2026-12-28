"""Standalone re-implementation of the Westminster rule for research tests (read-only)."""
import json
import numpy as np

W = "/home/philiph/workspace/principalfish.github.io/.claude/worktrees/hopeful-hofstadter-a3a35d/data"
COMMITTED = W + "/tests/fixtures/westminster_backtest/pairs.json"
EXTRA = "/home/philiph/dbs/westminster-backtest/historical-pairs.json"
PARTIES = ["lab", "reform", "plaid", "con", "ld", "green", "snp", "ukip", "other"]
PI = {p: i for i, p in enumerate(PARTIES)}
ORDER = ["1983→1987", "1987r→1992", "1992n→1997", "1997→2001", "2001n→2005",
         "2005n→2010", "2010→2015", "2015→2017", "2017→2019", "2019n→2024"]
START, FULL = 0.1, 0.4
SIG_SEAT, SIG_FALL, SIG_RISE = 4.9, 0.59, 0.28


class Pair:
    def __init__(self, label, base, target):
        names = sorted(base.keys() & target.keys())
        regs = sorted({base[n]["region"] for n in names})
        self.label, self.names, self.regions = label, names, regs
        self.region = np.array([regs.index(base[n]["region"]) for n in names])
        K = len(PARTIES)
        self.bv = np.zeros((len(names), K)); self.tv = np.zeros((len(names), K))
        for i, n in enumerate(names):
            for p, v in base[n]["votes"].items(): self.bv[i, PI[p]] += v
            for p, v in target[n]["votes"].items(): self.tv[i, PI[p]] += v
        self.winner = np.array([PI[target[n]["winner"]] for n in names])
        self.p0 = 100 * self.bv / self.bv.sum(1, keepdims=True)
        self.p1 = 100 * self.tv / self.tv.sum(1, keepdims=True)
        R = len(regs)
        self.rb = np.array([100 * self.bv[self.region == r].sum(0) / self.bv[self.region == r].sum() for r in range(R)])
        self.rt = np.array([100 * self.tv[self.region == r].sum(0) / self.tv[self.region == r].sum() for r in range(R)])
        self.actual = np.bincount(self.winner, minlength=K)


def load():
    out = {}
    for path in (COMMITTED, EXTRA):
        d = json.load(open(path))
        for p in d["pairs"]:
            out[p["label"]] = Pair(p["label"], d["elections"][p["base"]]["seats"], d["elections"][p["target"]]["seats"])
    return [out[l] for l in ORDER]


def fractions(rb, swing, start=START, full=FULL):
    named = np.ones(len(PARTIES), bool); named[PI["other"]] = False
    falls = named & (rb > 0) & (swing < 0)
    fall = np.where(falls, np.minimum(-swing / np.where(falls, rb, 1), 1), 0)
    return np.clip((fall - start) / (full - start), 0, 1)


def project(pair, rswing=None, start=START, full=FULL, frac_noise=None, seat_noise=None, extra=None):
    """Central projection. rswing (R,K) defaults to the true regional swings.
    frac_noise (K,) is z*spread added to the fraction; seat_noise (N,K) added to shares;
    extra(x, pair) may adjust unnormalised shares."""
    if rswing is None: rswing = pair.rt - pair.rb
    x = np.empty_like(pair.p0)
    named = np.ones(len(PARTIES), bool); named[PI["other"]] = False
    for r in range(len(pair.regions)):
        m = pair.region == r
        d, rb = rswing[r], pair.rb[r]
        f = fractions(rb, d, start, full)
        if frac_noise is not None:
            ok = named & (rb >= 1.0)
            spread = np.where(ok, np.where(d < 0, SIG_FALL, SIG_RISE), 0)
            f = np.clip(f + frac_noise * spread, -0.25, 1.5)
        prop = np.where(rb > 0, d * pair.p0[m] / np.where(rb > 0, rb, 1), d)
        x[m] = pair.p0[m] + d + f * (prop - d)
    if seat_noise is not None: x = x + seat_noise
    x = np.maximum(x, 0)
    if extra is not None: x = extra(x, pair)
    return 100 * x / x.sum(1, keepdims=True)


def seats(x):
    return np.bincount(x.argmax(1), minlength=len(PARTIES))


def misalloc(pred, actual):
    return int(np.abs(pred - actual).sum() // 2)
