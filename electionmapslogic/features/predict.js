// ─── Predict engine ──────────────────────────────────────────────────────────
//
// The prediction engine: the projection math (baseline shares, seat swings, D'Hondt)
// and the per-parliament PredictModel classes. Deliberately DOM-free — it reads the
// baseline from the `state` singleton and is otherwise pure, so it can be unit-tested in
// a plain Node environment. The predict-view glue (action handlers, view activation) lives
// in predict-controller.js, which imports from here.
//
// Predict mode lets the user enter per-region per-party vote shares, computes each region's
// swings vs. a baseline election, and projects a synthetic future result. A swing adds the
// same points in every seat of its region, unless the parliament's config carries a
// `swingRule` (Westminster, Holyrood), which shares out large falls as the forecast does.
// The projected seats are wrapped in an ElectionData and assigned to state.electionData
// so the regular render pipeline (map / seat list / vote totals / subtitle) consumes them
// unchanged. The original baseline ElectionData becomes state.comparisonElectionData so
// gains-from-baseline and the comparison column work without further wiring.

import { state, manifest, Seat } from "../state.js";
import {
  clampNumber,
  normalizeRegionKey,
  roundShare,
  base64urlEncode,
  base64urlDecode,
  seatLookupKey,
} from "../utils.js";
import { buildSenateChamber, regularSenateClass } from "./senate-chamber.js";

/**
 * Computes regional vote share percentages from a seat array, unrounded. For each party in
 * `modelledPartyKeys` and each distinct seat region, returns share = (regional party votes
 * / regional turnout) × 100. When `aggregateConfig` is supplied, regions matching its
 * `isMember` predicate also contribute to a synthetic aggregate row keyed by `aggregateConfig.key`
 * (e.g. 'england' for Westminster, 'scotland' for Holyrood).
 * @param {Seat[]} seats
 * @param {string[]} modelledPartyKeys - Parties to compute shares for (others are ignored).
 * @param {{key: string, isMember: (regionKey: string) => boolean} | null} [aggregateConfig]
 * @returns {Map<string, Map<string, number>>} regionKey → partyKey → share (0–100).
 */
function buildRegionalShares(seats, modelledPartyKeys, aggregateConfig = null) {
  // ── Phase 1: accumulate raw votes + turnout per region ──
  // byRegion maps regionKey → { totalVotes (the share denominator), votesByParty (numerators) }.
  // ensureRegion lazily creates a zeroed accumulator the first time a region is seen.
  const byRegion = new Map();
  const ensureRegion = (regionKey) => {
    if (!byRegion.has(regionKey))
      byRegion.set(regionKey, { totalVotes: 0, votesByParty: new Map() });
    return byRegion.get(regionKey);
  };

  (seats || []).forEach((seat) => {
    const regionKey = normalizeRegionKey(seat.region);
    if (!regionKey) return;
    const turnout = Number(seat.turnout || 0);
    // Skip empty seats: they contribute nothing and would risk a divide-by-zero in phase 2.
    if (turnout <= 0) return;

    // Credit this seat's turnout + per-party votes to its own region. Only modelledPartyKeys are
    // tracked here; every other party is implicitly folded into the "other" remainder downstream.
    const region = ensureRegion(regionKey);
    region.totalVotes += turnout;
    modelledPartyKeys.forEach((partyKey) => {
      const partyVotes = Number(seat.votes?.[partyKey] || 0);
      region.votesByParty.set(
        partyKey,
        Number(region.votesByParty.get(partyKey) || 0) + partyVotes,
      );
    });

    // If this region feeds a synthetic aggregate (e.g. an English region → 'england'), credit the
    // same turnout + votes a second time under the aggregate key, so the aggregate row ends up as
    // the sum of its members. The seat legitimately appears in both its own row and the aggregate.
    if (aggregateConfig?.isMember(regionKey)) {
      const agg = ensureRegion(aggregateConfig.key);
      agg.totalVotes += turnout;
      modelledPartyKeys.forEach((partyKey) => {
        const partyVotes = Number(seat.votes?.[partyKey] || 0);
        agg.votesByParty.set(partyKey, Number(agg.votesByParty.get(partyKey) || 0) + partyVotes);
      });
    }
  });

  // ── Phase 2: convert each region's accumulated votes into percentage shares ──
  const result = new Map();
  byRegion.forEach((stats, regionKey) => {
    const partyMap = new Map();
    modelledPartyKeys.forEach((partyKey) => {
      const votes = Number(stats.votesByParty.get(partyKey) || 0);
      // share = party votes / regional turnout × 100. The totalVotes>0 guard is defensive — phase 1
      // only accumulates when turnout>0 — but keeps the division safe regardless.
      partyMap.set(partyKey, stats.totalVotes > 0 ? (votes / stats.totalVotes) * 100 : 0);
    });
    result.set(regionKey, partyMap);
  });

  return result;
}

/**
 * Computes the baseline regional shares shown in the input grid: the unrounded shares
 * ({@link buildRegionalShares}, same arguments) rounded to integers. If rounding pushes a
 * region's total above 100 the smallest non-zero party is decremented to compensate.
 * @param {Seat[]} seats
 * @param {string[]} modelledPartyKeys - Parties to compute shares for (others are ignored).
 * @param {{key: string, isMember: (regionKey: string) => boolean} | null} [aggregateConfig]
 * @returns {Map<string, Map<string, number>>} regionKey → partyKey → share (0–100).
 */
export function buildBaselineShares(seats, modelledPartyKeys, aggregateConfig = null) {
  const result = new Map();
  buildRegionalShares(seats, modelledPartyKeys, aggregateConfig).forEach((shares, regionKey) => {
    const partyMap = new Map();
    // roundShare clamps to [0,100] and rounds to integer.
    shares.forEach((share, partyKey) => {
      partyMap.set(partyKey, roundShare(share));
    });

    // Independently rounding each party can push the integer total above 100 (e.g. 33.6×3 → 102).
    // Absorb the overshoot by trimming the smallest non-zero party — least relative distortion, and
    // never touches a zero party (which would otherwise go negative). Under-100 totals are left
    // alone: the shortfall is the implicit "other" share.
    let sum = 0;
    partyMap.forEach((v) => {
      sum += v;
    });
    // Trim the overshoot off the smallest non-zero party first; if that party can't absorb it
    // all (the overshoot exceeds its share), zero it and continue onto the next-smallest, so
    // the corrected total always lands at 100 even when many small parties each rounded up.
    let overshoot = sum - 100;
    while (overshoot > 0) {
      let minKey = null;
      let minVal = Infinity;
      partyMap.forEach((v, k) => {
        if (v > 0 && v < minVal) {
          minVal = v;
          minKey = k;
        }
      });
      if (!minKey) break;
      const reduced = Math.max(0, minVal - overshoot);
      partyMap.set(minKey, reduced);
      overshoot -= minVal - reduced;
    }
    result.set(regionKey, partyMap);
  });

  return result;
}

/**
 * Copies a baseline seat into the projection unswung. Used wherever a projection starts from,
 * or falls back to, the baseline as published (no swing to apply, or a seat that cannot be
 * swung). See {@link projectedStatus} for how a still-uncalled baseline seat is treated. What
 * describes the baseline's individual candidates (names, rows, the real runner-up) is dropped.
 * @param {Seat} baseSeat
 * @param {object} [overrides] - Fields to replace on the copy.
 * @returns {Seat}
 */
export function cloneBaselineSeat(baseSeat, overrides = {}) {
  return new Seat({
    ...baseSeat,
    ...projectedStatus(baseSeat),
    ...overrides,
    candidates: {},
    candidateRows: null,
    runnerUp: null,
  });
}

/**
 * Status fields for a seat projected from `baseSeat`. A projection is a forecast, not a count,
 * so a baseline seat still uncalled (results still coming in) is projected from the votes
 * counted so far as if they were final: the projected seat is marked called and carries no
 * percent-counted. A baseline seat with no votes has nothing to project from and stays
 * uncalled with no winner (the neutral, unprojected state), and a called seat is untouched.
 * The anchor view shows the published result through a normal election load and never passes
 * through here, so it keeps its `called: false` flags.
 * @param {Seat} baseSeat
 * @returns {{called?: boolean, pctCounted?: null, winner?: (string|null)}} Fields to spread
 *   over the seat's clone; empty when the seat needs no change.
 */
function projectedStatus(baseSeat) {
  if (baseSeat.called !== false || baseSeat.turnout <= 0) return {};
  // An uncalled seat carries its leader as `winner`; a tie for the lead leaves it null, so
  // fall back to the largest vote row rather than letting a called seat default to 'others'.
  const leader =
    baseSeat.winner ||
    Object.entries(baseSeat.votes || {}).sort(
      (a, b) => Number(b[1] || 0) - Number(a[1] || 0),
    )[0]?.[0];
  return { called: true, pctCounted: null, winner: leader };
}

/**
 * How a party's large regional fall is shared out between the seats of the region, matching
 * the forecast's rule in data/models/support/swing.py. Shares and swings are in points; the
 * two thresholds are fractions of the party's regional baseline share.
 * @typedef {object} SwingRule
 * @property {number} proportionalFallStart - The largest fall that still takes the same
 *   points from every seat.
 * @property {number} proportionalFallFull - The fall from which every seat loses the same
 *   fraction of its share. Between the two the seat's loss moves from one to the other in a
 *   straight line.
 * @property {Map<string, Map<string, number>>} regionalShares - Unrounded baseline shares,
 *   regionKey → partyKey → share (0–100).
 */

/**
 * Returns a party's share in a seat after its regional swing, before clamping or scaling.
 * A rise, a small fall, a party with no baseline share in the region, and every swing when
 * there is no `swingRule`, add the region's swing unchanged.
 * @param {number} seatShare - The party's baseline share in the seat.
 * @param {number} swing - The region's swing in points.
 * @param {number|undefined} regionalShare - The party's unrounded baseline share in the
 *   seat's own region.
 * @param {SwingRule|null} swingRule
 * @returns {number}
 */
function shareAfterSwing(seatShare, swing, regionalShare, swingRule) {
  const flat = seatShare + swing;
  if (!swingRule || swing >= 0 || !(regionalShare > 0)) return flat;
  const { proportionalFallStart: start, proportionalFallFull: full } = swingRule;
  const fall = Math.min(1, -swing / regionalShare);
  const fraction = clampNumber((fall - start) / (full - start), 0, 1);
  return flat + fraction * ((swing * seatShare) / regionalShare - swing);
}

