"""Read-only loaders and swing projections for UK backtests (scratch analysis only)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

import numpy as np

DB = "file:/home/philiph/dbs/elections.db?mode=ro"
ALIAS = {7: 15}  # Other -> Others, as the model does
NI = "Northern Ireland"
NAMES = {
    1: "Lab", 2: "Ref", 3: "PC", 4: "Con", 5: "LD", 6: "Grn", 8: "SNP",
    14: "UKIP", 15: "Oth",
}


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB, uri=True)
    con.execute("PRAGMA query_only=ON")
    return con


@dataclass
class Election:
    seat_ids: list[int]
    seat_names: list[str]
    region: np.ndarray  # region index per seat
    region_names: list[str]
    parties: list[int]
    votes: np.ndarray  # (N, K)
    winner: np.ndarray  # party index per seat (recorded elected flag)

    @property
    def shares(self) -> np.ndarray:
        tot = self.votes.sum(axis=1, keepdims=True)
        return 100.0 * self.votes / np.where(tot > 0, tot, 1.0)

    @property
    def turnout(self) -> np.ndarray:
        return self.votes.sum(axis=1)

    def gb_mask(self) -> np.ndarray:
        ni = self.region_names.index(NI) if NI in self.region_names else -1
        return self.region != ni


def load_pair(base_id: int, target_id: int, extra_alias: dict[int, int] | None = None):
    """Load two elections on the same map with a shared seat and party order."""
    con = connect()
    alias = dict(ALIAS)
    alias.update(extra_alias or {})
    out = []
    seats = con.execute(
        "SELECT s.id, s.seat_name, r.name FROM seats s JOIN regions r ON r.id=s.region_id "
        "WHERE s.map_id=(SELECT map_id FROM elections WHERE id=?) ORDER BY s.id",
        (base_id,),
    ).fetchall()
    seat_ids = [s[0] for s in seats]
    idx = {sid: i for i, sid in enumerate(seat_ids)}
    region_names = sorted({s[2] for s in seats})
    region = np.array([region_names.index(s[2]) for s in seats])
    rows = {}
    parties: set[int] = set()
    for eid in (base_id, target_id):
        r = con.execute(
            "SELECT seat_id, party_id, vote_total, elected FROM votes WHERE election_id=?",
            (eid,),
        ).fetchall()
        r = [(s, alias.get(p, p), v or 0.0, e) for s, p, v, e in r if p is not None]
        rows[eid] = r
        parties.update(p for _, p, _, _ in r)
    plist = sorted(parties)
    pidx = {p: i for i, p in enumerate(plist)}
    for eid in (base_id, target_id):
        votes = np.zeros((len(seat_ids), len(plist)))
        win = np.full(len(seat_ids), -1)
        for s, p, v, e in rows[eid]:
            if s not in idx:
                continue
            votes[idx[s], pidx[p]] += v
            if e:
                win[idx[s]] = pidx[p]
        out.append(
            Election(seat_ids, [s[1] for s in seats], region, region_names, plist, votes, win)
        )
    return out[0], out[1]


def area_shares(e: Election, groups: np.ndarray, n_groups: int) -> np.ndarray:
    """Turnout-weighted share per group, (G, K)."""
    out = np.zeros((n_groups, e.votes.shape[1]))
    for g in range(n_groups):
        v = e.votes[groups == g].sum(axis=0)
        out[g] = 100.0 * v / v.sum() if v.sum() > 0 else 0.0
    return out


def project(
    base: Election,
    groups: np.ndarray,
    base_area: np.ndarray,
    target_area: np.ndarray,
    lam: float | np.ndarray = 0.0,
    *,
    frozen: np.ndarray | None = None,
) -> np.ndarray:
    """Model-style projection: additive/proportional blend, clamp, renormalise.

    swing = (1-lam)*D + lam*D*p0/P0 where P0>0; additive where P0 == 0.
    lam may be a per-party vector. Seats flagged frozen keep baseline shares.
    """
    p0 = base.shares
    d = (target_area - base_area)[groups]  # (N, K)
    p0_area = base_area[groups]
    lam_arr = np.broadcast_to(np.asarray(lam, dtype=float), (p0.shape[1],))
    ratio = np.divide(p0, p0_area, out=np.ones_like(p0), where=p0_area > 0)
    lam_eff = np.where(p0_area > 0, lam_arr[None, :], 0.0)
    swing = (1 - lam_eff) * d + lam_eff * d * ratio
    x = np.maximum(0.0, p0 + swing)
    tot = x.sum(axis=1, keepdims=True)
    x = np.where(tot > 0, 100.0 * x / np.where(tot > 0, tot, 1.0), p0)
    if frozen is not None:
        x[frozen] = p0[frozen]
    return x


def seat_counts(shares: np.ndarray, mask: np.ndarray) -> np.ndarray:
    win = shares.argmax(axis=1)
    return np.bincount(win[mask], minlength=shares.shape[1])