/**
 * Projects a single seat by applying regional swings to baseline vote shares. Modelled
 * party shares are adjusted by their swing; the other share is split pro rata between the
 * non-modelled parties (or assigned to 'others' if none exist). Without a `swingRule` that
 * other share is whatever the modelled parties leave of 100%. With one, it is the seat's
 * baseline other share plus the points the modelled swings leave over, so a seat's extra
 * loss is shared by all its parties when the seat is scaled to 100%. Returns a new Seat with
 * updated votes, preserved turnout, and recomputed winner. A baseline seat still uncalled is
 * projected from its votes so far and comes out called; one with no votes comes back unswung,
 * uncalled and with no winner (see {@link projectedStatus}).
 * @param {Seat} baseSeat
 * @param {Map<string, Map<string, number>>} swingsByRegionByParty - regionKey → partyKey → swing pp.
 *   Each region's own swings: `PredictModel.buildSwings` has already given the member regions the
 *   swings of an aggregate row in force.
 * @param {string[]} modelledPartyKeys - Parties whose share is adjusted by swing (rest absorb residue).
 * @param {SwingRule|null} [swingRule] - How large falls are shared out; null adds every swing
 *   as the same points in each seat.
 * @returns {Seat}
 */
export function projectSeat(baseSeat, swingsByRegionByParty, modelledPartyKeys, swingRule = null) {
  const totalVotes = baseSeat.turnout;
  if (totalVotes <= 0) return cloneBaselineSeat(baseSeat);

  const regionKey = normalizeRegionKey(baseSeat.region);
  if (!regionKey) return cloneBaselineSeat(baseSeat);
  const baseVotes = baseSeat.votes || {};

  const regionSwings = swingsByRegionByParty.get(regionKey);
  const regionalShares = swingRule?.regionalShares.get(regionKey);
  let adjustedTrackedSum = 0;
  let flatTrackedSum = 0;
  const adjustedTrackedShare = new Map();
  modelledPartyKeys.forEach((partyKey) => {
    const baseShare = Seat.voteSharePct(baseSeat, partyKey);
    const swing = Number(regionSwings?.get(partyKey) || 0);
    const adjusted = Math.max(
      0,
      shareAfterSwing(baseShare, swing, regionalShares?.get(partyKey), swingRule),
    );
    adjustedTrackedShare.set(partyKey, adjusted);
    adjustedTrackedSum += adjusted;
    flatTrackedSum += baseShare + swing;
  });

  // flatTrackedSum leaves out the rule's effect and the clamp at 0, so 100 minus it is the
  // other parties' baseline share plus their flat swing.
  const otherShare = Math.max(0, 100 - (swingRule ? flatTrackedSum : adjustedTrackedSum));
  const projected = {};
  adjustedTrackedShare.forEach((share, partyKey) => {
    if (share <= 0) return;
    projected[partyKey] = (share / 100) * totalVotes;
  });

  const nonTracked = Object.entries(baseVotes).filter(([k]) => !modelledPartyKeys.includes(k));
  const nonTrackedTotal = nonTracked.reduce((sum, [, v]) => sum + Number(v || 0), 0);
  if (otherShare > 0) {
    if (nonTrackedTotal > 0) {
      nonTracked.forEach(([partyKey, votes]) => {
        const weight = Number(votes || 0) / nonTrackedTotal;
        projected[partyKey] = ((otherShare * weight) / 100) * totalVotes;
      });
    } else {
      projected.others = (otherShare / 100) * totalVotes;
    }
  }

  // Re-scale so projected votes sum to baseSeat.turnout: shares clamped at 0 and the swing
  // rule both move the total away from 100%.
  const projectedSum = Object.values(projected).reduce((s, v) => s + Number(v || 0), 0);
  if (projectedSum > 0 && Math.abs(projectedSum - totalVotes) > 1e-6) {
    const scale = totalVotes / projectedSum;
    Object.keys(projected).forEach((k) => {
      projected[k] = projected[k] * scale;
    });
  }

  const winner =
    Object.entries(projected).sort((a, b) => Number(b[1] || 0) - Number(a[1] || 0))[0]?.[0] ||
    baseSeat.winner ||
    "others";

  return cloneBaselineSeat(baseSeat, { votes: projected, turnout: totalVotes, winner });
}

// The catch-all party. The forecast moves it by the same points in every seat of a region.
const OTHERS_PARTY = "others";

/**
 * The swings behind one ballot of the current forecast, and what they are measured against.
 * @typedef {object} ForecastSwings
 * @property {Map<string, Map<string, number>>} swings - regionKey → partyKey → unrounded swing in
 *   points, "others" included. A region or party left out has no swing.
 * @property {Set<string>} partyKeys - Every party the forecast counts.
 * @property {Map<string, Map<string, number>>} baselineShares - Unrounded baseline shares of all
 *   parties, regionKey → partyKey → share (0–100).
 * @property {Map<string, Map<string, number>>} shares - The shares the swings give, in the same
 *   shape: what the grid shows for a cell the reader has not changed.
 */

/**
 * A seat's votes by the parties the forecast counts: where it has no "other" of its own
 * (Westminster), those votes are part of "others".
 * @param {Seat} seat
 * @param {Set<string>} partyKeys - {@link ForecastSwings}' parties.
 * @returns {Object<string, number>}
 */
function votesAsForecast(seat, partyKeys) {
  const { other, ...votes } = seat.votes || {};
  if (other === undefined || partyKeys.has("other")) return seat.votes || {};
  return { ...votes, [OTHERS_PARTY]: (votes[OTHERS_PARTY] || 0) + other };
}

/**
 * Projects a seat exactly as the forecast does (project_seat_votes and
 * project_constituency_seats in data/models): every party in the seat or the swings, "others"
 * too, moves by its own swing, stops at 0, and the seat is scaled back to 100%. Unlike
 * {@link projectSeat}, no party takes what the others' swings leave over, because the forecast's
 * swings need not add up to 0.
 * @param {Seat} baseSeat
 * @param {Map<string, number>|undefined} swings - The region's swings by party.
 * @param {ForecastSwings} forecast
 * @param {SwingRule} swingRule - Its thresholds; shares are the forecast's `baselineShares`.
 * @returns {Seat}
 */
function projectForecastSeat(baseSeat, swings, forecast, swingRule) {
  const { turnout } = baseSeat;
  if (turnout <= 0) return cloneBaselineSeat(baseSeat);
  const baseVotes = votesAsForecast(baseSeat, forecast.partyKeys);
  const regionalShares = forecast.baselineShares.get(normalizeRegionKey(baseSeat.region));
  const partyKeys = new Set([...Object.keys(baseVotes), ...(swings?.keys() ?? [])]);
  let shares = [...partyKeys].map((partyKey) => {
    const seatShare = ((baseVotes[partyKey] || 0) / turnout) * 100;
    const regionalShare = partyKey === OTHERS_PARTY ? undefined : regionalShares?.get(partyKey);
    const swing = swings?.get(partyKey) ?? 0;
    return [partyKey, Math.max(0, shareAfterSwing(seatShare, swing, regionalShare, swingRule))];
  });
  // With every party at 0 the forecast keeps the seat as it was.
  if (!shares.some(([, share]) => share > 0)) shares = Object.entries(baseVotes);
  shares = shares.filter(([, share]) => share > 0);
  const total = shares.reduce((sum, [, share]) => sum + share, 0);
  const votes = Object.fromEntries(
    shares.map(([partyKey, share]) => [partyKey, (share / total) * turnout]),
  );
  const winner = shares.reduce((best, entry) => (entry[1] > best[1] ? entry : best))[0];
  return cloneBaselineSeat(baseSeat, { votes, turnout, winner });
}

/**
 * Reads the `swings` block of a prediction file: ballot → region id → party id → swing in points.
 * @param {object|undefined} raw
 * @returns {Map<string, Map<string, Map<string, number>>>|null} ballot key → regionKey →
 *   partyKey → swing; null when the file has none, or has any entry that can't be used, as a part
 *   of the swings would give another result than the forecast's.
 */
export function decodeForecastSwings(raw) {
  if (!raw || typeof raw !== "object") return null;
  const ballots = new Map();
  for (const [ballotKey, regions] of Object.entries(raw)) {
    const byRegion = new Map();
    for (const [regionId, parties] of Object.entries(regions || {})) {
      const id = Number(regionId);
      const regionKey = Number.isFinite(id)
        ? manifest.regionsById.get(id)
        : normalizeRegionKey(regionId);
      if (!regionKey) return null;
      const byParty = new Map();
      for (const [partyId, swing] of Object.entries(parties || {})) {
        if (typeof swing !== "number") return null;
        byParty.set(manifest.resolvePartyRef(partyId), swing);
      }
      byRegion.set(regionKey, byParty);
    }
    ballots.set(ballotKey, byRegion);
  }
  return ballots;
}

// "Others" is several parties' votes added up, so it can win no list seat. The forecast has the
// same rule (OTHERS_PARTY_NAME in data/models/holyrood/run_holyrood_uns_model.py).
const NO_LIST_SEAT_PARTY = OTHERS_PARTY;

/**
 * Runs D'Hondt seat allocation for one AMS region, deducting constituency wins from
 * the divisor so list seats top up under-represented parties.
 * @param {Map<string, number>} votesByParty
 * @param {number} nSeats
 * @param {Map<string, number>} constWinsByParty
 * @returns {string[]} Ordered array of winning party keys — normally one per seat, but
 *   shorter than nSeats if fewer parties have positive votes than there are seats to fill.
 */
export function dhondtAllocate(votesByParty, nSeats, constWinsByParty = new Map()) {
  const listSeatsWon = new Map();
  for (const key of votesByParty.keys()) listSeatsWon.set(key, 0);
  const winners = [];
  for (let i = 0; i < nSeats; i++) {
    let bestParty = null;
    let bestQuotient = -Infinity;
    for (const [party, votes] of votesByParty) {
      if (votes <= 0) continue;
      const total = (listSeatsWon.get(party) || 0) + (constWinsByParty.get(party) || 0);
      const quotient = votes / (total + 1);
      if (quotient > bestQuotient) {
        bestQuotient = quotient;
        bestParty = party;
      }
    }
    if (bestParty !== null) {
      listSeatsWon.set(bestParty, (listSeatsWon.get(bestParty) || 0) + 1);
      winners.push(bestParty);
    }
  }
  return winners;
}

/**
 * Shares a region's list winners out between its numbered list seats. A published result need
 * not number its seats in D'Hondt order, so each party first keeps the seats it already held;
 * otherwise seats would show as gains where only the order differs. The other winners fill the
 * remaining seats in D'Hondt order. The forecast numbers its seats the same way
 * (keep_held_list_seats in data/models/holyrood/run_holyrood_uns_model.py).
 * @param {Seat[]} baseSeats - The region's baseline list seats.
 * @param {string[]} winners - The region's winning parties, from {@link dhondtAllocate}.
 * @returns {Array<string|null>} One winner per seat; null where there are too few winners.
 */
function assignListWinners(baseSeats, winners) {
  const unplaced = [...winners];
  const kept = baseSeats.map((seat) => {
    const index = unplaced.indexOf(seat.winner);
    return index < 0 ? null : unplaced.splice(index, 1)[0];
  });
  return kept.map((winner) => winner ?? unplaced.shift() ?? null);
}

/**
 * Filters a seat array to one list seat per region. Each list seat in the source data
 * duplicates the full regional list total, so deduping by region is the right input for
 * `buildBaselineShares` and "use current forecast" share loading.
 * @param {Seat[]} seats
 * @returns {Seat[]}
 */
function dedupeListSeatsByRegion(seats) {
  const seen = new Set();
  return seats.filter((s) => {
    if (!Seat.isList(s)) return false;
    // Dedupe on the normalised region key — the same key buildBaselineShares and
    // #allocateListSeats bucket by — so a region's list seats collapse to one row even when
    // their raw region strings differ in case/punctuation/whitespace.
    const rk = normalizeRegionKey(s.region);
    if (seen.has(rk)) return false;
    seen.add(rk);
    return true;
  });
}

/**
 * Adds up each region's turnout, skipping seats without one as {@link buildRegionalShares} does.
 * @param {Seat[]} seats
 * @returns {Map<string, number>} regionKey → votes cast.
 */
function buildRegionalTurnouts(seats) {
  const turnouts = new Map();
  seats.forEach((seat) => {
    const regionKey = normalizeRegionKey(seat.region);
    const turnout = Number(seat.turnout || 0);
    if (!regionKey || turnout <= 0) return;
    turnouts.set(regionKey, (turnouts.get(regionKey) || 0) + turnout);
  });
  return turnouts;
}

/**
 * Whether a row's shares pass 100. The total is rounded first, so the check agrees with the
 * whole-number 'other' cell: a row of exact shares may be a fraction over.
 * @param {number} total
 * @returns {boolean}
 */
function isOverLimit(total) {
  return Math.round(total) > 100;
}

/**
 * One entered share. A typed share is a whole number, and its swing is measured from the
 * rounded baseline the reader saw. An `exact` share (loaded from the forecast, or scaled to
 * fit a region into 100) keeps its decimals, and its swing is measured from the unrounded
 * baseline. `exact` is stored because an exact share can happen to be a whole number.
 * A region's share can pass 100 while its aggregate row is over the limit, so that lowering
 * the aggregate row brings back the share it had.
 * A `forecast` cell is one loaded with the forecast's swings and not changed since: the
 * projection uses the forecast's own swing, and the share only shows what it comes to.
 * @typedef {{share: number, exact: boolean, forecast?: boolean}} ShareCell
 */

/**
 * One ballot's entered shares and the baseline they are measured against. FPTP models have
 * one ballot; AMS models have two (constituency + list). Encapsulating them lets the base
 * class iterate `this.ballots` for serialize / deserialize / reset / loadSimulationShares
 * without branching on the model's electoral system.
 *
 * Fields:
 * - `key` — ballot identifier, matched against `AMSPredict.activeTab` to pick the
 *   active ballot. Single-ballot models can leave this null.
 * - `input` — entered cells, `regionKey → partyKey → ShareCell`. Mutated in place; the
 *   reference is stable across `reset()` / `loadSimulationShares()`. The aggregate row and
 *   its member regions never both hold cells: see `PredictModel`.
 * - `baseline` / `exactBaseline` — baseline shares, `regionKey → partyKey → share`, as shown in
 *   the grid (whole numbers) and unrounded. Read-only.
 * - `turnouts` — `regionKey → votes cast` in the baseline, the weights of the aggregate row.
 * - `forecast` — the {@link ForecastSwings} loaded by "Use current forecast" or a link to it, else
 *   null. While it is set the ballot is projected with those swings, except for the parties of
 *   cells that have been changed.
 * - `serializePrefix` — `null` for single-ballot models (entry shape `[r, p, v]`);
 *   `'c'` / `'l'` for AMS (entry shape `[prefix, r, p, v]` so deserialize can route).
 * - `filterSeats` — picks the seats relevant to this ballot, for its baseline and when loading
 *   "current forecast". FPTP passes seats through; AMS filters to const or deduped-list seats.
 */
class Ballot {
  constructor({ key = null, serializePrefix = null, filterSeats = (seats) => seats } = {}) {
    this.key = key;
    this.serializePrefix = serializePrefix;
    this.filterSeats = filterSeats;
    /** @type {Map<string, Map<string, ShareCell>>} */
    this.input = new Map();
    this.baseline = new Map();
    this.exactBaseline = new Map();
    this.turnouts = new Map();
    /** @type {ForecastSwings|null} */
    this.forecast = null;
  }

  /** This ballot's key in a prediction file's `swings`. */
  get swingsKey() {
    return this.key ?? "constituency";
  }

  /** Clears every entered share and any loaded forecast. */
  clear() {
    this.input.clear();
    this.forecast = null;
  }

  /** Stores one entered share. */
  setCell(regionKey, partyKey, share, exact = false, forecast = false) {
    if (!this.input.has(regionKey)) this.input.set(regionKey, new Map());
    this.input.get(regionKey).set(partyKey, { share, exact, ...(forecast && { forecast }) });
  }

  /** Removes one entered share, and the region's map once it is empty. */
  clearCell(regionKey, partyKey) {
    const cells = this.input.get(regionKey);
    if (cells?.delete(partyKey) && cells.size === 0) this.input.delete(regionKey);
  }

  /**
   * Returns one share to its baseline. Under a loaded forecast that is an entered share like any
   * other, as an empty cell would leave the forecast's swing in force.
   */
  resetCell(regionKey, partyKey) {
    if (!this.forecast) this.clearCell(regionKey, partyKey);
    else this.setCell(regionKey, partyKey, this.baseline.get(regionKey)?.get(partyKey) ?? 0);
  }

  /** @returns {ShareCell|undefined} */
  cell(regionKey, partyKey) {
    return this.input.get(regionKey)?.get(partyKey);
  }

  /** The entered share, else the whole-number baseline. */
  share(regionKey, partyKey) {
    return (
      this.cell(regionKey, partyKey)?.share ?? this.baseline.get(regionKey)?.get(partyKey) ?? 0
    );
  }

  /**
   * The entered share's swing in points from its baseline (see {@link ShareCell}), else 0. For a
   * `forecast` cell this is the change in the share shown, not the swing the projection uses.
   */
  swing(regionKey, partyKey) {
    const cell = this.cell(regionKey, partyKey);
    if (!cell) return 0;
    const baseline = cell.exact ? this.exactBaseline : this.baseline;
    const swing = cell.share - (baseline.get(regionKey)?.get(partyKey) ?? 0);
    return Math.abs(swing) < 1e-9 ? 0 : swing;
  }
}

/**
 * Abstract base for predict models. Owns the baseline election, the entered shares
 * (one store per ballot — see `Ballot`), and the projection entry point. Reads/writes go
 * through the currently active ballot, which `activeBallot()` exposes — FPTP has a single
 * ballot, AMS swaps between constituency and list ballots as the active tab changes.
 *
 * On each ballot either the aggregate row (e.g. England) or its member regions hold entered
 * shares, never both. Shares entered on the aggregate row swing every member region alike
 * until the regions are first shown; from then on the regions hold the shares, shown or
 * hidden, and the aggregate row is worked out from them.
 *
 * Subclasses implement parliament-specific row/column structure (regions, parties,
 * gridSections), the projection algorithm (`project`), and the ballot list. Everything
 * else — share reads/writes, swing computation, validation, serialize/deserialize, the
 * "load current forecast" flow — is shared.
 */
class PredictModel {
  /** Memoised region layout, both pure functions of the immutable grid config and the baseline
   * map's labels: `#sectionCache` maps a normalised regionKey to its grid section, `#rowsCache`
   * holds every row including the member regions a collapsed grid hides. */
  #sectionCache = new Map();
  #rowsCache = null;

  /**
   * Reads the baseline election, map topology, and region-label lookup from module-level
   * `state` rather than holding its own references. Callers MUST populate
   * `state.comparisonElectionData`, `state.mapData`, and `state.currentRegionLabelsByKey`
   * before constructing the model — the constructor's call to `buildBaselineShares` (in
   * subclasses) reads `this.baseSeats`, which resolves through `this.baselineElectionData`
   * → `state.comparisonElectionData.currentSeats`.
   *
   * @param {number|undefined} nextElectionYear - Display year (e.g. 2029) for "Predict YYYY" labels.
   * @param {object} config - The `predict` block from manifest.parliamentFeatures. Recognised keys:
   *   - `model` {'fptp'|'ams'} — class selector read by `predictModelClassFor` before
   *     construction; the model class itself does not consume this field.
   *   - `title` {string} — heading shown above the predict input grid (e.g. 'User Input
   *     (forecast swing rule)'). Read by dom.js via `model.title`; defaults to 'User Input'.
   *   - `modelledPartyKeys` {string[]} — parties carried through `buildBaselineShares` and
   *     `projectSeat`. Any party not in this list is folded into 'other', except under a loaded
   *     forecast, which moves every party it names by that party's own swing.
   *   - `swingRule` {{proportionalFallStart: number, proportionalFallFull: number} | null} —
   *     thresholds of the forecast's rule for large falls (see `SwingRule`). Used by the FPTP
   *     and AMS models. Omit / null = every swing adds the same points in each seat.
   *   - `aggregate` {{key: string, label?: string, excludeRegions?: string[]} | null} — synthetic
   *     aggregate-row config (see `#buildAggregateConfig`). Omit / null = no aggregate row.
   *   - `gridSections` {Array<SectionConfig>} — declarative grid layout. Each section has:
   *     `id`, `columnKeys`, optional `containsAggregate` (the section that renders the
   *     aggregate row + its member sub-rows when expanded), optional `extraRegionKeys`
   *     (non-aggregate regions that still belong here, e.g. Westminster's Scotland and
   *     Wales sit in GB), optional `regionKeys` (explicit non-aggregate regions, e.g.
   *     Westminster's NI), optional `blankRegionHeader` (rendering hint for dom.js).
   *   - `virtualColumns` {Object<string, Object<string, string>>} — maps a virtual column
   *     key (e.g. `'nat'`) to a per-region party lookup (e.g. `{ scotland: 'snp' }`).
   *     Resolved by `resolveColumnPartyKey`; regions without an entry produce a blank
   *     column (the virtual key is dropped from `parties(rk)`).
   *   - `virtualColumnMeta` {Object<string, {title?: string, swatchClass?: string}>} —
   *     presentation metadata for virtual columns, read by dom.js via `columnMeta` to render
   *     the header swatch + tooltip (e.g. `{ nat: { title: 'NAT (...)', swatchClass: '...' } }`).
   *   - `regionLabelOverrides` {Object<string, string>} — normalised regionKey → short
   *     display label for the predict grid (e.g. `{ northernireland: 'N Ireland' }`).
   *     Region rows fall back to their map label when no override is present.
   *   - `tabs` {Array<{key: string, label: string}>} — AMS-only ballot tabs (typically
   *     constituency + list). First entry's `key` is the initial `activeTab`.
   */
  constructor(nextElectionYear, config) {
    this.nextElectionYear = nextElectionYear;
    this.config = config || {};
    this.modelledPartyKeys = this.config.modelledPartyKeys || [];
    this.title = this.config.title || "User Input";
    this.aggregateConfig = PredictModel.#buildAggregateConfig(this.config.aggregate);
    this.virtualColumns = this.config.virtualColumns || {};
    this.virtualColumnMeta = this.config.virtualColumnMeta || {};
    this.regionLabelOverrides = this.config.regionLabelOverrides || {};
    this.gridSectionsConfig = this.config.gridSections || [];
    this.aggregateExpanded = false;
    /** @type {Ballot[]} populated by subclass constructors after super(). */
    this.ballots = [];
  }

  /** @returns {ElectionData} Baseline election the projection runs against. */
  get baselineElectionData() {
    return state.comparisonElectionData;
  }

  /** @returns {object} Topology JSON for the baseline map. */
  get baselineMapData() {
    return state.mapData;
  }

  /** @returns {Map<string, string>} regionKey → display label for the baseline map. */
  get regionLabelsByKey() {
    return state.currentRegionLabelsByKey;
  }

  /**
   * Builds the aggregate-row configuration from the manifest's `predict.aggregate` block.
   *
   * The aggregate is a synthetic region that lives only inside the predict model — it
   * doesn't exist in the data files. Its baseline shares are computed by summing every
   * `isMember` region's votes/turnout in `buildBaselineShares`; its row appears in the
   * grid courtesy of `buildRowsWithAggregate`. When the user enters values into the
   * aggregate row, `buildSwings` gives that swing to every member region, applying the
   * user's national-level intent to each of them.
   *
   * Westminster supplies `{ key: 'england', label: 'England', excludeRegions: ['scotland',
   * 'wales', 'northernireland'] }` so only English regions feed the aggregate. Holyrood
   * supplies `{ key: 'scotland', label: 'Scotland', excludeRegions: [] }` — every Holyrood
   * electoral region is Scottish, and `'scotland'` doesn't collide with any real region
   * key in the Holyrood map, so the synthetic aggregate is safe to key as `'scotland'`.
   *
   * @param {{key: string, label?: string, excludeRegions?: string[]} | null | undefined} aggCfg
   *   The manifest block, or absent.
   * @returns {{key: string, label: string, isMember: (rk: string) => boolean} | null}
   *   The frozen config, or null when the parliament has no aggregate (the rest of the
   *   predict pipeline treats null as "skip aggregate handling entirely").
   */
  static #buildAggregateConfig(aggCfg) {
    if (!aggCfg?.key) return null;
    const aggKey = normalizeRegionKey(aggCfg.key);
    const exclude = new Set((aggCfg.excludeRegions || []).map((rk) => normalizeRegionKey(rk)));
    return {
      key: aggKey,
      label: aggCfg.label || aggCfg.key,
      isMember: (rk) => {
        const k = normalizeRegionKey(rk);
        if (!k) return false;
        if (k === aggKey) return false;
        return !exclude.has(k);
      },
    };
  }

  /** @returns {Seat[]} Baseline seats (read-only reference). */
  get baseSeats() {
    return this.baselineElectionData.currentSeats;
  }

  /**
   * Computes every ballot's baseline from `seats`. Subclasses call this once their ballots
   * exist, and again if the seats they project from change.
   * @param {Seat[]} seats
   */
  setBaselineSeats(seats) {
    this.ballots.forEach((ballot) => {
      const ballotSeats = ballot.filterSeats(seats);
      const shareArgs = [ballotSeats, this.modelledPartyKeys, this.aggregateConfig];
      ballot.baseline = buildBaselineShares(...shareArgs);
      ballot.exactBaseline = buildRegionalShares(...shareArgs);
      ballot.turnouts = buildRegionalTurnouts(ballotSeats);
    });
  }

  /**
   * The parliament's rule for large falls, measured against one ballot's unrounded baseline.
   * @param {Ballot} ballot
   * @returns {SwingRule|null} Null when the config has no `swingRule`.
   */
  swingRuleFor(ballot) {
    if (!this.config.swingRule) return null;
    return { ...this.config.swingRule, regionalShares: ballot.exactBaseline };
  }

  /**
   * Returns the rows the grid shows: every row, less the aggregate's member regions while
   * they are hidden.
   * @returns {Array<object>}
   */
  regions() {
    return this.#allRows().filter((row) => this.aggregateExpanded || !row.isAggregateChild);
  }

  /** The rows of the aggregate's member regions, shown or hidden. */
  #memberRows() {
    return this.#allRows().filter((row) => row.isAggregateChild);
  }

  /**
   * Returns the manifest's grid sections walked to produce ordered region rows. For each
   * section in declared order:
   * - If the section has `containsAggregate` and the model has an aggregate config,
   *   prepends the aggregate row + every aggregate-member sub-row, alpha-sorted by label.
   * - Then appends each `extraRegionKeys` entry in declared order.
   * - Then appends each `regionKeys` entry in declared order.
   * Every emitted row is tagged with `section: section.id` so `gridSections()` can split
   * them into separate tables.
   * @returns {Array<object>}
   */
  #allRows() {
    if (this.#rowsCache) return this.#rowsCache;
    const labels = this.regionLabelsByKey;
    const allByNorm = new Map();
    Array.from(labels.entries()).forEach(([rk, label]) => {
      allByNorm.set(normalizeRegionKey(rk), { regionKey: rk, regionLabel: label });
    });

    const out = [];
    this.gridSectionsConfig.forEach((section) => {
      if (section.containsAggregate && this.aggregateConfig) {
        const subs = Array.from(allByNorm.values())
          .filter((r) => this.aggregateConfig.isMember(r.regionKey))
          .sort((a, b) => a.regionLabel.localeCompare(b.regionLabel));
        out.push(...this.buildRowsWithAggregate(subs, section.id));
      }
      const explicit = [...(section.extraRegionKeys || []), ...(section.regionKeys || [])];
      explicit.forEach((rk) => {
        const found = allByNorm.get(normalizeRegionKey(rk));
        if (found) out.push({ ...found, section: section.id });
      });
    });
    this.#rowsCache = out.map((r) => ({
      ...r,
      predictLabel: this.regionLabelOverrides[normalizeRegionKey(r.regionKey)] || r.regionLabel,
    }));
    return this.#rowsCache;
  }

  /**
   * Returns the columns to render for a region: the section's `columnKeys` with virtual
   * columns resolved to per-region parties (or dropped when blank).
   * @param {string} regionKey
   * @returns {string[]}
   */
  parties(regionKey) {
    const section = this.#sectionForRegion(regionKey);
    if (!section) return [];
    return section.columnKeys
      .map((k) => this.resolveColumnPartyKey(regionKey, k))
      .filter((k) => k !== null && k !== undefined);
  }

  /**
   * Resolves a section's column key to the actual party key for the given region. Plain
   * column keys pass through unchanged; keys present in `virtualColumns` are looked up by
   * normalised regionKey and may resolve to null (column blank for that region).
   * @param {string} regionKey
   * @param {string} columnKey
   * @returns {string|null}
   */
  resolveColumnPartyKey(regionKey, columnKey) {
    const virtual = this.virtualColumns[columnKey];
    if (!virtual) return columnKey;
    return virtual[normalizeRegionKey(regionKey)] || null;
  }

  /**
   * Presentation metadata for a virtual column (e.g. the 'nat' column that maps to SNP in
   * Scotland / Plaid Cymru in Wales). Returns `{ title, swatchClass }` so dom.js can render
   * a header swatch + tooltip without hardcoding a per-column branch; returns null for plain
   * party columns, which dom.js renders from `manifest.labelParty` / `colourParty` instead.
   * @param {string} columnKey
   * @returns {{title?: string, swatchClass?: string} | null}
   */
  columnMeta(columnKey) {
    return this.virtualColumnMeta[columnKey] || null;
  }

  /**
   * Builds the per-table grid sections rendered by dom.js. Driven entirely by
   * `gridSectionsConfig`; rows are partitioned from `regions()` by section id.
   * @returns {Array<object>}
   */
  gridSections() {
    const allRegions = this.regions();
    return this.gridSectionsConfig.map((section) => ({
      id: section.id,
      title: null,
      columnKeys: [...section.columnKeys],
      regions: allRegions.filter((r) => r.section === section.id),
      blankRegionHeader: !!section.blankRegionHeader,
    }));
  }

  /**
   * Returns the manifest section a given region belongs to. Resolution walks
   * `gridSectionsConfig` in declared order, matching on aggregate membership (incl. the
   * aggregate key itself), `extraRegionKeys`, then `regionKeys`. First match wins.
   * @param {string} regionKey
   * @returns {object|null}
   */
  #sectionForRegion(regionKey) {
    const rk = normalizeRegionKey(regionKey);
    if (this.#sectionCache.has(rk)) return this.#sectionCache.get(rk);
    let found = null;
    for (const section of this.gridSectionsConfig) {
      if (section.containsAggregate && this.aggregateConfig) {
        if (rk === this.aggregateConfig.key) {
          found = section;
          break;
        }
        if (this.aggregateConfig.isMember(rk)) {
          found = section;
          break;
        }
      }
      const explicits = [...(section.extraRegionKeys || []), ...(section.regionKeys || [])];
      if (explicits.some((k) => normalizeRegionKey(k) === rk)) {
        found = section;
        break;
      }
    }
    this.#sectionCache.set(rk, found);
    return found;
  }

  /**
   * Returns the active ballot. FPTP models have a single ballot, so the default
   * `this.ballots[0]` is correct; AMS overrides to pick by `activeTab`.
   * @returns {Ballot}
   */
  activeBallot() {
    return this.ballots[0];
  }

  /** Whether `regionKey` is the aggregate row. */
  #isAggregate(regionKey) {
    return this.aggregateConfig !== null && regionKey === this.aggregateConfig.key;
  }

  /** Whether the aggregate's member regions, rather than the aggregate row, hold the shares. */
  #regionsHoldShares(ballot) {
    return this.#memberRows().some((row) => ballot.input.has(row.regionKey));
  }

  /**
   * Enters a whole-number share on the active ballot. On an aggregate row whose regions hold
   * the shares, every region moves by the difference between the entered and the shown figure,
   * and is then fitted into 100, unless the entered figure takes the aggregate row itself over
   * 100: the row then reads as entered and {@link validate} refuses it. A row over 100 only
   * because its whole numbers round up, with no region over, is still accepted.
   */
  setShare(regionKey, partyKey, value) {
    const ballot = this.activeBallot();
    const share = roundShare(value);
    if (!this.#isAggregate(regionKey) || !this.#regionsHoldShares(ballot)) {
      ballot.setCell(regionKey, partyKey, share);
      return;
    }
    const change = share - this.getShare(regionKey, partyKey);
    if (change === 0) return;
    const total = this.#shownTotal(ballot, regionKey) + change;
    this.#memberRows().forEach((row) => {
      this.#moveRegion(ballot, row.regionKey, new Map([[partyKey, change]]));
    });
    if (!isOverLimit(total)) this.#fitRegions(ballot);
  }

  /**
   * Clears an entered share from the active ballot, returning that cell to baseline. Clearing
   * an aggregate row's cell returns the party to baseline in every member region too, and fits
   * the regions into 100 if that leaves the aggregate row within it.
   */
  clearShare(regionKey, partyKey) {
    const ballot = this.activeBallot();
    if (!this.#isAggregate(regionKey)) {
      ballot.resetCell(regionKey, partyKey);
      return;
    }
    ballot.clearCell(regionKey, partyKey);
    this.#memberRows().forEach((row) => {
      ballot.resetCell(row.regionKey, partyKey);
    });
    if (!isOverLimit(this.#shownTotal(ballot, regionKey))) this.#fitRegions(ballot);
  }

  /**
   * Moves a member region's shares by whole points, stopping at 0.
   * @param {Ballot} ballot
   * @param {string} regionKey
   * @param {Map<string, number>} changes - partyKey → points to add.
   */
  #moveRegion(ballot, regionKey, changes) {
    changes.forEach((change, partyKey) => {
      const exact = Boolean(ballot.cell(regionKey, partyKey)?.exact);
      const moved = Math.max(0, ballot.share(regionKey, partyKey) + change);
      ballot.setCell(regionKey, partyKey, moved, exact);
    });
  }

  /**
   * Fits the member regions into 100: where a region's shares pass that, its whole row
   * becomes exact shares scaled to total 100. A cell still on the forecast's swing stays on it:
   * seats are scaled to 100% anyway, so only the share shown changes.
   */
  #fitRegions(ballot) {
    this.#memberRows().forEach(({ regionKey }) => {
      if (!isOverLimit(this.#rowTotal(ballot, regionKey))) return;
      const exactShares = this.parties(regionKey).map((partyKey) => {
        const baseline = ballot.exactBaseline.get(regionKey)?.get(partyKey) ?? 0;
        return [partyKey, Math.max(0, baseline + ballot.swing(regionKey, partyKey))];
      });
      const total = exactShares.reduce((sum, [, share]) => sum + share, 0);
      const scale = Math.min(1, 100 / total);
      exactShares.forEach(([partyKey, share]) => {
        const forecast = Boolean(ballot.cell(regionKey, partyKey)?.forecast);
        ballot.setCell(regionKey, partyKey, share * scale, true, forecast);
      });
    });
  }

  /**
   * Hands the shares entered on the aggregate row over to its member regions: each region
   * takes the aggregate's swing on top of its own baseline, for the parties entered on the
   * aggregate row and not already in the region. Regions that would pass 100 are fitted into
   * it, unless the aggregate row is over 100 itself: that prediction stays over the limit
   * rather than becoming a different, accepted one. No-op when the aggregate row holds nothing.
   * @param {Ballot} ballot
   */
  #moveAggregateToRegions(ballot) {
    const aggregateKey = this.aggregateConfig?.key;
    const entered = ballot.input.get(aggregateKey);
    if (!entered) return;
    const overLimit = isOverLimit(this.#rowTotal(ballot, aggregateKey));
    this.#memberRows().forEach(({ regionKey }) => {
      const changes = new Map();
      entered.forEach((_cell, partyKey) => {
        if (ballot.cell(regionKey, partyKey)) return;
        changes.set(partyKey, ballot.swing(aggregateKey, partyKey));
      });
      this.#moveRegion(ballot, regionKey, changes);
    });
    ballot.input.delete(aggregateKey);
    if (!overLimit) this.#fitRegions(ballot);
  }

  /** Reads the whole-number share the grid shows on the active ballot (entered, else baseline). */
  getShare(regionKey, partyKey) {
    return Math.round(this.shareForBallot(this.activeBallot(), regionKey, partyKey));
  }

  /** Reads the whole-number baseline share for a region/party on the active ballot. */
  getBaseline(regionKey, partyKey) {
    return this.activeBallot().baseline.get(regionKey)?.get(partyKey) ?? 0;
  }

  /**
   * Reads a region/party share from a specific ballot, unrounded: the entered share, else the
   * baseline. A party entered in the member regions of an aggregate row reads there as the
   * aggregate's unrounded baseline plus the regions' swings averaged by turnout.
   */
  shareForBallot(ballot, regionKey, partyKey) {
    const rows = this.#isAggregate(regionKey) ? this.#memberRows() : [];
    if (!rows.some((row) => ballot.cell(row.regionKey, partyKey)))
      return ballot.share(regionKey, partyKey);
    let turnout = 0;
    let swungVotes = 0;
    rows.forEach((row) => {
      const regionTurnout = ballot.turnouts.get(row.regionKey) || 0;
      turnout += regionTurnout;
      swungVotes += regionTurnout * ballot.swing(row.regionKey, partyKey);
    });
    const baseline = ballot.exactBaseline.get(regionKey)?.get(partyKey) ?? 0;
    return Math.max(0, baseline + (turnout > 0 ? swungVotes / turnout : 0));
  }

  /** Adds up a row's shares as the whole numbers the grid shows. */
  #shownTotal(ballot, regionKey) {
    return this.parties(regionKey).reduce(
      (sum, partyKey) => sum + Math.round(this.shareForBallot(ballot, regionKey, partyKey)),
      0,
    );
  }

  /**
   * A row's total: its unrounded shares added up. An aggregate row worked out from its regions
   * adds up the whole numbers shown instead, so a row typed there has the same total once the
   * regions hold it; if only that rounding takes it past 100, and no region is over, it is 100.
   */
  #rowTotal(ballot, regionKey) {
    if (!this.#isAggregate(regionKey) || !this.#regionsHoldShares(ballot))
      return this.parties(regionKey).reduce(
        (sum, partyKey) => sum + this.shareForBallot(ballot, regionKey, partyKey),
        0,
      );
    const total = this.#shownTotal(ballot, regionKey);
    const regionOver = this.#memberRows().some((row) =>
      isOverLimit(this.#rowTotal(ballot, row.regionKey)),
    );
    return regionOver ? total : Math.min(100, total);
  }

  /**
   * Returns the implied 'other' share for a region (100 − the row's total), negative when the
   * row is over 100.
   */
  getOtherShare(regionKey) {
    return 100 - Math.round(this.#rowTotal(this.activeBallot(), regionKey));
  }

  /** Human-readable label for a ballot, used in validation messages. Default is the ballot key. */
  ballotLabel(ballot) {
    return ballot.key || "";
  }

  /**
   * Returns rows whose shares pass 100, checked across EVERY ballot — not just the active
   * tab — so a multi-ballot model can't slip an over-100% row past Submit on an inactive
   * ballot. An aggregate row worked out from its regions stands in for them while they are
   * hidden and it is over 100 itself; otherwise the regions are returned, hidden or not.
   * `total` is the row's true total. For multi-ballot models the offending ballot's label is
   * appended to the region label so the alert names the tab.
   */
  validate() {
    const invalid = [];
    const multiBallot = this.ballots.length > 1;
    this.ballots.forEach((ballot) => {
      const regionsHold = this.#regionsHoldShares(ballot);
      const aggregateOver =
        regionsHold &&
        !this.aggregateExpanded &&
        isOverLimit(this.#rowTotal(ballot, this.aggregateConfig.key));
      this.#allRows().forEach((row) => {
        if (row.isAggregate && regionsHold && !aggregateOver) return;
        if (row.isAggregateChild && aggregateOver) return;
        const total = this.#rowTotal(ballot, row.regionKey);
        if (!isOverLimit(total)) return;
        const regionLabel = multiBallot
          ? `${row.regionLabel} (${this.ballotLabel(ballot)})`
          : row.regionLabel;
        invalid.push({ ...row, regionLabel, total: Math.round(total) });
      });
    });
    return invalid;
  }

  /**
   * Builds a regionKey → partyKey → swing-pp map for every region with baseline seats. A
   * member region without shares of its own takes the aggregate row's swings. Zero swings are
   * dropped. Under a loaded forecast these are its swings, "others" and parties without a column
   * included, with the reader's own for each cell changed since. Subclasses call this once (FPTP)
   * or twice (AMS, for const and list passes) inside project().
   * @param {Ballot} ballot
   * @returns {Map<string, Map<string, number>>}
   */
  buildSwings(ballot) {
    if (ballot.forecast) return this.#forecastSwings(ballot);
    const aggregate = this.#regionsHoldShares(ballot) ? null : this.aggregateConfig;
    const swings = new Map();
    ballot.baseline.forEach((_shares, regionKey) => {
      const sourceKey = aggregate?.isMember(regionKey) ? aggregate.key : regionKey;
      const partyMap = new Map();
      ballot.input.get(sourceKey)?.forEach((_cell, partyKey) => {
        const swing = ballot.swing(sourceKey, partyKey);
        if (swing !== 0) partyMap.set(partyKey, swing);
      });
      if (partyMap.size > 0) swings.set(regionKey, partyMap);
    });
    return swings;
  }

  /** {@link buildSwings} for a ballot with a loaded forecast. */
  #forecastSwings(ballot) {
    const swings = new Map();
    ballot.forecast.baselineShares.forEach((_shares, regionKey) => {
      const partySwings = new Map(ballot.forecast.swings.get(regionKey));
      ballot.input.get(regionKey)?.forEach((cell, partyKey) => {
        if (!cell.forecast) partySwings.set(partyKey, ballot.swing(regionKey, partyKey));
      });
      swings.set(regionKey, partySwings);
    });
    return swings;
  }

  /**
   * Applies one ballot's swings to its seats, each with the forecast's own arithmetic when a
   * forecast is loaded.
   * @param {Ballot} ballot
   * @param {Seat[]} seats
   * @param {Map<string, Map<string, number>>} swings - From {@link buildSwings}.
   * @returns {Seat[]}
   */
  projectSeats(ballot, seats, swings) {
    const swingRule = this.swingRuleFor(ballot);
    if (!ballot.forecast)
      return seats.map((seat) => projectSeat(seat, swings, this.modelledPartyKeys, swingRule));
    return seats.map((seat) =>
      projectForecastSeat(
        seat,
        swings.get(normalizeRegionKey(seat.region)),
        ballot.forecast,
        swingRule,
      ),
    );
  }

  /** @returns {Seat[]} The projection with nothing entered: copies of the baseline seats. */
  startingSeats() {
    return this.baseSeats.map((seat) => cloneBaselineSeat(seat));
  }

  /**
   * Default projection: one pass over every baseline seat, driven by the active ballot and
   * following the `swingRule` when the parliament has one. Returns {@link startingSeats}
   * when no input differs from baseline (zero swings) and no forecast is loaded, so a model with
   * no user edits reproduces the published result exactly. Subclasses with a different electoral
   * system (e.g. AMS's constituency + D'Hondt list two-pass) override this.
   * @returns {Seat[]}
   */
  project() {
    const ballot = this.activeBallot();
    const swings = this.buildSwings(ballot);
    if (swings.size === 0) return this.startingSeats();
    return this.projectSeats(ballot, this.baseSeats, swings);
  }

  /**
   * Resets the model to its constructed-empty state: clears every ballot's input map
   * (in place, so references stay stable) and any loaded forecast, and resets the
   * aggregate-expanded flag.
   * Subclasses override to also reset their own non-ballot state (e.g. AMS's
   * `activeTab`), calling `super.reset()` to handle ballots + the aggregate flag.
   */
  reset() {
    this.aggregateExpanded = false;
    this.ballots.forEach((b) => {
      b.clear();
    });
  }

  /**
   * Builds the wire payload that gets base64url-encoded into the `?predict=` query param.
   * Returns '' when the model has no overrides, no aggregate-expanded flag AND no `t` or `f` in
   * `extra` — the empty payload is what suppresses the query param entirely.
   * @param {Array} overrides - Flat array from `collectOverrides`, shape depends on whether
   *   ballots have a `serializePrefix`.
   * @param {object} [extra] - Extra envelope keys: AMS's `h: 1` discriminator, `t`, the
   *   open tab when it is not the first, and `f`, a loaded forecast's swings.
   * @returns {string}
   */
  buildSerializedPayload(overrides, extra = {}) {
    const isEmpty = overrides.length === 0 && extra.t === undefined && extra.f === undefined;
    if (isEmpty && !this.aggregateExpanded) return "";
    return base64urlEncode(
      JSON.stringify({
        e: this.aggregateExpanded ? 1 : 0,
        r: overrides,
        ...extra,
      }),
    );
  }

  /**
   * Serializes every ballot's overrides into a URL-safe payload string. Each ballot
   * contributes entries tagged with its `serializePrefix` (null for single-ballot models,
   * `'c'`/`'l'` for AMS); `serializeExtra` lets subclasses add discriminator fields like
   * `{ h: 1 }`. A loaded forecast adds `f`, its swings for each ballot in order.
   * @returns {string}
   */
  serialize() {
    const overrides = this.ballots.flatMap((b) => this.collectOverrides(b));
    const extra = this.serializeExtra();
    if (this.ballots.some((b) => b.forecast)) extra.f = this.ballots.map(serializeForecast);
    return this.buildSerializedPayload(overrides, extra);
  }

  /** Override: extra envelope keys for `serialize()`. Default is empty. */
  serializeExtra() {
    return {};
  }

  /**
   * Loads a serialized payload into the ballot inputs. Subclasses override
   * `acceptsPayload` to reject payloads that don't match this model (e.g. AMS rejects
   * payloads without the `h:1` flag). Entry shape depends on whether the model uses
   * ballot prefixes — single-ballot models read `[r, p, v]`, multi-ballot models read
   * `[prefix, r, p, v]` and route via `ballotForPrefix`. A trailing 1 marks an exact share
   * (see {@link ShareCell}); without it the value is a typed whole number. A trailing 2 marks the
   * share shown for a cell still on the forecast's swing. A link with a forecast (`f`) loads it
   * first, and the entries are the cells changed since. A link without one, as made before
   * links held swings, is projected from its shares. Member regions load whether shown or hidden.
   * The caller checks the result with {@link validate}.
   * @param {string} payload
   */
  deserialize(payload) {
    const decoded = decodePredictPayload(payload);
    if (!decoded) return;
    if (!this.acceptsPayload(decoded)) return;
    this.deserializeExtra(decoded);
    this.aggregateExpanded = decoded.e === 1;
    this.#loadForecast(this.#readForecast(decoded.f));
    const validRegions = new Set(this.#allRows().map((r) => r.regionKey));
    const usesPrefixes = this.ballots.some((b) => b.serializePrefix !== null);
    // decoded.r comes from arbitrary (possibly hand-crafted) URL payloads; guard its shape and
    // each entry's, so neither can throw out of deserialize and break predict-view load.
    const entries = Array.isArray(decoded.r) ? decoded.r : [];
    entries.forEach((entry) => {
      if (!Array.isArray(entry)) return;
      let prefix = null;
      let regionKey;
      let partyKey;
      let value;
      let exactFlag;
      if (usesPrefixes) {
        [prefix, regionKey, partyKey, value, exactFlag] = entry;
      } else {
        [regionKey, partyKey, value, exactFlag] = entry;
      }
      if (typeof value !== "number") return;
      if (!validRegions.has(regionKey)) return;
      if (!this.parties(regionKey).includes(partyKey)) return;
      const ballot = this.ballotForPrefix(prefix);
      if (!ballot) return;
      if (exactFlag === 2) {
        if (ballot.cell(regionKey, partyKey)?.forecast)
          ballot.setCell(regionKey, partyKey, clampNumber(value, 0, 100), true, true);
        return;
      }
      // The aggregate row only ever holds typed shares.
      const exact = exactFlag === 1 && !this.#isAggregate(regionKey);
      const share = exact ? clampNumber(value, 0, 100) : roundShare(value);
      ballot.setCell(regionKey, partyKey, share, exact);
    });
    this.ballots.forEach((ballot) => {
      if (this.aggregateExpanded || this.#regionsHoldShares(ballot))
        this.#moveAggregateToRegions(ballot);
    });
  }

  /** Override: reads back the envelope keys `serializeExtra()` wrote. Default reads none. */
  deserializeExtra(_decoded) {}

  /** Override: returns true if the decoded payload is meant for this model. */
  acceptsPayload(_decoded) {
    return true;
  }

  /**
   * Picks the ballot a serialized entry routes to. Single-ballot models always pick
   * `ballots[0]`; multi-ballot models match by `serializePrefix`.
   * @param {string|null} prefix
   * @returns {Ballot|null}
   */
  ballotForPrefix(prefix) {
    if (prefix === null) return this.ballots[0] || null;
    return this.ballots.find((b) => b.serializePrefix === prefix) || null;
  }

  /**
   * Replaces every ballot's entered shares with a simulation's regional shares, as exact
   * shares ("Use current forecast"). Each ballot's `filterSeats` picks the seats it cares
   * about (FPTP passes through; AMS filters to constituency seats / deduped list seats). The
   * member regions carry the shares whether they are shown or hidden, never the aggregate row,
   * so each region keeps the forecast's own swing.
   *
   * With the forecast's swings the projection uses those, and gives the forecast's own seats.
   * Without them the swings are worked back from the shares, which clamping at 0 and scaling to
   * 100% have moved.
   * @param {Seat[]} simulationSeats
   * @param {Map<string, Map<string, Map<string, number>>>|null} [swings] - From
   *   {@link decodeForecastSwings}.
   */
  loadSimulationShares(simulationSeats, swings = null) {
    if (this.#loadForecast(swings)) return;
    this.ballots.forEach((ballot) => {
      ballot.clear();
      const seats = ballot.filterSeats(simulationSeats);
      buildRegionalShares(seats, this.modelledPartyKeys).forEach((shares, regionKey) => {
        this.parties(regionKey).forEach((partyKey) => {
          ballot.setCell(regionKey, partyKey, shares.get(partyKey) ?? 0, true);
        });
      });
    });
  }

  /**
   * Loads the forecast's swings on every ballot, replacing what was entered, and fills the grid
   * with the shares they give. Does nothing unless every ballot has swings and the parliament has
   * the forecast's rule for large falls.
   * @param {Map<string, Map<string, Map<string, number>>>|null} swingsByBallot
   * @returns {boolean} Whether the swings were loaded.
   */
  #loadForecast(swingsByBallot) {
    if (!this.config.swingRule) return false;
    if (!this.ballots.every((ballot) => swingsByBallot?.get(ballot.swingsKey)?.size)) return false;
    this.ballots.forEach((ballot) => {
      ballot.clear();
      const swings = swingsByBallot.get(ballot.swingsKey);
      const partyKeys = new Set([...swings.values()].flatMap((row) => [...row.keys()]));
      const seats = ballot.filterSeats(this.baseSeats);
      const counted = seats.map((seat) => ({ ...seat, votes: votesAsForecast(seat, partyKeys) }));
      const seatParties = counted.flatMap((seat) => Object.keys(seat.votes));
      ballot.forecast = {
        swings,
        partyKeys,
        baselineShares: buildRegionalShares(counted, [...new Set([...seatParties, ...partyKeys])]),
        shares: new Map(),
      };
      const projected = this.projectSeats(ballot, seats, swings);
      ballot.forecast.shares = buildRegionalShares(projected, this.modelledPartyKeys);
      ballot.forecast.shares.forEach((shares, regionKey) => {
        this.parties(regionKey).forEach((partyKey) => {
          ballot.setCell(regionKey, partyKey, shares.get(partyKey) ?? 0, true, true);
        });
      });
    });
    return true;
  }

  /**
   * Reads a link's `f` (see {@link serializeForecast}) back into {@link #loadForecast}'s shape.
   * It comes from an arbitrary URL, so anything malformed or unknown makes it null.
   * @param {unknown} raw
   * @returns {Map<string, Map<string, Map<string, number>>>|null}
   */
  #readForecast(raw) {
    if (!Array.isArray(raw) || raw.length !== this.ballots.length) return null;
    const known = new Set([
      OTHERS_PARTY,
      ...this.modelledPartyKeys,
      ...Object.keys(manifest.partiesByKey),
      ...this.baseSeats.flatMap((seat) => Object.keys(seat.votes || {})),
    ]);
    const swingsByBallot = new Map();
    for (const [index, ballot] of this.ballots.entries()) {
      const { p: partyKeys, r: rows } = raw[index] || {};
      if (!Array.isArray(partyKeys) || !partyKeys.every((key) => known.has(key))) return null;
      if (!rows || typeof rows !== "object") return null;
      const isRow = (row) =>
        Array.isArray(row) &&
        row.length === partyKeys.length &&
        row.every((swing) => typeof swing === "number" && Math.abs(swing) <= 100);
      const swings = new Map();
      for (const regionKey of ballot.baseline.keys()) {
        if (this.#isAggregate(regionKey)) continue;
        const row = Array.isArray(rows) ? rows : (rows[regionKey] ?? partyKeys.map(() => 0));
        if (!isRow(row)) return null;
        swings.set(regionKey, new Map(partyKeys.map((key, i) => [key, row[i]])));
      }
      swingsByBallot.set(ballot.swingsKey, swings);
    }
    return swingsByBallot;
  }

  /** Returns every ballot's input map — a convenience accessor for callers that need to
   * inspect all ballots' entries at once (e.g. asserting every input is empty after reset). */
  inputMaps() {
    return this.ballots.map((b) => b.input);
  }

  /**
   * Shows or hides the aggregate's member regions in the grid. No-ops when no aggregate is
   * configured or the flag already matches.
   *
   * Showing: any shares entered on the aggregate row move, on every ballot, to the regions,
   * each taking its own baseline plus the aggregate's swing, so each shows its own prediction
   * and the projected map stays put. It moves only where a region can't take the whole swing:
   * a share that would fall below 0 stops there, and a region that would pass 100 is scaled
   * back to 100 (see `#fitRegions`), so an accepted prediction stays valid.
   *
   * Hiding changes only what the grid shows: the regions keep their shares, and the aggregate
   * row goes on showing what they add up to.
   *
   * @param {boolean} expanded - True to show sub-regions, false to hide them.
   * @returns {void}
   */
  setAggregateExpanded(expanded) {
    if (!this.aggregateConfig) return;
    if (expanded === this.aggregateExpanded) return;
    if (expanded) {
      this.ballots.forEach((ballot) => {
        this.#moveAggregateToRegions(ballot);
      });
    }
    this.aggregateExpanded = expanded;
  }

  /**
   * Walks a ballot's entered shares and emits override entries for `serialize()`, one per
   * party share. Left out, as they read the same once reopened: typed shares equal to the
   * baseline, and rows where no party swings. With a forecast loaded, only the cells that differ
   * from it are written.
   *
   * Output shape, routed back to the ballot by `deserialize`:
   * - Single-ballot (e.g. FPTP): `[regionKey, partyKey, value]`.
   * - Multi-ballot (e.g. AMS): `[prefix, regionKey, partyKey, value]` where prefix is `'c'`
   *   (constituency) or `'l'` (list).
   * An exact share is written to four decimals, enough for a reopened link to give the same
   * seats (at two, a close seat can change hands), and followed by a 1, or by a 2 if the cell is
   * still on the forecast's swing and only the share shown has been scaled.
   *
   * @param {Ballot} ballot
   * @returns {Array<Array<string|number>>}
   */
  collectOverrides(ballot) {
    const overrides = [];
    const prefix = ballot.serializePrefix === null ? [] : [ballot.serializePrefix];
    if (ballot.forecast) {
      ballot.input.forEach((cells, regionKey) => {
        const loaded = ballot.forecast.shares.get(regionKey);
        cells.forEach(({ share, exact, forecast }, partyKey) => {
          if (forecast && share === (loaded?.get(partyKey) ?? 0)) return;
          const value = exact ? [Number(share.toFixed(4)), forecast ? 2 : 1] : [share];
          overrides.push([...prefix, regionKey, partyKey, ...value]);
        });
      });
      return overrides;
    }
    ballot.input.forEach((cells, regionKey) => {
      const swings = (partyKey) => ballot.swing(regionKey, partyKey) !== 0;
      if (![...cells.keys()].some(swings)) return;
      cells.forEach(({ share, exact }, partyKey) => {
        if (exact) overrides.push([...prefix, regionKey, partyKey, Number(share.toFixed(4)), 1]);
        else if (swings(partyKey)) overrides.push([...prefix, regionKey, partyKey, share]);
      });
    });
    return overrides;
  }

  /**
   * Helper for `#allRows()`: assembles the aggregate row + its sub-region children into a
   * single ordered list. Rows that don't feed the aggregate (e.g. Westminster's Scotland /
   * Wales / NI) are appended by the caller.
   *
   * Output ordering:
   * - Always starts with one row tagged `isAggregate: true`, carrying the configured
   *   `regionKey` / `regionLabel` / `section`.
   * - Every input sub-row follows (in the order provided), tagged `isAggregateChild: true`;
   *   `regions()` leaves these out while they are hidden. dom.js uses both flags to render
   *   the Show/Hide toggle button on the aggregate and the indented child styling.
   *
   * Returns `subRows` unchanged when `aggregateConfig` is null — a parliament without
   * an aggregate just renders its sub-rows directly.
   *
   * @param {Array<{regionKey: string, regionLabel: string}>} subRows - Sub-region rows
   *   that feed the aggregate (the caller has already filtered via `aggregateConfig.isMember`).
   * @param {string} sectionKey - Section tag applied to all rows so `gridSections` can
   *   split them into separate tables.
   * @returns {Array<object>} Ordered rows ready for dom.js to render.
   */
  buildRowsWithAggregate(subRows, sectionKey) {
    if (!this.aggregateConfig) return subRows;
    return [
      {
        regionKey: this.aggregateConfig.key,
        regionLabel: this.aggregateConfig.label,
        isAggregate: true,
        section: sectionKey,
      },
      ...subRows.map((r) => ({ ...r, isAggregateChild: true, section: sectionKey })),
    ];
  }
}

/**
 * FPTP predict: single-ballot swing model. Used by Westminster (GB regions with an England
 * aggregate + NI), the US House and the US presidency, but the class is system-driven, not
 * parliament-driven — any pure first-past-the-post layout can use it. Grid layout, columns,
 * virtual columns, and aggregate handling all come from the manifest's `predict` config.
 *
 * A swing adds the same points in every seat of its region. A parliament whose config has a
 * `swingRule` (Westminster) shares out large falls as its forecast does.
 *
 * Inherits `project()`, `serialize` / `deserialize`, and `loadSimulationShares` from
 * `PredictModel`; only needs to supply the ballot.
 */
export class FPTPPredict extends PredictModel {
  constructor(nextElectionYear, config) {
    super(nextElectionYear, config);
    this.ballots = [new Ballot()];
    this.setBaselineSeats(this.baseSeats);
  }
}

/**
 * AMS (Additional Member System) predict: two-ballot model. Pass 1 projects constituency
 * seats as FPTP does, `swingRule` included; Pass 2 runs per-region D'Hondt list allocation, seeded
 * with the pass-1 constituency wins so the list tops up under-represented parties. Used
 * by Holyrood today; the class is system-driven, so any AMS / MMP layout (Welsh Senedd,
 * London Assembly) can reuse it.
 *
 * The `swingRule` applies to both ballots, each against its own baseline. A list seat carries its
 * region's whole vote, so there every fall comes out flat, as in the forecast.
 *
 * Holds two ballots — constituency and list — and an `activeTab` that selects which one
 * the grid reads/writes. `project()` runs both passes regardless of the active tab.
 */
export class AMSPredict extends PredictModel {
  constructor(nextElectionYear, config) {
    super(nextElectionYear, config);
    this.tabs = this.config.tabs || [];
    this.activeTab = this.#firstTab;
    this.ballots = [
      new Ballot({
        key: "constituency",
        serializePrefix: "c",
        filterSeats: (seats) => seats.filter((s) => !Seat.isList(s)),
      }),
      new Ballot({
        key: "list",
        serializePrefix: "l",
        // Each list seat in a region carries the full regional list total duplicated, so
        // dedupe by region before computing shares.
        filterSeats: dedupeListSeatsByRegion,
      }),
    ];
    this.setBaselineSeats(this.baseSeats);
  }

  get #firstTab() {
    return this.tabs[0]?.key || "constituency";
  }

  activeBallot() {
    return this.ballots.find((b) => b.key === this.activeTab) || this.ballots[0];
  }

  /**
   * Switches the active ballot tab. Subsequent share reads/writes route to the matching
   * ballot.
   *
   * Validates `tab` against the manifest's `predict.tabs` list and silently no-ops on
   * unknown keys — guards against a bad URL fragment or stray caller. `project()` runs
   * both ballot passes regardless of the active tab, so switching tabs is purely a UI
   * concern: it doesn't trigger a re-projection on its own.
   *
   * @param {string} tab - Ballot key from `this.tabs[].key` (e.g. `'constituency'`, `'list'`).
   * @returns {void}
   */
  setActiveTab(tab) {
    if (!this.tabs.some((t) => t.key === tab)) return;
    this.activeTab = tab;
  }

  reset() {
    super.reset();
    this.activeTab = this.#firstTab;
  }

  acceptsPayload(decoded) {
    return decoded.h === 1;
  }

  serializeExtra() {
    return this.activeTab === this.#firstTab ? { h: 1 } : { h: 1, t: this.activeTab };
  }

  /** Opens the link's tab: the first one when the link names none, or one that doesn't exist. */
  deserializeExtra(decoded) {
    this.activeTab = this.#firstTab;
    this.setActiveTab(decoded.t);
  }

  ballotLabel(ballot) {
    return this.tabs.find((t) => t.key === ballot.key)?.label || ballot.key || "";
  }

  project() {
    const [constBallot, listBallot] = this.ballots;
    const constSwings = this.buildSwings(constBallot);
    const listSwings = this.buildSwings(listBallot);
    // Zero-swing short-circuit: with no inputs the user expects the published baseline
    // result exactly. Re-running D'Hondt on the baseline data can produce a mathematically
    // valid but different allocation when the source data wasn't itself a clean D'Hondt
    // recomputation (e.g. the "2021 Election (2026 boundaries)" file preserves the historical
    // 2021 list winners rather than re-allocating under the new region structure).
    if (constSwings.size === 0 && listSwings.size === 0) return this.startingSeats();
    const constBase = this.baseSeats.filter((s) => !Seat.isList(s));
    const listBase = this.baseSeats.filter((s) => Seat.isList(s));

    // Pass 1: project constituency seats with FPTP swing.
    const projectedConst = this.projectSeats(constBallot, constBase, constSwings);

    // Group constituency wins by region to seed the D'Hondt divisors.
    const constWinsByRegion = new Map();
    projectedConst.forEach((seat) => {
      const rk = normalizeRegionKey(seat.region);
      if (!constWinsByRegion.has(rk)) constWinsByRegion.set(rk, new Map());
      const wins = constWinsByRegion.get(rk);
      if (seat.winner) wins.set(seat.winner, (wins.get(seat.winner) || 0) + 1);
    });

    // Pass 2: D'Hondt list allocation per region, topping up the constituency wins.
    // List votes only move when the user edits the list ballot. Editing only the constituency
    // ballot still changes the list allocation — but indirectly, via the updated constituency
    // wins that seed each region's D'Hondt divisors (constWinsByRegion below) — not by applying
    // constituency-ballot swings (computed against the constituency baseline) to list votes,
    // which would conflate two different ballots' baselines.
    const projectedList = this.#allocateListSeats(listBase, listSwings, constWinsByRegion);

    return [...projectedConst, ...projectedList];
  }

  /**
   * Projects the regional list seats and runs D'Hondt allocation per region (AMS pass 2).
   * Each region's list seats share an identical regional vote total (the source data duplicates
   * it across every list seat), so the divisor pool is read from the first projected seat in the
   * region; constituency wins from pass 1 seed the divisor so the list tops up under-represented
   * parties. "Others" keeps its votes but wins no seat. Returns one `Seat` per input list seat,
   * in region order, each carrying its allocated winner (or null when the region had fewer
   * parties that can win than seats). See {@link assignListWinners} for which seat each party gets.
   * @param {Seat[]} listBase - The baseline list seats (all regions).
   * @param {Map<string, Map<string, number>>} listSwings - Swing map for the list ballot.
   * @param {Map<string, Map<string, number>>} constWinsByRegion - normalised regionKey →
   *   (partyKey → constituency wins), used to seed each region's D'Hondt divisors.
   * @returns {Seat[]}
   */
  #allocateListSeats(listBase, listSwings, constWinsByRegion) {
    const listByRegion = new Map();
    listBase.forEach((s) => {
      const rk = normalizeRegionKey(s.region);
      if (!rk) return;
      if (!listByRegion.has(rk)) listByRegion.set(rk, []);
      listByRegion.get(rk).push(s);
    });

    const listBallot = this.ballotForPrefix("l");
    const projectedList = [];
    listByRegion.forEach((regionListSeats, rk) => {
      const projectedRegionList = this.projectSeats(listBallot, regionListSeats, listSwings);
      // List seats in a region share identical totals (each seat duplicates the regional vote);
      // accumulate from the first seat only.
      const voteSumByParty = new Map();
      const firstProj = projectedRegionList[0];
      Object.entries(firstProj?.votes || {}).forEach(([partyKey, voteCount]) => {
        if (partyKey === NO_LIST_SEAT_PARTY) return;
        voteSumByParty.set(partyKey, Number(voteCount || 0));
      });
      const winners = dhondtAllocate(
        voteSumByParty,
        regionListSeats.length,
        constWinsByRegion.get(rk) || new Map(),
      );
      const seatWinners = assignListWinners(regionListSeats, winners);
      projectedRegionList.forEach((proj, idx) => {
        projectedList.push(new Seat({ ...proj, winner: seatWinners[idx] }));
      });
    });
    return projectedList;
  }
}

/**
 * Senate predict: FPTP uniform swing over the ~34 seats of the class up next (Class 3 in
 * 2028, swung from its 2022 baseline), with a toggle between two output views that share one swing input:
 *   - 'seatsup' → the projected contested seats, rendered as a normal seats-up map.
 *   - 'chamber' → those projected winners merged into the full 100-member Senate — the
 *     carried-over senators of the other two classes, taken from the chamber snapshot —
 *     rendered as a multi-member composition like the Current Senate page.
 *
 * Two mapMode lists move seats off the field's baseline. States holding a special election
 * this cycle contest a seat off the regular class, listed in `senateSpecialElections`; the
 * controller loads their separate baseline and adds them via `setSpecialSeats`, so both views
 * cover the full field. Seats of the regular class whose last contest was a special since the
 * class last voted (Florida and Ohio, filled at 2026 specials, in 2028) are listed in
 * `senateBaselineOverrides`; the controller loads those baselines and swaps them in via
 * `setBaselineOverrides`.
 *
 * The chamber snapshot (senate-current.json: all 100 members with their permanent class) is
 * fetched by the controller and handed in via `setChamberSeats` before the first projection,
 * so the model itself stays DOM-free and does no I/O. Both views run off the one swing ballot;
 * the tabs only switch which output is built, so `reprojectOnTabChange` tells predict-view to
 * re-run the projection (repainting the map) on a tab switch rather than just the input grid.
 */
export class SenatePredict extends FPTPPredict {
  constructor(nextElectionYear, config) {
    super(nextElectionYear, config);
    this.tabs = config.tabs || [
      { key: "seatsup", label: "Seats up" },
      { key: "chamber", label: "Full Senate" },
    ];
    this.activeTab = this.tabs[0].key;
    this.reprojectOnTabChange = true;
    /** @type {Seat[]} Full 100-member chamber snapshot; empty until the controller loads it. */
    this.chamberSeats = [];
    /** @type {Map<string, number>} seat lookup key → the class contested at a special election
     * there this cycle. Populated by `setSpecialSeats`; seats absent from it contest the regular class. */
    this.specialClassBySeat = new Map();
    /** @type {number|null} The class the regular election contests, resolved from the map's class
     * cycle; null when the map carries none (the chamber view then replaces only specials). */
    this.regularClass = regularSenateClass(nextElectionYear);
    // Snapshot the projection baseline (the class's baseline seats, currently in comparisonElectionData)
    // so projecting stays independent of comparisonElectionData — which the controller repoints at
    // the current chamber for the full-Senate view's delta column. Ballot swing baselines were
    // already computed off the same seats in super(), so this only decouples the *projection* source.
    // `baseSeats` returns it from here on.
    this.projectionBase = state.comparisonElectionData?.currentSeats
      ? [...state.comparisonElectionData.currentSeats]
      : [];
  }

  /** @returns {Seat[]} The contested seats once snapshotted in `projectionBase`. */
  get baseSeats() {
    return this.projectionBase?.length ? this.projectionBase : super.baseSeats;
  }

  /**
   * Receives the full chamber snapshot (senate-current seats) from the controller. Called
   * once after construction, before the first projection.
   * @param {Seat[]} seats
   */
  setChamberSeats(seats) {
    this.chamberSeats = Array.isArray(seats) ? seats : [];
  }

  /**
   * Adds the seats contested at a special election to the projection. A special contests a
   * seat off its class's normal cycle (Ohio's and Florida's Class-3 seats in 2026), so its
   * baseline row comes from a different election than the regular class's — the controller
   * fetches those baselines and hands the seats in here, once, before the first projection.
   *
   * The seats join `projectionBase` (so they are projected and appear in the seats-up view and
   * its comparison), and the ballot baseline is recomputed over the enlarged base so the input
   * grid's regional starting shares include them. `specials` records each seat's contested
   * class for the chamber merge; a seat whose baseline failed to load is inert there, because the
   * merge only replaces a member when the seat actually has a projected winner.
   * @param {Seat[]} seats - Baseline seats for the special contests.
   * @param {Array<{seat: string, class?: number}>} specials - The mapMode's special entries.
   */
  setSpecialSeats(seats, specials) {
    (Array.isArray(specials) ? specials : []).forEach((special) => {
      const seatKey = seatLookupKey(special?.seat || "");
      if (seatKey) this.specialClassBySeat.set(seatKey, Number(special?.class) || 2);
    });
    const known = new Set(this.projectionBase.map((seat) => seatLookupKey(seat.seat)));
    const added = (Array.isArray(seats) ? seats : []).filter((seat) => {
      const seatKey = seatLookupKey(seat?.seat || "");
      if (!seatKey || known.has(seatKey)) return false;
      known.add(seatKey);
      return true;
    });
    if (!added.length) return;
    this.projectionBase = [...this.projectionBase, ...added];
    this.setBaselineSeats(this.projectionBase);
  }

  /**
   * Swaps in the baseline rows of seats whose last contest was a different election from the
   * regular class's: a seat filled at an off-cycle special since the class last voted swings
   * from that special's result, not from the class baseline. Each seat replaces the same-named
   * seat in `projectionBase`; a seat with no counterpart there is ignored (it is not in the
   * contested field), so a failed or partial load leaves the regular baseline in place. The
   * ballot baseline is recomputed over the amended base so the input grid's regional starting
   * shares follow.
   * @param {Seat[]} seats - Baseline seats from the overriding elections.
   */
  setBaselineOverrides(seats) {
    const replacementByKey = new Map();
    (Array.isArray(seats) ? seats : []).forEach((seat) => {
      const seatKey = seatLookupKey(seat?.seat || "");
      if (seatKey && !replacementByKey.has(seatKey)) replacementByKey.set(seatKey, seat);
    });
    if (!this.projectionBase.some((seat) => replacementByKey.has(seatLookupKey(seat.seat)))) return;
    this.projectionBase = this.projectionBase.map(
      (seat) => replacementByKey.get(seatLookupKey(seat.seat)) ?? seat,
    );
    this.setBaselineSeats(this.projectionBase);
  }

  /** True when the active view is the full-chamber composition (rendered multi-member). */
  isMultiMemberView() {
    return this.activeTab === "chamber";
  }

  /** Records the active output view. Unknown keys no-op (guards a stray URL fragment). */
  setActiveTab(tab) {
    if (!this.tabs.some((t) => t.key === tab)) return;
    this.activeTab = tab;
  }

  reset() {
    super.reset();
    this.activeTab = this.tabs[0].key;
  }

  /**
   * The seats the display comparison (the vote-totals ± / gains column) should run against for the
   * active view: the current chamber snapshot for the full-Senate composition — so ± reads as the
   * net change vs today's Senate — else the projection baseline for the seats-up view (gains
   * vs that baseline). The controller assigns the result to `state.comparisonElectionData` each projection.
   * @returns {Seat[]}
   */
  comparisonSeatsForView() {
    return this.activeTab === "chamber" && this.chamberSeats.length
      ? this.chamberSeats
      : this.projectionBase;
  }

  /**
   * Projects the contested seats (the cycle's class, plus any specials) with uniform swing — the
   * baseline is exactly those states, snapshotted in `projectionBase` so the projection is independent of the
   * repointed comparison — then either returns them (seats-up view) or folds their winners into
   * the full 100-member chamber snapshot (chamber view). Both run off the same swing input.
   * @returns {Seat[]}
   */
  project() {
    const projectedContested = super.project();
    if (this.activeTab !== "chamber") return projectedContested;
    return buildSenateChamber(
      this.chamberSeats,
      projectedContested,
      this.specialClassBySeat,
      this.regularClass,
    );
  }
}

// Six decimals of a point: at that size a rounded swing can't be expected to move a seat.
const LINK_SWING_DECIMALS = 6;

/**
 * Writes one ballot's loaded forecast swings for a link: `{p, r}`, where `p` lists the party keys
 * and `r` holds the swings in the same order. `r` is a single row when every region has the same
 * swings, as Holyrood's do, else a row by region key, leaving out regions with no swing.
 * @param {Ballot} ballot
 * @returns {{p: string[], r: number[]|Object<string, number[]>}}
 */
function serializeForecast({ forecast }) {
  const partyKeys = [...forecast.partyKeys];
  const rows = [...forecast.shares.keys()].map((regionKey) => {
    const swings = forecast.swings.get(regionKey);
    const row = partyKeys.map((key) =>
      Number((swings?.get(key) ?? 0).toFixed(LINK_SWING_DECIMALS)),
    );
    return [regionKey, row];
  });
  const first = rows[0]?.[1] ?? [];
  const isUniform = rows.every(([, row]) => row.every((swing, i) => swing === first[i]));
  return {
    p: partyKeys,
    r: isUniform ? first : Object.fromEntries(rows.filter(([, row]) => row.some(Boolean))),
  };
}

function decodePredictPayload(payload) {
  const raw = String(payload || "").trim();
  if (!raw) return null;
  const json = base64urlDecode(raw);
  if (!json) return null;
  try {
    return JSON.parse(json);
  } catch {
    return null;
  }
}

/**
 * Resolves the predict model class for a parliament from its `predict.model` config field.
 * Returns null when the parliament has no predict block (predict feature disabled).
 * @param {string} parliament - Parliament key.
 * @returns {typeof PredictModel | null}
 */
export function predictModelClassFor(parliament) {
  const config = manifest.parliamentConfig(parliament).predict;
  if (!config?.model) return null;
  if (config.model === "fptp") return FPTPPredict;
  if (config.model === "ams") return AMSPredict;
  if (config.model === "senate") return SenatePredict;
  return null;
}
