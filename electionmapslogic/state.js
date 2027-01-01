// Shared mutable state for the electionmaps application.
// All modules import these objects and mutate their properties directly.
// A single shared object reference means every importer sees the same state.

import * as d3 from "../site/vendor/d3.v7.esm.js";
import {
  normalizeRegionKey,
  formatInt,
  formatPct,
  formatSigned,
  seatLookupKey,
  getRegionLabel,
  clampNumber,
  DEFAULT_PARTY_COLOUR,
} from "./utils.js";
import { fetchJson } from "./files.js";
import { decodeSeatUncertainty } from "./uncertainty.js";

// Colour for a "split" seat — a multi-member seat whose members are from different parties.
// A distinct purple from the Independent party colour so the two don't blur.
const SPLIT_COLOUR = "#7d3c98";

// Optional per-page config a host HTML may set before the engine loads (window.MAPS_PAGE); no
// page sets it today. Its only field is a data-path override; everything else comes from the
// page's own manifest (<page>/data/map-modes.json), the source of truth for the brand
// (misc.title), parliament tabs (misc.parliamentTabs) and landing election (defaultElection).
// Unset => defaults.
//   dataBase?: string           — base path for data fetches (default 'data')
export const page = (typeof window !== "undefined" && window.MAPS_PAGE) || {};

// The active election's mapMode config, resolved from the manifest via the current election.
// Use this (not state.mapConfig) where config is needed before render — e.g. when an
// ElectionSummary builds its subtitle during data load, state.mapConfig is not yet assigned.
export function activeMapMode() {
  return manifest.mapModes?.[String(state.currentElection?.mapId)] || {};
}

/**
 * Whether the current view is a saved model run in a parliament with stored simulations: its
 * hung-parliament subtitle then uses its own wording. Judged on the manifest rather than on the
 * summary file, which loads later, so the line never changes under the reader.
 * @returns {boolean}
 */
function leadsWithMapCount() {
  return (
    state.view === "election" &&
    Boolean(state.currentElection?.model) &&
    Boolean(manifest.parliamentConfig(state.currentParliament).uncertaintyDataPath)
  );
}

/**
 * Whether the per-seat comparison controls — the "vote share change" choropleth option and
 * the Gains filter — should be hidden for the current election. Both need matching seat keys
 * across the compared cycles, so they are suppressed for referendums (no per-seat swing), for
 * elections compared by totals only ({@link AppState#comparesTotalsOnly}) and for maps whose
 * mapMode sets `seatComparison: false` (aggregate-only comparison, for maps whose seats are
 * redrawn between cycles; no current map sets it). The aggregate vote-totals delta columns are
 * unaffected — they key off comparison-data presence, not this flag, except that a totals-only
 * election also drops them under any filter but the region one.
 * Absent flag ⇒ shown.
 *
 * Predict view is exempt from both of the last two: a projection always runs against a
 * same-cycle baseline on the same map (identical seats), so per-seat gains are meaningful there
 * even where the historical comparison crosses a boundary change. Referendums stay suppressed regardless.
 * @returns {boolean}
 */
export function seatComparisonHidden() {
  if (state.isReferendumType) return true;
  if (state.view === "predict") return false;
  if (state.comparesTotalsOnly) return true;
  return activeMapMode().seatComparison === false;
}

// ─── Manifest ─────────────────────────────────────────────────────────────────

class Manifest {
  constructor() {
    this.elections = [];
    this.defaultElection = null;
    this.mapModes = {};
    this.parliamentFeatures = {};
    this.parties = [];
    // Canonical aliases for non-standard string party keys in legacy / external data, keyed by
    // the alphanumeric-normalised form (manifest-driven, jurisdiction-specific). Applied by
    // resolvePartyRef; modern pf-results-v4 data uses integer party ids and skips this.
    this.partyKeyAliases = {};
    this.files = {};
    this.misc = {};
    this.partiesByKey = {};
    this.partiesById = new Map();
    this.regionsById = new Map();
    this.regionsByMapId = {};
  }

  /**
   * Populates the manifest from raw JSON data and hydrates lookup maps.
   * @param {object} data - Raw manifest object from map-modes.json.
   * @returns {void}
   */
  init(data) {
    Object.assign(this, data);
    this.#hydrate();
  }

  /**
   * Normalises missing manifest fields and populates party and region lookup maps
   * from the manifest's top-level `parties` array and per-map `regions` in `mapModes`.
   * @returns {void}
   */
  #hydrate() {
    this.mapModes ??= {};
    this.parliamentFeatures ??= {};
    this.parties ??= [];
    this.partyKeyAliases ??= {};
    this.files ??= {};
    this.files.elections ??= {};
    this.files.elections.mapsById ??= {};
    this.files.elections.electionsById ??= {};
    this.files.meta ??= {};

    // manifest.partiesByKey — plain object keyed by party.key string (e.g. "labour").
    // Used for display lookups: name and colour given a key already known from seat data.
    // manifest.partiesById — Map keyed by numeric party.id from the DB.
    // Used during data normalisation to resolve raw [partyId, votes] pairs into party keys.
    this.partiesByKey = {};
    this.partiesById = new Map();
    this.parties.forEach((party) => {
      const id = Number(party?.id);
      if (!Number.isFinite(id)) return;
      this.partiesById.set(id, party);
      const key = party?.key;
      if (key && !this.partiesByKey[key]) this.partiesByKey[key] = party;
    });

    // manifest.regionsById — Map keyed by numeric region.id.
    // Used during seat normalisation to resolve a region ID to its normalised key string.
    // manifest.regionsByMapId — plain object keyed by mapId string.
    // Used to build per-election region label lookups for the filter UI.
    this.regionsById = new Map();
    this.regionsByMapId = {};
    Object.entries(this.mapModes).forEach(([mapId, mapMode]) => {
      const regionRows = mapMode.regions || [];
      this.regionsByMapId[mapId] = regionRows;
      regionRows.forEach((region) => {
        const id = Number(region?.id);
        if (!Number.isFinite(id)) return;
        this.regionsById.set(id, normalizeRegionKey(region?.name || ""));
      });

      if (!Array.isArray(mapMode.voteTotalsViews) || mapMode.voteTotalsViews.length === 0) {
        mapMode.voteTotalsViews = [{ id: "all", label: "All" }];
      }
    });
  }

  /**
   * Returns the manifest election entry for the given id, or undefined if not found.
   * @param {string} id - Election id to look up.
   * @returns {object|undefined}
   */
  getElectionFromId(id) {
    return this.elections.find((e) => e.id === id);
  }

  /**
   * Returns the parliament key for the manifest's default election.
   * @returns {string}
   */
  defaultParliament() {
    return this.elections.find((e) => e.id === this.defaultElection)?.parliament ?? "";
  }

  /**
   * Returns all elections for the given parliament.
   * @param {string} parliament - Manifest parliament key (e.g. 'westminster', 'us_senate').
   * @returns {object[]}
   */
  electionsForParliament(parliament) {
    return this.elections.filter((e) => e.parliament === parliament);
  }

  /**
   * Returns the per-parliament feature config (anchor/baseline election ids etc.),
   * or an empty object when no entry exists for the given parliament.
   * @param {string} parliament - Manifest parliament key (e.g. 'westminster', 'us_senate').
   * @returns {object}
   */
  parliamentConfig(parliament) {
    return this.parliamentFeatures[parliament] ?? {};
  }

  /**
   * Returns the ids of elections hidden from the given parliament's UI. Hidden elections are
   * kept in the manifest (still resolvable by an explicit `?election=` id) but omitted from the
   * election-list nav and skipped when auto-selecting the default landing election.
   * @param {string} parliament - Parliament key (e.g. "holyrood").
   * @returns {string[]}
   */
  hiddenElectionIds(parliament) {
    return this.parliamentConfig(parliament).hiddenElectionIds ?? [];
  }

  /**
   * Returns the parliament tab definitions for the parliament selector, sourced from
   * `misc.parliamentTabs` (each `{ parliament, label }`) — every page's shell supplies its own.
   * @returns {{ parliament: string, label: string }[]}
   */
  parliamentTabs() {
    return this.misc?.parliamentTabs ?? [];
  }

  /**
   * Returns the display label for a parliament, using the configured tab label when present
   * and otherwise capitalising the parliament key (the historical default).
   * @param {string} parliament - Parliament key (e.g. "westminster", "us_house").
   * @returns {string}
   */
  parliamentLabel(parliament) {
    const tab = this.parliamentTabs().find((t) => t.parliament === parliament);
    if (tab?.label) return tab.label;
    return parliament ? parliament[0].toUpperCase() + parliament.slice(1) : "";
  }

  /**
   * Returns the display label for a party, or the raw key if not found.
   * @param {string} partyKey - Canonical party key (e.g. "labour").
   * @returns {string}
   */
  labelParty(partyKey) {
    if (partyKey === "split") return "Split";
    return this.partiesByKey?.[partyKey]?.name ?? partyKey;
  }

  /**
   * Returns the hex colour for a party, or a grey fallback if not found.
   * @param {string} partyKey - Canonical party key (e.g. "labour").
   * @returns {string}
   */
  colourParty(partyKey) {
    if (partyKey === "split") return SPLIT_COLOUR;
    return this.partiesByKey?.[partyKey]?.colour ?? DEFAULT_PARTY_COLOUR;
  }

  /**
   * Resolves a raw party reference (integer party_id or string key) to a canonical party key.
   * Numeric refs are looked up in `this.partiesById` and the party's `.key` is returned.
   * String refs are lowercased and folded through known party-key aliases (e.g. `uup` → `uu`).
   * Empty/unknown input becomes `'others'`.
   * @param {number|string} ref - Raw party reference from results data.
   * @returns {string} Canonical party key.
   */
  resolvePartyRef(ref) {
    const num = Number(ref);
    if (Number.isFinite(num) && num > 0) {
      const party = this.partiesById?.get(num);
      if (party?.key) return party.key;
      return String(num);
    }
    const raw = String(ref || "")
      .trim()
      .toLowerCase();
    if (!raw) return "others";
    // Fold known alias spellings (e.g. 'uup' → 'uu', 'reform uk' → 'reform') onto canonical
    // keys after stripping non-alphanumerics, matching the legacy normalizePartyKey behaviour.
    const alnum = raw.replace(/[^a-z0-9]/g, "");
    return this.partyKeyAliases[alnum] || raw;
  }

  /**
   * Resolves the mapFile, dataFile, and (if configured) comparisonDataFile paths for an election.
   * @param {object} election - Election entry with `id`, `mapId`, and optional `comparisonElectionId`.
   * @returns {{mapFile: string, dataFile: string, comparisonDataFile: string|null}}
   * @throws {Error} When either the mapFile or dataFile path cannot be determined.
   */
  resolveElectionFiles(election) {
    const mapFile = this.files.elections.mapsById[String(election.mapId)];
    const dataFile = this.files.elections.electionsById[election.id];
    if (!mapFile || !dataFile) {
      throw new Error(`Missing file configuration for election ${election?.id || "unknown"}`);
    }
    const comparisonDataFile = election.comparisonElectionId
      ? (this.files.elections.electionsById[election.comparisonElectionId] ?? null)
      : null;
    return { mapFile, dataFile, comparisonDataFile };
  }

  /**
   * Returns a Map from normalised region key to display label for the given mapId.
   * @param {string|number} mapId - Map identifier to look up in regionsByMapId.
   * @returns {Map<string, string>}
   */
  buildRegionLabelLookup(mapId) {
    const lookup = new Map();
    const regionRows = this.regionsByMapId?.[String(mapId)] || [];
    regionRows.forEach((region) => {
      const key = normalizeRegionKey(region?.name || "");
      if (!key) return;
      lookup.set(key, region.name);
    });
    return lookup;
  }

  /**
   * Fetches the parliament meta file and returns the latest poll snippet string, or null on failure.
   * @param {string} parliament - Manifest parliament key (e.g. 'westminster', 'us_senate').
   * @returns {Promise<string|null>}
   */
  async fetchPredictionMeta(parliament) {
    try {
      const payload = await fetchJson(`data/${this.files.meta[parliament]}`);
      return String(payload?.latest_poll_snippet || "").trim();
    } catch {
      return null;
    }
  }
}

export const manifest = new Manifest();

// ─── Application state ────────────────────────────────────────────────────────

// ─── Seat ────────────────────────────────────────────────────────────────────

// Regional-list (AMS top-up) seats are identified by a name pattern. The default matches the
// "<region> List <n>" convention emitted by export_elections.py; a chamber whose data labels
// list seats differently overrides it per map via mapModes[id].listSeatPattern (a string,
// compiled case-insensitively). Compiled regexes are memoised by pattern string, and a
// malformed pattern falls back to the default rather than throwing.
const DEFAULT_LIST_SEAT_REGEX = /\bList\s+\d+$/i;
// A Senate term; a regular member was last contested one full term before it is next up.
const SENATE_TERM_YEARS = 6;
const listSeatRegexCache = new Map();
function listSeatRegexFor(pattern) {
  if (!pattern) return DEFAULT_LIST_SEAT_REGEX;
  let regex = listSeatRegexCache.get(pattern);
  if (!regex) {
    try {
      regex = new RegExp(pattern, "i");
    } catch {
      regex = DEFAULT_LIST_SEAT_REGEX;
    }
    listSeatRegexCache.set(pattern, regex);
  }
  return regex;
}

// Popup wording for the per-seat status notes (see Seat#statusNotes).
const SAME_PARTY_NOTE = "Same-party contest: votes combined";
const DECISIVE_ROUND_LABELS = {
  "rcv-final": "Decided by ranked-choice final round",
  runoff: "Decided in a runoff",
};

/**
 * A normalised seat record. The constructor takes a seat-shaped object (used for cloning);
 * use {@link Seat.fromRaw} to build from a raw pf-results-v4 seat (compact `{n, r, w, p}`
 * shape). In both paths party keys are normalised through the manifest and zero/negative
 * vote entries are dropped.
 */
export class Seat {
  /**
   * @param {{seat: string, region: string, winner: (string|number), votes: object,
   *   called?: boolean, pctCounted?: (number|null), sameParty?: boolean, round?: (string|null),
   *   senateClass?: (number|null), previous?: ({winner?: (string|number), votes?: object}|null),
   *   candidateRows?: (Array<{party: (string|number), votes: number, name?: string}>|null),
   *   runnerUp?: ({party: (string|number), majority: number}|null)}} input
   *   Normalised seat-shaped object. For raw JSON input, use {@link Seat.fromRaw} instead.
   *   The status fields are optional; a seat built without them is a called, ordinary result.
   */
  constructor(input) {
    this.seat = input?.seat || "Unknown seat";
    this.region = String(input?.region || "unknown");
    // False only for a seat explicitly marked uncalled (results still coming in); called by default.
    this.called = input?.called !== false;
    // An uncalled seat's winner is the party leading on votes. When no party leads (no
    // positive votes, or a tie for the lead) the data omits it, and the seat must stay
    // unresolved (null) rather than defaulting to 'others' — the fill goes neutral and the
    // tallies skip it. Called seats keep the 'others' default for a missing winner.
    const rawWinner = input?.winner;
    const hasWinner = rawWinner !== undefined && rawWinner !== null && rawWinner !== "";
    this.winner =
      !this.called && !hasWinner ? null : manifest.resolvePartyRef(rawWinner ?? "others");
    // Percent (0-100) of the expected vote counted so far; uncalled seats only, null when unknown.
    const pct = input?.pctCounted;
    this.pctCounted =
      pct === null || pct === undefined || pct === "" || !Number.isFinite(Number(pct))
        ? null
        : Number(pct);
    // True when the top candidates share a party (top-two / jungle races) and were merged into one row.
    this.sameParty = input?.sameParty === true;
    // Decisive round when the first round did not decide the seat: 'rcv-final' | 'runoff' | null.
    this.round = typeof input?.round === "string" && input.round ? input.round : null;
    // Senate class (1-3) of a same-day special election; null for every ordinary seat.
    this.senateClass = Number(input?.senateClass) || null;
    this.votes = Seat.#normalizeVotes(input?.votes);
    this.turnout = Object.values(this.votes).reduce((sum, v) => sum + Number(v || 0), 0);
    // Optional candidate names by party key; absent for projections / older data,
    // where the UI falls back to the party label.
    this.candidates = { ...(input?.candidates || {}) };
    this.u = decodeSeatUncertainty(input?.u, (party) => manifest.resolvePartyRef(party));
    // Individual candidate rows `[{party, votes, name}]` in payload order, set only when one
    // party has several rows (an export override splitting a merged same-party result); null
    // for every other seat. The popup lists these instead of the per-party rows.
    this.candidateRows = Seat.#normalizeCandidateRows(input?.candidateRows);
    // The real runner-up's party and the winner's majority over them in votes, set only where the
    // combined Others total is second but is several candidates, so ranking `votes` would give the
    // wrong ones. Null for every other seat. It belongs to these votes: a copy of the seat with
    // new votes must clear it.
    this.runnerUp = Seat.#normalizeRunnerUp(input?.runnerUp);
    // Electoral College votes for this seat (presidential maps only); 0 otherwise.
    this.ev = Number(input?.ev) || 0;
    // Multi-member seats only (a seat that returns several members, each {party, name, up});
    // null for single-winner seats. Drives the per-member popup and the chamber tally.
    this.members = Array.isArray(input?.members) ? input.members : null;
    // The previous same-class result of an off-cycle Senate seat (a special): `{winner, votes}`
    // with party keys, `winner` null when the export omitted it. Null for every other seat.
    // The popup measures its deltas against this instead of the comparison election, whose
    // seat for the same state belongs to a different class.
    this.previous = Seat.#normalizePrevious(input?.previous);
  }

  /**
   * Normalises a previous-result record (`{winner, votes}`, party refs or keys) into party keys.
   * @param {{winner?: (string|number), votes?: object}|null|undefined} previous
   * @returns {{winner: (string|null), votes: Object<string, number>}|null} Null when absent or empty.
   */
  static #normalizePrevious(previous) {
    if (!previous || typeof previous !== "object") return null;
    const votes = Seat.#normalizeVotes(previous.votes);
    const hasWinner =
      previous.winner !== undefined && previous.winner !== null && previous.winner !== "";
    if (!hasWinner && !Object.keys(votes).length) return null;
    return { winner: hasWinner ? manifest.resolvePartyRef(previous.winner) : null, votes };
  }

  /**
   * Normalises a real runner-up record: the party ref becomes a party key.
   * @param {{party?: (string|number), majority?: number}|null|undefined} runnerUp
   * @returns {{party: string, majority: number}|null} Null unless both parts are present.
   */
  static #normalizeRunnerUp(runnerUp) {
    if (!runnerUp?.party || !Number.isFinite(runnerUp.majority)) return null;
    return { party: manifest.resolvePartyRef(runnerUp.party), majority: runnerUp.majority };
  }

  /**
   * Builds a Seat from a raw pf-results-v4 compact seat record.
   * @param {{n: string, r: (number|string), w: (number|string), p: Array<[number|string, number]>,
   *   c?: boolean, pc?: number, sp?: boolean, rd?: string, cl?: number, m?: number,
   *   ru?: (number|string)}} rawSeat - Optional keys
   *   `c` (false = uncalled), `pc` (percent counted), `sp` (same-party top candidates), `rd`
   *   (decisive round), `cl` (Senate class, specials only), `pv` (`{w?, p}`, the previous
   *   same-class result of an off-cycle Senate seat) and `m` with `ru` (the real majority in
   *   votes and the runner-up's party) are absent where they do not apply.
   * @returns {Seat}
   */
  static fromRaw(rawSeat) {
    return new Seat({
      seat: rawSeat?.n,
      region: Seat.#resolveRegion(rawSeat?.r),
      winner: rawSeat?.w,
      votes: Seat.#decodeCompactVotes(rawSeat?.p),
      candidates: Seat.#decodeCandidates(rawSeat?.p),
      u: rawSeat?.u,
      candidateRows: Seat.#decodeCandidateRows(rawSeat?.p),
      runnerUp: { party: rawSeat?.ru, majority: rawSeat?.m },
      ev: rawSeat?.ev,
      members: rawSeat?.members,
      called: rawSeat?.c !== false,
      pctCounted: rawSeat?.pc,
      sameParty: rawSeat?.sp === true,
      round: rawSeat?.rd,
      senateClass: rawSeat?.cl,
      previous:
        rawSeat?.pv && typeof rawSeat.pv === "object"
          ? { winner: rawSeat.pv.w, votes: Seat.#decodeCompactVotes(rawSeat.pv.p) }
          : null,
    });
  }

  /**
   * Decodes candidate names from the compact `p` array into a `{ partyKey: name }` map.
   * Each entry is `[partyRef, voteTotal, name?]`; the optional third element is the
   * party's leading-candidate name. Entries without a name are skipped.
   * @param {Array<[number|string, number, string]>|undefined} p - Compact party-vote rows.
   * @returns {Object<string, string>} Map of canonical party key to candidate name.
   */
  static #decodeCandidates(p) {
    const candidates = {};
    if (!Array.isArray(p)) return candidates;
    p.forEach((entry) => {
      if (!Array.isArray(entry) || entry.length < 3 || !entry[2]) return;
      const partyKey = manifest.resolvePartyRef(entry[0]);
      if (partyKey && !candidates[partyKey]) candidates[partyKey] = String(entry[2]);
    });
    return candidates;
  }

  /**
   * Decodes the individual candidate rows of a seat whose `p` repeats a party. Returns null
   * unless some party appears in more than one row, so ordinary seats are unaffected. Rows
   * with a non-positive total are dropped; the name is the row's third element (or '').
   * @param {Array<[number|string, number, string]>|undefined} p - Compact party-vote rows.
   * @returns {Array<{party: string, votes: number, name: string}>|null}
   */
  static #decodeCandidateRows(p) {
    if (!Array.isArray(p)) return null;
    const rows = [];
    p.forEach((entry) => {
      if (!Array.isArray(entry) || entry.length < 2) return;
      const party = manifest.resolvePartyRef(entry[0]);
      const votes = Number(entry[1] || 0);
      if (!party || votes <= 0) return;
      rows.push({ party, votes, name: entry[2] ? String(entry[2]) : "" });
    });
    const repeated = new Set(rows.map((row) => row.party)).size < rows.length;
    return repeated ? rows : null;
  }

  /**
   * Normalises candidate rows on the clone path (party refs re-resolved, bad rows dropped).
   * @param {Array<{party: (string|number), votes: number, name?: string}>|null|undefined} rows
   * @returns {Array<{party: string, votes: number, name: string}>|null} Null when absent or empty.
   */
  static #normalizeCandidateRows(rows) {
    if (!Array.isArray(rows)) return null;
    const out = rows
      .filter((row) => row && Number(row.votes) > 0)
      .map((row) => ({
        party: manifest.resolvePartyRef(row.party),
        votes: Number(row.votes),
        name: row.name ? String(row.name) : "",
      }));
    return out.length ? out : null;
  }

  /**
   * Resolves a raw region reference (integer region.id or string key) to a region key string.
   * Numeric refs are looked up in `manifest.regionsById`; unrecognised numbers and missing
   * values fall through to `'unknown'`. String refs pass through `String(...)` unchanged.
   * @param {number|string|null|undefined} raw - Raw region reference from a seat record.
   * @returns {string} Normalised region key, or `'unknown'` when the ref cannot be resolved.
   */
  static #resolveRegion(raw) {
    if (typeof raw === "number" && manifest.regionsById?.size) {
      return manifest.regionsById.get(raw) || "unknown";
    }
    return String(raw || "unknown");
  }

  /**
   * Decodes the compact `p` array from a raw pf-results-v4 seat into a `{ partyKey: votes }`
   * object. Each entry is `[partyRef, voteTotal]`; party refs are resolved via the manifest
   * and entries with non-positive totals are dropped. Duplicate party keys (after
   * normalisation) are summed.
   * @param {Array<[number|string, number]>|undefined} p - Compact party-vote pairs.
   * @returns {Object<string, number>} Map of canonical party key to total votes.
   */
  static #decodeCompactVotes(p) {
    const votes = {};
    if (!Array.isArray(p)) return votes;
    p.forEach((entry) => {
      if (!Array.isArray(entry) || entry.length < 2) return;
      const partyKey = manifest.resolvePartyRef(entry[0]);
      const voteTotal = Number(entry[1] || 0);
      if (!partyKey || voteTotal <= 0) return;
      votes[partyKey] = (votes[partyKey] || 0) + voteTotal;
    });
    return votes;
  }

  /**
   * Normalises a votes object on the clone path: re-resolves each key through the manifest,
   * coerces values to numbers, drops non-positive totals, and sums any duplicate keys that
   * collapse to the same canonical form.
   * @param {Object<string, number>|undefined} rawVotes - Existing votes object from a seat.
   * @returns {Object<string, number>} Map of canonical party key to total votes.
   */
  static #normalizeVotes(rawVotes) {
    const votes = {};
    Object.entries(rawVotes || {}).forEach(([partyKey, value]) => {
      const voteTotal = Number(value || 0);
      if (voteTotal <= 0) return;
      const key = manifest.resolvePartyRef(partyKey);
      votes[key] = (votes[key] || 0) + voteTotal;
    });
    return votes;
  }

  /**
   * Returns the vote share percentage (0–100) for partyKey in the given seat. Uses the
   * explicit turnout field if available, otherwise sums all party vote totals. Returns 0
   * if total votes are zero. Static so it accepts any seat-shaped object, not just Seat
   * instances.
   * @param {{turnout?: number, votes?: object}} seat - Seat with optional turnout and a votes map.
   * @param {string} partyKey - The party whose vote share to calculate.
   * @returns {number} Vote share as a percentage in the range [0, 100].
   */
  static voteSharePct(seat, partyKey) {
    const turnout = Number(seat?.turnout || 0);
    const totalVotes =
      turnout > 0
        ? turnout
        : Object.values(seat?.votes || {}).reduce((sum, value) => sum + Number(value || 0), 0);
    if (totalVotes <= 0) return 0;
    const partyVotes = Number(seat?.votes?.[partyKey] || 0);
    return (partyVotes / totalVotes) * 100;
  }

  /**
   * Returns the choropleth metric value for a seat, or null when data is unavailable.
   * Returns null when isDelta is true but no comparison seat is available.
   * Static so it accepts any seat-shaped object, not just Seat instances.
   * @param {Seat} seat - Current seat object.
   * @param {Seat|null} comparisonSeat - Comparison seat for delta calculations; may be null.
   * @param {boolean} isDelta - True for vote share change (voteShareChange), false for absolute (voteShare).
   * @param {string} choroplethParty - Party key to compute the metric for.
   * @returns {number|null} Choropleth metric value, or null when comparison data is unavailable.
   */
  static choroplethValue(seat, comparisonSeat, isDelta, choroplethParty) {
    if (isDelta) {
      if (!comparisonSeat) return null;
      return (
        Seat.voteSharePct(seat, choroplethParty) -
        Seat.voteSharePct(comparisonSeat, choroplethParty)
      );
    }
    return Seat.voteSharePct(seat, choroplethParty);
  }

  /**
   * Returns true if seat is a regional list seat (e.g. "Glasgow List 1"). List seats have no
   * map geometry and appear only in the seat list panel. The match pattern comes from the
   * active map's `listSeatPattern` config (falling back to the default "<region> List <n>"
   * convention), so a chamber that labels list seats differently is config-driven rather than
   * hardcoded. Static so it accepts any seat-shaped object, not just Seat instances.
   * @param {{seat?: string}} seat - Seat-shaped object with a `seat` name field.
   * @returns {boolean}
   */
  static isList(seat) {
    return listSeatRegexFor(state.mapConfig?.listSeatPattern).test(seat?.seat || "");
  }

  /** Whether this is a regional list seat; see {@link Seat.isList}. */
  isListSeat() {
    return Seat.isList(this);
  }

  // ── Seat data utilities ────────────────────────────────────────────────────

  /**
   * Returns an array of { party, votes } objects for this seat, sorted descending by vote count,
   * excluding parties with zero votes.
   * @returns {Array<{party: string, votes: number}>}
   */
  #sortedVoteRows() {
    return Object.entries(this.votes || {})
      .map(([party, votes]) => ({ party, votes: Number(votes || 0) }))
      .filter((row) => row.votes > 0)
      .sort((a, b) => b.votes - a.votes);
  }

  /**
   * The rows that rank the seat's contenders: its individual `candidateRows` when it has them
   * (a repeated party), otherwise its party totals; largest first.
   * @returns {Array<{party: string, votes: number}>}
   */
  #rankedRows() {
    return this.candidateRows
      ? [...this.candidateRows].sort((a, b) => b.votes - a.votes)
      : this.#sortedVoteRows();
  }

  /**
   * Returns { pct, raw } for the winning majority in this seat: pct as a percentage of total
   * votes, raw as the vote margin between first and second place. A seat with a known real
   * `runnerUp` uses its majority; one with individual `candidateRows` (a repeated party) measures
   * the margin between its top two candidates, not its top two party totals.
   * @returns {{pct: number, raw: number}}
   */
  majorityStats() {
    const voteRows = this.#rankedRows();
    if (voteRows.length < 2) return { pct: 0, raw: 0 };
    const marginVotes = this.runnerUp?.majority ?? voteRows[0].votes - voteRows[1].votes;
    if (this.turnout <= 0) return { pct: 0, raw: marginVotes };
    return { pct: (marginVotes / this.turnout) * 100, raw: marginVotes };
  }

  /**
   * Returns the previous winner's party key if this seat changed hands, or null if there was
   * no change or no comparison available.
   * @param {string|null} comparisonSeatWinner - The winning party key from the comparison seat, or null.
   * @returns {string|null}
   */
  gainFromParty(comparisonSeatWinner) {
    // An uncalled seat has no settled winner yet, so it can be neither a gain nor a hold.
    if (!this.called) return null;
    const winner = this.winner || "others";
    const previousWinner = comparisonSeatWinner || null;
    if (!previousWinner || previousWinner === winner) return null;
    return previousWinner;
  }

  /**
   * How the map should paint this seat's winner fill:
   *   - `'called'` — a settled result, drawn in the winner's colour (every older payload);
   *   - `'provisional'` — uncalled with a leading party, drawn in that party's colour marked
   *     as provisional (hatched);
   *   - `'neutral'` — uncalled with no leader (no positive votes, or a tie for the lead),
   *     drawn in the neutral no-result colour, never as "Others".
   * @returns {('called'|'provisional'|'neutral')}
   */
  fillKind() {
    if (this.called) return "called";
    return this.winner ? "provisional" : "neutral";
  }

  /**
   * The per-seat status notes shown in the seat popup, as plain text (callers escape it).
   * Each is an empty string when it does not apply, so a called ordinary seat has none.
   *   - `uncalledTag`: "UNCALLED · 62.5% counted", or just "UNCALLED" when the counted share
   *     is unknown;
   *   - `samePartyNote`: set when the top candidates shared a party and their votes were merged;
   *   - `roundNote`: set when a ranked-choice final round or a runoff decided the seat;
   *   - `runnerUpNote`: set when the second-largest total, Others, is several candidates: names the
   *     real runner-up's party, or gives their votes when they are one of the Others.
   * @returns {{uncalledTag: string, samePartyNote: string, roundNote: string, runnerUpNote: string}}
   */
  statusNotes() {
    let uncalledTag = "";
    if (!this.called) {
      uncalledTag =
        this.pctCounted === null
          ? "UNCALLED"
          : `UNCALLED · ${Number(this.pctCounted.toFixed(1))}% counted`;
    }
    return {
      uncalledTag,
      samePartyNote: this.sameParty ? SAME_PARTY_NOTE : "",
      roundNote: Object.hasOwn(DECISIVE_ROUND_LABELS, this.round)
        ? DECISIVE_ROUND_LABELS[this.round]
        : "",
      runnerUpNote: this.#runnerUpNote(),
    };
  }

  /**
   * The `runnerUpNote` of {@link Seat#statusNotes}.
   * @returns {string}
   */
  #runnerUpNote() {
    if (!this.runnerUp) return "";
    const { party, majority } = this.runnerUp;
    const runnerUp =
      party === "others"
        ? `Runner-up had ${formatInt((this.votes[this.winner] || 0) - majority)} votes`
        : `Runner-up: ${manifest.labelParty(party)}`;
    return `Others is several candidates. ${runnerUp}`;
  }

  /**
   * This seat's vote-share rows for a popup, largest first: each party's share of the seat
   * turnout, with the candidate name as `label` where the data carries one.
   * @param {number} [limit=8] - Maximum rows returned.
   * @returns {Array<{party: string, pct: number, label: (string|undefined)}>}
   */
  voteShareRows(limit = 8) {
    return Object.entries(this.votes || {})
      .map(([party, votes]) => ({
        party,
        pct: this.turnout > 0 ? (Number(votes || 0) / this.turnout) * 100 : 0,
        label: this.candidates?.[party],
      }))
      .sort((a, b) => b.pct - a.pct)
      .slice(0, limit);
  }

  /**
   * Returns the party key of the second-place finisher in this seat, or null if fewer than two
   * parties have votes. A seat with a known real `runnerUp` takes their party, and one with
   * `candidateRows` the party of its second candidate.
   * @returns {string|null}
   */
  #secondPlaceParty() {
    const voteRows = this.#rankedRows();
    if (voteRows.length < 2) return null;
    return this.runnerUp?.party ?? voteRows[1].party;
  }

  /**
   * Returns true when seat had a by-election folded into the current election's results.
   * Shared by matchesPrimaryFilters (the By-elections filter) and the seat popup / seat list
   * BY-ELECTION marker, so the filter and the marker always agree.
   * @param {{seat: string}} seat - The seat to test.
   * @param {Set<string>|null} byElectionSeats - Set of by-election seat names, or null when the election has none.
   * @returns {boolean}
   */
  static isByElectionSeat(seat, byElectionSeats) {
    return !!byElectionSeats?.has(seat.seat);
  }

  /**
   * Returns true when seat passes all active primary filters.
   * Static so it accepts any Seat instance without binding to a particular `this`.
   * @param {Seat} seat - The seat to test.
   * @param {Seat|null} comparisonSeat - Comparison seat for gains filtering; may be null.
   * @param {{party: string, region: string, secondParty: string, majorityMin: number, majorityMax: number, gainsOnly: boolean, upcoming: string}} filterState - Active filter configuration.
   * @param {Set<string>|null} byElectionSeats - Set of seat names for by-election gain filtering, or null.
   * @returns {boolean} True if the seat passes all currently active filters.
   */
  static matchesPrimaryFilters(seat, comparisonSeat, filterState, byElectionSeats) {
    // Multi-member chambers (e.g. Current Senate): the party and "next up" cycle filters apply
    // per member — the seat is visible when a single member matches all active member-level
    // filters, so the member tally (which counts those members) stays consistent with the map.
    // The vote/comparison-based filters (majority, second place, gains) have no data here; only
    // the seat-level region filter also applies.
    if (seat.members) {
      if (!seat.members.some((member) => Seat.memberMatchesFilters(member, filterState)))
        return false;
      if (filterState.region !== "all" && normalizeRegionKey(seat.region) !== filterState.region)
        return false;
      return true;
    }

    if (filterState.party !== "all") {
      const winner = seat.winner === "other" ? "others" : seat.winner;
      if (winner !== filterState.party) return false;
    }

    if (filterState.region !== "all") {
      const seatRegion = normalizeRegionKey(seat.region);
      if (seatRegion !== filterState.region) return false;
    }

    const majority = seat.majorityStats().pct;
    if (majority < filterState.majorityMin || majority > filterState.majorityMax) return false;

    if (filterState.secondParty !== "all") {
      const secondParty = seat.#secondPlaceParty();
      if (secondParty !== filterState.secondParty) return false;
    }

    if (filterState.gainsOnly) {
      if (byElectionSeats) {
        if (!Seat.isByElectionSeat(seat, byElectionSeats)) return false;
      } else {
        const gainFrom = seat.gainFromParty(comparisonSeat?.winner);
        if (!gainFrom) return false;
      }
    }

    return true;
  }

  /**
   * True for a multi-member chamber's member whose race is uncalled (`c: false`, the results
   * payload's uncalled flag). Such a member carries no party and no name and is drawn neutral;
   * it is tallied as uncalled, never for a party.
   * @param {{c?: boolean}} member
   * @returns {boolean}
   */
  static isUncalledMember(member) {
    return member?.c === false;
  }

  /**
   * Per-member match for multi-member chambers: returns true when a single member satisfies
   * the member-level filters (party + "next up" cycle). Shared by matchesPrimaryFilters (the
   * seat is visible when any member matches) and ElectionSummary.summarize (tally only the
   * matching members), so the map and the vote totals never disagree — e.g. filtering by a
   * party counts that party's senators even in split states.
   * @param {{party?: string, up?: (number|string)}} member
   * @param {{party?: string, upcoming?: string}} filterState
   * @returns {boolean}
   */
  static memberMatchesFilters(member, filterState) {
    if (filterState.party && filterState.party !== "all") {
      // An uncalled member has no party yet, so it matches no party filter (not even 'others').
      if (Seat.isUncalledMember(member)) return false;
      const party = member?.party === "other" ? "others" : member?.party || "others";
      if (party !== filterState.party) return false;
    }
    if (
      filterState.upcoming &&
      filterState.upcoming !== "all" &&
      String(member?.up) !== filterState.upcoming
    ) {
      return false;
    }
    return true;
  }

  /**
   * The years a multi-member seat's member was last and is next contested, for the seat popup.
   * Both are stamped by AppState's cycle resolution: `up` for every member, `last` only for a
   * special election's member or a baseline-override member, whose seat was last contested at
   * that special's or override's baseline election (Ohio's Class-3 seat is up in 2028 but was
   * last contested at its 2026 special, not in 2022). Any other member was last contested one
   * full term before it is next up.
   * @param {{up?: number, last?: number}} member
   * @returns {{last: number, up: number}|null} Null when no cycle year was resolved (member
   *   missing `class`, or no senateClassNextElection), so the popup shows just the name.
   */
  static memberTermYears(member) {
    if (!member?.up) return null;
    return { last: member.last ?? member.up - SENATE_TERM_YEARS, up: member.up };
  }
}

// ─── ElectionSummary ─────────────────────────────────────────────────────────────────

/**
 * Aggregated summary of an ElectionData's seats. Bundles the structured party/seat/vote
 * totals (`data`) and the pre-rendered subtitle string (`text`) so both are recomputed
 * together whenever the underlying seat list changes (e.g. after predict-mode projection).
 *
 * The `mode` option controls how list and constituency seats are folded together when
 * aggregating votes:
 *   - `'all'` (default) — every seat contributes its winner to the seat count, but only
 *     constituency seats contribute votes (list seats use a separate ballot, so combining
 *     would double-count the electorate).
 *   - `'constituency'` — list seats are skipped entirely.
 *   - `'list'` — constituency seats are skipped entirely; within list seats each
 *     `(region, party)` pair only contributes votes once (regional list totals are
 *     duplicated across every seat in the region).
 */
export class ElectionSummary {
  /**
   * @param {Seat[]} seats - Seats to aggregate.
   * @param {string|null} electionName - Display label for the election; when null, `text` is null.
   * @param {('all'|'constituency'|'list')} [mode='all'] - Aggregation mode forwarded to {@link ElectionSummary.summarize}; see class jsdoc for the per-mode behaviour.
   * @param {Seat[]} [specials=[]] - Same-day special-election seats tallied alongside `seats`; see {@link ElectionSummary.summarize}.
   */
  constructor(seats, electionName, mode = "all", specials = []) {
    /** Aggregation mode used to build {@link ElectionSummary#data}. See class jsdoc for per-mode behaviour. */
    this.mode = mode;

    /** Structured aggregate: `{parties, totalVotes, totalSeats, uncalled}`. Parties are
     * sorted by seats desc, then votes desc, so `parties[0]` is the leading party. */
    this.data = ElectionSummary.summarize(seats, mode, { party: "all", upcoming: "all" }, specials);

    /** Pre-rendered subtitle string (e.g. "2024 General Election · Labour majority: 174"),
     * or null when no electionName was provided (comparison/predict-baseline summaries). */
    this.text = electionName ? ElectionSummary.#subtitleText(this.data, electionName) : null;
  }

  /**
   * Aggregates seats and votes across all constituencies into the structured form consumed
   * by the vote-totals panel and subtitle text. Honours the active vote-totals tab via
   * `mode`.
   *
   * Mode behaviour:
   *   - `'all'` (default) — every seat contributes its winner to the seat count, but only
   *     constituency seats contribute votes. List seats use a separate ballot, so combining
   *     both would double-count the electorate.
   *   - `'constituency'` — list seats are skipped entirely (neither seat count nor votes).
   *   - `'list'` — constituency seats are skipped entirely. Within list seats, regional
   *     vote totals are stored on every seat in the region; we only count each
   *     `(region, party)` pair once to avoid multiplying by the number of seats.
   *
   * Parties are returned sorted by seats descending, then votes descending as a tiebreaker,
   * so `parties[0]` is the leading party and the row order is stable. Two normalisations are
   * applied while accumulating: the legacy `'other'` key is folded into the canonical
   * `'others'` (older results files used `'other'`; without folding both would appear as
   * separate rows), and seats with no recorded winner contribute the synthetic `'others'`
   * key rather than being skipped.
   *
   * `totalSeats` is the input length and does *not* reflect mode filtering — it represents
   * the size of the chamber being summarised, not the number of seats that contributed to
   * stats.
   *
   * Uncalled seats (results still coming in) are not credited to any party's seat count, not
   * even the party currently leading them; they are counted separately in `uncalled` (in
   * electoral votes on EV-tally maps). Their votes still count towards vote totals. They stay
   * in `totalSeats`, since the chamber size, and so the majority line, does not depend on
   * which seats have been called.
   *
   * `specials` are same-day special-election seats held alongside a regular race (the US
   * Senate payload carries them separately). Each is tallied as one more seat, so a state
   * with a regular and a special race contributes both to the seat and vote totals.
   *
   * @param {Seat[]} seats - Seats to aggregate. Each seat must carry the normalised shape
   *   produced by {@link Seat} (i.e. `winner`, `votes`, `region`); raw pf-results-v4
   *   objects must be converted via `Seat.fromRaw` first.
   * @param {('all'|'constituency'|'list')} [mode='all'] - Vote-totals tab to summarise for; see Mode behaviour above.
   * @param {{party?: string, upcoming?: string}} [memberFilter] - Member-level filters, applied to multi-member chambers only.
   * @param {Seat[]} [specials=[]] - Same-day special-election seats tallied as additional seats.
   * @returns {{
   *   parties: Array<{party: string, seats: number, votes: number}>,
   *   totalVotes: number,
   *   totalSeats: number,
   *   uncalled: number
   * }} Aggregated summary:
   *   - `parties` — one row per party that won at least one seat or received any votes,
   *     sorted by seats desc then votes desc. `party` is the canonical key (e.g. `'lab'`),
   *     `seats` is the number of seats won under the active mode, and `votes` is the total
   *     vote count under the active mode (zero when the party only contributed via the
   *     skipped ballot type).
   *   - `totalVotes` — sum of `votes` across all party rows; the denominator for vote-share
   *     percentages in the totals panel.
   *   - `totalSeats` — `seats.length` plus `specials.length` (chamber size), independent of
   *     mode filtering.
   *   - `uncalled` — number of uncalled seats (electoral votes on EV-tally maps) among those
   *     summarised under the active mode; they appear in no party's `seats`.
   */
  static summarize(
    seats,
    mode = "all",
    memberFilter = { party: "all", upcoming: "all" },
    specials = [],
  ) {
    // Multi-member chambers (each map seat returns more than one member, held in the seat's
    // `members` array): tally the individual members, since the chamber size differs from the
    // seat count. Such views carry no vote tallies, so totalVotes is 0.
    if (state.currentElection?.multiMember) {
      const memberStats = new Map();
      let total = 0;
      let uncalledMembers = 0;
      seats.forEach((seat) => {
        (seat.members || []).forEach((member) => {
          // Count only members matching the active member-level filters (party + cycle), via the
          // same predicate the map uses, so the totals agree with the filtered seats — e.g. a
          // party filter counts that party's senators even in split states, one per state.
          if (!Seat.memberMatchesFilters(member, memberFilter)) return;
          // A member whose race is uncalled belongs to no party (not 'others'): it counts in the
          // chamber size and in the uncalled tally only.
          if (Seat.isUncalledMember(member)) {
            uncalledMembers += 1;
            total += 1;
            return;
          }
          const key = member.party === "other" ? "others" : member.party || "others";
          if (!memberStats.has(key)) memberStats.set(key, { seats: 0, votes: 0 });
          memberStats.get(key).seats += 1;
          total += 1;
        });
      });
      const parties = Array.from(memberStats.entries())
        .map(([party, stats]) => ({ party, ...stats }))
        .sort((a, b) => b.seats - a.seats);
      return { parties, totalVotes: 0, totalSeats: total, uncalled: uncalledMembers };
    }

    // partyStats accumulates per-party seat and vote counts in a single pass over `seats`.
    // We use a Map (not a plain object) because party keys are arbitrary user-data strings
    // and we want insertion-order iteration if needed for deterministic debugging.
    const partyStats = new Map();
    // Electoral-vote tally mode (presidential maps): the leading party's "seats" count
    // and the chamber total are measured in electoral votes, not seat counts. Resolve from
    // the active election's mapMode so it's correct even before state.mapConfig is set.
    const evTally = activeMapMode().tally === "electoralVotes";
    const weightOf = (seat) => (evTally ? Number(seat.ev || 0) : 1);
    // Tracks `(region, party)` pairs we've already credited with list-mode votes. Each
    // region's list ballot is duplicated across every list seat in that region, so without
    // this guard a region with N list seats for one party would count its votes N times.
    // Only populated in list mode; an empty Set in other modes costs nothing.
    const listRegionPartyCountSeen = new Set();
    // Specials are tallied as extra seats of the same chamber.
    const allSeats = specials.length ? seats.concat(specials) : seats;
    // Uncalled seats seen under the active mode (electoral votes on EV-tally maps).
    let uncalled = 0;

    allSeats.forEach((seat) => {
      const isList = Seat.isList(seat);

      // Mode filtering: constituency mode hides the regional list ballot, list mode hides
      // the constituency ballot. Skipped seats contribute neither seat counts nor votes.
      // 'all' falls through and counts every seat (with the per-mode vote rules below).
      if (mode === "constituency" && isList) return;
      if (mode === "list" && !isList) return;

      // Seat-count accumulation: every non-skipped seat adds 1 to its winner's tally.
      // Fold the legacy 'other' key into 'others' (older results files used 'other'),
      // and missing/falsy winners fall back to 'others' rather than being dropped — the
      // synthetic key matches how the rest of the app treats unattributed seats.
      // An uncalled seat is credited to no party (not even its current leader): it is
      // counted separately instead, so the seat tally and majority only reflect called seats.
      if (seat.called === false) {
        uncalled += weightOf(seat);
      } else {
        const winner = seat.winner === "other" ? "others" : seat.winner || "others";
        if (!partyStats.has(winner)) partyStats.set(winner, { seats: 0, votes: 0 });
        partyStats.get(winner).seats += weightOf(seat);
      }

      // Presidential Maine/Nebraska congressional-district units ("Maine CD-1", "Nebraska
      // CD-2") repeat their statewide unit's popular vote — the statewide row already carries
      // the full state total — so their EV is counted above but their VOTES are excluded from
      // the national tally. Without this, Maine is counted 2-3x and Nebraska up to 4x. Only
      // the presidential map is EV-tallied and only its ME/NE units use the " CD-N" suffix.
      const isEvSubunit = evTally && / CD-\d/.test(seat.seat || "");

      // Vote accumulation gate. List seats are excluded from votes in 'all' mode because
      // they're a separate ballot — combining them with constituency votes would
      // double-count the electorate. In 'constituency' and 'list' modes the filter above
      // has already restricted the seat set, so includeVotes is true for every survivor.
      const includeVotes = (mode !== "all" || !isList) && !isEvSubunit;
      if (includeVotes) {
        Object.entries(seat.votes || {}).forEach(([party, votes]) => {
          // Same 'other' → 'others' fold as for winners, applied per voter party.
          const key = party === "other" ? "others" : party;
          if (!partyStats.has(key)) partyStats.set(key, { seats: 0, votes: 0 });
          // List-mode dedupe: skip this party's votes if we've already counted them for
          // this region. The seenKey uses a NUL byte separator so it can't collide with
          // a real party key that contains the region name (or vice versa).
          if (mode === "list") {
            const seenKey = `${normalizeRegionKey(seat.region)}\x00${key}`;
            if (listRegionPartyCountSeen.has(seenKey)) return;
            listRegionPartyCountSeen.add(seenKey);
          }
          partyStats.get(key).votes += Number(votes || 0);
        });
      }
    });

    // Flatten the Map into an array of `{party, seats, votes}` rows and order them so the
    // leading party is first. Seats descending is the primary sort (it's what callers care
    // about); votes descending breaks ties between parties on the same seat count, e.g. a
    // by-election year where two minor parties each won 1 seat.
    const parties = Array.from(partyStats.entries())
      .map(([party, stats]) => ({ party, ...stats }))
      .sort((a, b) => b.seats - a.seats || b.votes - a.votes);

    // totalVotes is the denominator used by the vote-totals panel for vote-share %s, so
    // it must be re-derived from the final party rows rather than tracked alongside the
    // accumulators (the list-mode dedupe means a running sum would double-count).
    const totalVotes = parties.reduce((sum, p) => sum + p.votes, 0);

    // totalSeats is the *input* length (the chamber), not the number of seats that survived
    // mode filtering. In EV-tally mode it is the total electoral votes available (e.g. 538).
    const totalSeats = evTally
      ? allSeats.reduce((sum, seat) => sum + Number(seat.ev || 0), 0)
      : allSeats.length;
    return { parties, totalVotes, totalSeats, uncalled };
  }

  /**
   * Builds the subtitle text shown under the page title: a single line describing either
   * the leading party's overall majority or, when no party has one, a hung-parliament
   * message naming the largest party.
   *
   * Inputs:
   *   - `data.parties` — sorted by seats desc, so `parties[0]` is the leading party.
   *   - `data.totalSeats` — number of seats in the chamber (e.g. 650 for Westminster).
   *
   * Calculation:
   *   - `majorityThreshold = totalSeats / 2` — the bare half-line. A party needs *more*
   *     than this many seats to govern alone.
   *   - `hasMajority = leadSeats > majorityThreshold` — strict greater-than so an exact
   *     half-share counts as hung.
   *   - `majority = 2 × (leadSeats − majorityThreshold)` — the standard parliamentary
   *     "majority of N" figure: the number of seats by which the leading party's bench
   *     exceeds the rest of the chamber combined. For 650 total seats and a leader on
   *     412, that's 2 × (412 − 325) = 174. Rounded to handle odd totals (e.g. 129-seat
   *     Holyrood gives a half-integer threshold).
   *
   * Output forms (returned as a single string, ` · `-joined):
   *   - With majority:  `"<electionName> · <Party> majority: <N>"`
   *     e.g. `"2024 General Election · Labour majority: 174"`
   *   - Hung parliament: `"<electionName> · Hung parliament - largest party <Party> with <N> seats"`
   *     e.g. `"2017 General Election · Hung parliament - largest party Conservative with 317 seats"`
   *
   * Party labels go through `manifest.labelParty` so internal keys ("lab", "con", …)
   * render as their human display names. A missing winner falls back to the `'others'`
   * label rather than throwing or producing an empty string.
   *
   * A saved model run of a parliament with stored simulations (Westminster) words a hung
   * parliament as `"<electionName> · Hung parliament · <Party> largest party: <M> seats"`,
   * naming every party level on the most seats.
   *
   * While seats are still uncalled (`data.uncalled > 0`) the line gains a trailing
   * `· N uncalled` and no longer claims a hung parliament when the uncalled seats could still
   * hand the leader a majority: it reads `Majority undecided - largest party <Party> with <N>
   * seats` instead. A majority already secured by called seats is stated as usual.
   *
   * @param {{parties: Array<{party: string, seats: number}>, totalSeats: number, uncalled?: number}} data - Structured summary aggregate.
   * @param {string} electionName - Display label prefix for the subtitle.
   * @returns {string} Pre-formatted subtitle string ready to pass to `renderHeader`.
   */
  static #subtitleText(data, electionName) {
    const top = data.parties[0];
    const leadSeats = Number(top?.seats || 0);
    const totalSeats = Number(data.totalSeats || 0);
    const topLabel = manifest.labelParty(top?.party || "others");
    const mapMode = activeMapMode();
    const uncalled = Number(data.uncalled || 0);
    const uncalledSuffix = uncalled > 0 ? ` · ${formatInt(uncalled)} uncalled` : "";

    // Nothing counted yet: no party leads anywhere, so there is nobody to name.
    if (!top && uncalled > 0) return `${electionName}${uncalledSuffix}`;

    // Seats-up views (only the seats contested this cycle) have no meaningful chamber
    // majority — show just the election name. A full multi-member chamber overrides this
    // and shows the majority.
    if (mapMode.hideMajority && !state.currentElection?.multiMember) {
      return `${electionName}${uncalledSuffix}`;
    }

    // Electoral-vote tally (presidential): show the winner's margin of victory — the
    // electoral-vote lead over the runner-up — rather than a parliamentary "majority".
    if (mapMode.tally === "electoralVotes") {
      const runnerUp = Number(data.parties[1]?.seats || 0);
      const margin = leadSeats - runnerUp;
      return `${electionName} · ${topLabel} margin of victory: ${formatInt(margin)}${uncalledSuffix}`;
    }

    // Working majority: the lead over half the chamber, doubled (the standard "majority of N").
    // Independents are simply part of the chamber total, not folded into either party.
    const majorityThreshold = totalSeats / 2;
    const hasMajority = leadSeats > majorityThreshold;
    const majority = hasMajority ? Math.round(2 * (leadSeats - majorityThreshold)) : 0;

    if (leadsWithMapCount() && !uncalled && !hasMajority) {
      const seats = `${formatInt(leadSeats)} ${leadSeats === 1 ? "seat" : "seats"}`;
      const level = data.parties
        .filter((party) => party.seats === leadSeats)
        .map((party) => manifest.labelParty(party.party));
      const largest =
        level.length > 1
          ? `${new Intl.ListFormat("en-GB").format(level)} level as largest party: ${seats} each`
          : `${topLabel} largest party: ${seats}`;
      return `${electionName} · Hung parliament · ${largest}`;
    }

    if (hasMajority) return `${electionName} · ${topLabel} majority: ${majority}${uncalledSuffix}`;
    // Uncalled seats that could still carry the leader past the half-line leave the outcome open.
    const undecided = uncalled > 0 && leadSeats + uncalled > majorityThreshold;
    const outcome = undecided ? "Majority undecided" : "Hung parliament";
    return `${electionName} · ${outcome} - largest party ${topLabel} with ${formatInt(leadSeats)} seats${uncalledSuffix}`;
  }

  /**
   * Aggregates seats and votes per region, producing the breakdown consumed by the
   * region-table overlay and the per-region popup. Currently only invoked with regional
   * list seats (Holyrood) — the constituency map is rendered seat-by-seat instead, so
   * there's no per-region rollup needed there — but the implementation works for any
   * mix of constituency + list seats and could be reused if a Westminster regional view
   * is ever added.
   *
   * Output shape (one entry per distinct `seat.region` encountered):
   *   - `seatsByParty: { [partyKey]: number }` — count of seats won by each party in
   *     the region. Used by the region-table renderer to size the colour-bar segments
   *     and by the popup as the seat-count per row.
   *   - `votesByParty: { [partyKey]: number }` — sum of votes per party in the region.
   *     For Holyrood list seats each seat carries the *full* regional list total, so
   *     summing across the N list seats per region inflates each party's votes by N.
   *     That's fine for the only consumer (vote-share % in the popup), since the N
   *     multiplier cancels out of `votes / Σvotes`, but absolute totals are NOT a true
   *     regional vote count.
   *
   * Region keys come straight from `seat.region`; missing/falsy values fall back to
   * `'unknown'` rather than being skipped, matching the rest of the app's
   * unattributed-seat handling. Party keys use the raw `seat.winner` and `seat.votes`
   * keys without the `'other'` → `'others'` fold applied by {@link summarize} —
   * downstream renderers only call `manifest.labelParty` / `manifest.colourParty` on
   * these keys, which handle either form.
   *
   * @param {Seat[]} seats - Seats to aggregate. Each seat must carry the normalised
   *   shape produced by {@link Seat} (i.e. `region`, `winner`, `votes`).
   * @returns {Map<string, {seatsByParty: Object<string, number>, votesByParty: Object<string, number>}>}
   *   Map keyed by region key; each value is the seat/vote breakdown described above.
   *   Insertion-ordered by first seat encountered per region.
   */
  static summarizeByRegion(seats) {
    // Map preserves insertion order, so callers iterating the result see regions in
    // the order their first seat appears in `seats` — the seat array is already
    // ordered in a meaningful way (north-to-south for Holyrood lists), and a plain
    // object would not give that guarantee for non-numeric keys.
    const regions = new Map();

    for (const seat of seats) {
      // Bucket by region. Falsy/missing region falls back to 'unknown' so the seat is
      // still aggregated rather than silently dropped — matches the synthetic-others
      // fallback used elsewhere for unattributed data.
      const region = seat.region || "unknown";
      // Lazily create the per-region bucket on first encounter. Pre-allocating empty
      // buckets for every known region would require knowing the region list up front,
      // which this static doesn't have access to.
      if (!regions.has(region)) {
        regions.set(region, { seatsByParty: {}, votesByParty: {} });
      }
      const r = regions.get(region);

      // Increment the seat count for the winning party. Missing winners fall back to
      // `'others'` so the row still appears in the region table rather than being
      // dropped — same reasoning as the region fallback above.
      // Uncalled seats are credited to no party; only their votes below count.
      if (seat.called !== false) {
        const winner = seat.winner || "others";
        r.seatsByParty[winner] = (r.seatsByParty[winner] || 0) + 1;
      }

      // Sum votes per party. See jsdoc for the list-seat duplication caveat: this
      // accumulator is only safe to read as ratios (vote shares), not absolute totals.
      for (const [party, votes] of Object.entries(seat.votes || {})) {
        r.votesByParty[party] = (r.votesByParty[party] || 0) + votes;
      }
    }

    return regions;
  }
}

// ─── Election data ───────────────────────────────────────────────────────────

/**
 * Parsed seat data for a single election load. Used for both the active election and the
 * comparison election — the shape is symmetrical.
 */
export class ElectionData {
  constructor(resultsData, electionName = null) {
    /** Display label of the election this data represents (e.g. "2024 General Election").
     * Null for the comparison ElectionData instance, which never renders a subtitle. */
    this.electionName = electionName;
    this.uncertaintyId = resultsData?.uncertaintyId ?? null;
    this.uncertainty = null;

    /** Pristine normalised seat records as parsed from the results JSON. */
    this.baseSeats = ElectionData.normalizeSeats(resultsData);

    /** Working copy of baseSeats — a defensive clone so holders of currentSeats can't disturb
     * the pristine parse. Currently replaced wholesale (predict projection swaps in a fresh
     * ElectionData via fromSeats) rather than mutated in place. */
    this.currentSeats = this.baseSeats.map((seat) => new Seat(seat));

    /** Map from seat lookup key to currentSeats entry, rebuilt whenever currentSeats is replaced. */
    this.seatsByKey = ElectionData.buildSeatIndex(this.currentSeats);

    /** Same-day special elections held alongside a state's regular race (US Senate payloads),
     * keyed by the state's seat lookup key. Each value is a {@link Seat} carrying the special's
     * `senateClass`, with the regular seat's region. Empty for every other election. */
    this.specials = ElectionData.normalizeSpecials(resultsData, this.seatsByKey);

    /** Aggregated summary of currentSeats (plus any specials): `{data, text}`. Rebuild by
     * reassigning to a new `ElectionSummary` instance whenever currentSeats changes (e.g. after
     * predict-mode projection). */
    this.summary = new ElectionSummary(
      this.currentSeats,
      electionName,
      "all",
      Array.from(this.specials.values()),
    );
  }

  /**
   * Normalizes the optional top-level `specials` array of a raw results payload into a Map of
   * {@link Seat} records keyed by the state's seat lookup key. A special has no region of its
   * own, so it takes the region of the regular seat of the same name (or 'unknown' when the
   * state has none). Entries without a name are skipped; with two specials for one state the
   * first wins. Returns an empty Map when the payload carries no specials.
   * @param {object} resultsData - Parsed results JSON; `specials` is an optional array of raw seats.
   * @param {Map<string, Seat>} seatsByKey - The payload's regular seats by lookup key.
   * @returns {Map<string, Seat>}
   */
  static normalizeSpecials(resultsData, seatsByKey) {
    const specials = new Map();
    if (!Array.isArray(resultsData?.specials)) return specials;
    resultsData.specials.forEach((raw) => {
      if (!raw?.n) return;
      const key = seatLookupKey(raw.n);
      if (specials.has(key)) return;
      const special = Seat.fromRaw(raw);
      special.region = seatsByKey?.get(key)?.region ?? special.region;
      specials.set(key, special);
    });
    return specials;
  }

  /**
   * Normalizes raw pf-results-v4 results data into a canonical array of {@link Seat} records.
   * Returns an empty array if `resultsData.seats` is missing or not an array — never throws
   * on malformed input.
   *
   * @param {object} resultsData - Parsed results JSON. Expected to have a `seats` array;
   *   anything else returns `[]`.
   * @returns {Seat[]} Normalised seat records, one per entry in `resultsData.seats`.
   */
  static normalizeSeats(resultsData) {
    if (!Array.isArray(resultsData?.seats)) return [];
    return resultsData.seats.map((seat) => Seat.fromRaw(seat));
  }

  /**
   * Builds an ElectionData from an already-normalised Seat array, skipping the raw-results
   * normalisation step. Used by predict mode to wrap a projected seat array as a regular
   * ElectionData so the existing render pipeline consumes it unchanged.
   * @param {Seat[]} seats - Already-normalised Seat instances.
   * @param {string|null} electionName - Display label (e.g. 'Predict 2029').
   * @returns {ElectionData}
   */
  static fromSeats(seats, electionName = null) {
    const instance = Object.create(ElectionData.prototype);
    instance.electionName = electionName;
    instance.uncertaintyId = null;
    instance.uncertainty = null;
    instance.baseSeats = seats;
    instance.currentSeats = seats;
    instance.seatsByKey = ElectionData.buildSeatIndex(seats);
    instance.specials = new Map();
    instance.summary = new ElectionSummary(seats, electionName);
    return instance;
  }

  /**
   * Builds a Map from seat lookup key (trimmed lowercase seat name) to seat for fast lookups.
   * @param {Array<{seat: string}>} seats - Seat-shaped objects with a `seat` name property.
   * @returns {Map<string, object>} Map from lowercase seat name key to seat object.
   */
  static buildSeatIndex(seats) {
    const byKey = new Map();
    (seats || []).forEach((seat) => {
      if (!seat?.seat) return;
      byKey.set(seatLookupKey(seat.seat), seat);
    });
    return byKey;
  }
}

// ─── Current ─────────────────────────────────────────────────────────────────

// Manifest ids of exported elections are `{year}-{slug}` (`manifest_id_for_election` in the
// export), so a Senate special's `baselineElectionId` carries the year its seat was last
// contested. The manifest's election entries hold no year field of their own.
const ELECTION_ID_YEAR = /^(\d{4})-/;

/**
 * The year an exported election's manifest id starts with, or null when the id has no
 * `{year}-` prefix (a missing id, or a non-DB entry such as `current-senate`).
 * @param {string|undefined} electionId
 * @returns {number|null}
 */
function electionIdYear(electionId) {
  const match = ELECTION_ID_YEAR.exec(electionId || "");
  return match ? Number(match[1]) : null;
}

class AppState {
  constructor() {
    /** Active view name for the current page load ('election' | 'predict' | 'polltracker').
     * Set by initState from the ?view= URL param, defaulting to 'election'. */
    this.view = "election";

    /**
     * The currently loaded election, spread from its manifest entry with one computed addition.
     * Null before the first load. Sub-properties:
     * - id {string} — unique election key (e.g. 'general-election-2024')
     * - name {string} — display label shown in the nav
     * - type {string} — 'uk_general' | 'holyrood_general' | 'holyrood_uns' | 'model_uns';
     *     mutated to 'model_uns' or 'holyrood_uns' when predict mode activates
     * - parliament {string} — 'westminster' | 'holyrood'
     * - mapId {number} — key into manifest.mapModes for topology and region config
     * - model {boolean|undefined} — true only on prediction elections; gates snippet fetch and predict mode
     * - comparisonElectionId {string|undefined} — id of the election used for swing data
     * - comparisonTotalsOnly {boolean|undefined} — true when that election is on another map, so
     *     only party totals are compared; read through comparesTotalsOnly
     * - byElectionSeats {Set<string>|null} — constituency name set for by-election gain filtering, or null when not a by-election election
     */
    this.currentElection = null;

    /** All elections belonging to the current parliament, filtered from manifest.elections.
     * Set by setState on every page load alongside currentParliament. */
    this.parliamentElections = [];

    /** Parliament key for the currently active parliament tab ('westminster' | 'holyrood').
     * Resolved from the ?parliament= URL param on load, falling back to the manifest defaultElection's parliament. */
    this.currentParliament = "";

    /** Latest poll snippet text for the current parliament, used in subtitle rendering.
     * Empty string until fetched or if the fetch failed. */
    this.predictionSnippet = "";

    /** Parsed poll tracker data: a dense daily timeline plus per-party seats/votePct series.
     * Populated by assigning to state.pollTrackerData when poll tracker mode activates; empty until then. */
    this.pollTrackerData = { timeline: [], seriesByParty: new Map(), hung: [] };

    /** Map from normalised region key to display label for the current election.
     * Built from manifest.regionsByMapId on each election load; used by getRegionLabel. */
    this.currentRegionLabelsByKey = new Map();

    /** True if the current election is a referendum, as flagged in the manifest.
     * Controls visibility of gains/choropleth controls and raw vote counts. */
    this.isReferendumType = false;

    /** Referendum choropleth config `{highParty, lowParty, threshold, metricLabel}` when the
     * current election declares a `referendum` block, else null. Drives the default
     * two-party (e.g. Leave/Remain) map; see `setupChoroplethConfig`. */
    this.referendumConfig = null;

    /** Vote totals panel state.
     * - columns.votes: whether the raw vote-count column is visible. Hidden for predict / model /
     *   referendum elections (no meaningful raw counts) and on the Holyrood 'all' tab (where
     *   constituency and list ballots can't be summed coherently).
     * - columns.votePct: whether the vote-percentage column is visible. Hidden only on the
     *   Holyrood 'all' tab; predict / model / referendum still show vote shares.
     * - columns.comparison: whether the comparison delta columns are visible. True whenever
     *   filteredSeatsComparisonSummary is set.
     * All three are re-derived per render in setupMapData; read via voteTotalsColumnVisible().
     * - mode: id of the active vote-totals tab (e.g. 'all', 'constituency', 'list'). Initialised
     *   in state.init from manifest.mapModes[mapId].voteTotalsViews[0].id; mutated when the user
     *   clicks a different tab.
     */
    this.voteTotals = {
      columns: { votes: true, votePct: true },
      mode: "all",
      expanded: false,
      sort: { key: "seats", direction: "desc" },
    };

    /** Active map filter selections. Mutated by syncMapControlStateFromInputs (DOM → state) on
     * every filter change, by the gains-button click handler, and by resetPrimaryFilters. Read by
     * Seat.matchesPrimaryFilters when computing the visible seat set. */
    this.mapFilters = {
      party: "all",
      region: "all",
      secondParty: "all",
      majorityMin: 0,
      majorityMax: 100,
      gainsOnly: false,
      // Cycle year for the "next up for election" filter (multi-member chambers whose election
      // carries `upcomingElections`, e.g. the Current Senate). 'all' = no cycle filtering.
      upcoming: "all",
    };

    /** Active choropleth selection. Mutated by syncMapControlStateFromInputs and resetChoropleths.
     * Read by this.buildChoroplethConfig and the choropleth render path. */
    this.mapChoropleths = {
      type: "none",
      party: "all",
    };

    /** Whether the "Shade by certainty" box is ticked. Like the filters and choropleths it lasts
     * for one page load, so opening another election starts unticked. The tick has no effect on a
     * map that cannot be shaded; see certaintyShown in uncertainty.js. */
    this.shadeByCertainty = false;

    /** Derived visible-seat slice produced by applying mapFilters to electionData.currentSeats.
     * Recomputed at the top of drawMap; read by the renderers and by the
     * vote-totals tab click handler when it re-summarises without a full re-render.
     * - seatKeys: Set<string> of seat lookup keys that pass the active filters.
     * - seats: Array of current-election seat objects matching seatKeys.
     * - comparisonSeats: Array of comparison-election seat objects keyed by seatKeys (Boolean-filtered);
     *   empty for an election compared by totals only. */
    this.mapSeatsVisible = {
      seatKeys: new Set(),
      seats: [],
      comparisonSeats: [],
    };

    /** Raw topology JSON for the current election, used by renderTopoMap. Null until loaded. */
    this.mapData = null;

    /** Parsed seat data for the current election. ElectionData instance, or null until loaded. */
    this.electionData = null;

    /** Parsed seat data for the comparison election. ElectionData instance, or null when no comparison data. */
    this.comparisonElectionData = null;

    /** Cached choropleth rendering config for the current visible seat set.
     * Set by buildChoroplethConfig; { enabled: false } until first computed. */
    this.choroplethConfig = { enabled: false };

    // Per-render derived data, populated by setupMapData() before each drawMap call
    // and read by drawMap plus the renderers it dispatches to. All initialised to
    // safe empty values so a caller reading them before the first setupMapData run
    // doesn't see undefined.

    /** Manifest mapMode entry for currentElection.mapId. Carries the per-map config
     * (regions, voteTotalsViews, hiddenVoteTotalsParties). Null until
     * setupMapData runs. */
    this.mapConfig = null;

    /** Whether the current chamber includes regional list seats (Holyrood). False until
     * setupMapData runs. Drives the list-seat specialisation (region-table overlay and
     * constituency-only seat list). */
    this.hasListSeats = false;

    /** ElectionSummary.summarize result over mapSeatsVisible.seats — the aggregated summary
     * of the currently visible (filter-passing) seats under the active vote-totals tab.
     * Distinct from electionData.summary, which always covers the unfiltered chamber. */
    this.filteredSeatsSummary = null;

    /** Same as filteredSeatsSummary but over the comparison election (see
     * {@link AppState#comparisonTotalsInputs}). Null when no comparison data is loaded, and for
     * an election compared by totals only while a filter other than region is on. */
    this.filteredSeatsComparisonSummary = null;

    /** The current-side totals the totals table's deltas are measured from, when they differ from
     * filteredSeatsSummary: the visible seats that have a counterpart in the comparison election,
     * with specials left out (see {@link AppState#comparesMatchingSeatsOnly}). Null for every
     * election that compares against the whole comparison election, and when no comparison is loaded.
     * The displayed seat and vote figures always come from filteredSeatsSummary. */
    this.filteredSeatsDeltaSummary = null;

    /** Per-region rollup from ElectionSummary.summarizeByRegion over the chamber's list
     * seats only. Null when the chamber has no list seats. Feeds the region-table
     * overlay and the per-region popup. */
    this.listRegionSummary = null;

    /** Visible seats minus list seats — when the chamber has list seats, the seat-list
     * panel hides them (they appear in the region-table overlay instead). Equals
     * mapSeatsVisible.seats unmodified when no list seats exist. */
    this.listFilteredSeats = [];

    /** Sorted seat-name array used by the autocomplete dropdown. Built from
     * listFilteredSeats so Holyrood searches resolve only to constituencies. */
    this.seatSearchNames = [];

    /** Map of seat-lookup key → display name for the current visible set. Used by
     * selectSeatBySearchQuery and the Holyrood new-boundary name fallback. */
    this.currentSeatNameByKey = new Map();

    /** Seat list panel render state. Rebuilt on every renderSeatList call.
     * - rowByKey {Map<string, HTMLElement>} — seat lookup key → rendered row button.
     *   Used by setSelectedSeatRowByKey and the zoomToSeat flow to find a row without querying the DOM.
     * - selected {HTMLElement|null} — the currently highlighted row, or null when nothing is selected. */
    this.seatList = {
      rowByKey: new Map(),
      selected: null,
    };

    /** Active predict-mode model (FPTPPredict | AMSPredict | null). Populated by
     * activatePredictView in predict-controller.js; null whenever view !== 'predict'. */
    this.predictModel = null;
  }

  /**
   * Resolves manifest defaults into state for the given URL-derived inputs.
   * Called once per page load by initState, after the manifest is hydrated.
   * Throws if no elections are configured for the resolved parliament.
   * @param {string} view - Active view name ('election' | 'predict' | 'polltracker').
   * @param {string|null} parliament - Requested parliament from the URL, or null to use the manifest default.
   * @param {string|null} requestedId - Requested election id from the URL, or null.
   * @returns {Promise<void>}
   */
  async init(view, parliament, requestedId) {
    this.view = view;
    this.currentParliament = parliament || manifest.defaultParliament();
    let parliamentElections = manifest.electionsForParliament(this.currentParliament);
    // A ?parliament= with no elections in this page's manifest (another page's parliament, e.g.
    // ?parliament=westminster on the US page, or a garbage key) falls back to the default
    // parliament rather than throwing below.
    if (!parliamentElections.length) {
      this.currentParliament = manifest.defaultParliament();
      parliamentElections = manifest.electionsForParliament(this.currentParliament);
    }
    this.parliamentElections = parliamentElections;
    let currentElection = parliamentElections.find((e) => e.id === requestedId);
    if (!currentElection) {
      // No ?election= param, or it named an election that doesn't exist in this parliament.
      // Prefer the predict anchor (the live/current election for this parliament) so that
      // bare parliament-tab clicks land on the most relevant view rather than an arbitrary
      // historical election. Fall back to the manifest default, then the first in the list.
      // Hidden elections are skipped here so a bare tab click never lands on one (the anchor
      // itself may be hidden: it then stays the predict-engine seed but
      // must not be the default view); an explicit ?election= id above still resolves them.
      const hidden = new Set(manifest.hiddenElectionIds(this.currentParliament));
      const visibleElections = parliamentElections.filter((e) => !hidden.has(e.id));
      const anchorId = this.getPredictAnchorElectionId();
      currentElection =
        (anchorId && !hidden.has(anchorId)
          ? parliamentElections.find((e) => e.id === anchorId)
          : null) ||
        visibleElections.find((e) => e.id === manifest.defaultElection) ||
        visibleElections[0] ||
        parliamentElections[0];
    }

    if (!currentElection) {
      throw new Error("No elections configured in data/map-modes.json");
    }

    this.currentElection = { ...currentElection };
    this.currentElection.byElectionSeats = this.currentElection.byElectionSeats?.length
      ? new Set(this.currentElection.byElectionSeats)
      : null;
    this.currentRegionLabelsByKey = manifest.buildRegionLabelLookup(this.currentElection.mapId);
    this.isReferendumType = !!this.currentElection.referendum;
    this.referendumConfig =
      this.currentElection.referendum && typeof this.currentElection.referendum === "object"
        ? this.currentElection.referendum
        : null;

    const mapConfig = manifest.mapModes[String(this.currentElection.mapId)];
    this.voteTotals.mode = mapConfig.voteTotalsViews[0].id;

    // Fetch prediction snippet for model elections and poll tracker, where subtitle text references it.
    if (this.view === "polltracker" || this.currentElection.model) {
      this.predictionSnippet = (await manifest.fetchPredictionMeta(this.currentParliament)) ?? "";
    }
  }

  /**
   * Stores topology JSON as state.mapData.
   * @param {object} mapData - Topology JSON.
   * @returns {void}
   */
  setMapData(mapData) {
    this.mapData = mapData;
  }

  /**
   * Wraps raw results JSON in a new ElectionData and stores it as the active election.
   * @param {object} resultsData - Parsed pf-results-v4 JSON.
   * @param {string|null} [electionName] - Display label (e.g. "2024 Election").
   * @returns {void}
   */
  setElectionData(resultsData, electionName = null) {
    this.electionData = new ElectionData(resultsData, electionName);
  }

  /**
   * Wraps an already-normalised Seat array as an ElectionData and stores it as the
   * active election. Used by predict mode to install a projected seat array via the
   * regular state.electionData slot.
   * @param {Seat[]} seats - Already-normalised Seat instances.
   * @param {string|null} [electionName] - Display label (e.g. "Predict 2029").
   * @returns {void}
   */
  setElectionDataFromSeats(seats, electionName = null) {
    this.electionData = ElectionData.fromSeats(seats, electionName);
  }

  /**
   * Wraps raw results JSON in a new ElectionData and stores it as the comparison
   * election (used for swing calculations and the gains-from-baseline column).
   * @param {object} resultsData - Parsed pf-results-v4 JSON.
   * @param {string|null} [electionName] - Display label.
   * @returns {void}
   */
  setComparisonElectionData(resultsData, electionName = null) {
    this.comparisonElectionData = new ElectionData(resultsData, electionName);
  }

  /**
   * Returns a query string URL for the given view in the current parliament.
   * @param {'election'|'predict'|'polltracker'} view - Target view.
   * @param {string} [electionId] - Election id; only used when view is 'election'.
   * @returns {string} Query string URL (e.g. '?view=election&election=2024&parliament=westminster').
   */
  viewUrl(view, electionId) {
    const electionPart =
      view === "election" && electionId ? `&election=${encodeURIComponent(electionId)}` : "";
    return `?view=${view}${electionPart}&parliament=${this.currentParliament}`;
  }

  /**
   * Returns the predict anchor election id for the current parliament, or undefined if not set.
   * @returns {string|undefined}
   */
  getPredictAnchorElectionId() {
    return manifest.parliamentConfig(this.currentParliament).predictAnchorElectionId;
  }

  /**
   * Returns true when the election countdown should be visible: on a prediction / predict
   * view for the current parliament, when that parliament has an upcoming election date set.
   * Hidden in poll tracker view. Parliament-agnostic — each parliament drives its own date,
   * so simultaneously-scheduled parliaments each show their own countdown when viewed.
   * @returns {boolean}
   */
  shouldShowCountdown() {
    if (this.view === "polltracker") return false;
    const cfg = manifest.parliamentConfig(this.currentParliament);
    if (!cfg.nextElectionDate) return false;
    return this.view === "predict" || Boolean(this.currentElection?.model);
  }

  /**
   * For multi-member chambers whose mapMode carries a `senateClassNextElection` map, stamps
   * each member's next-up election year onto `member.up` from its permanent `class`. This lets
   * the cycle filter, tally, and seat popup read `member.up` unchanged while the year itself is
   * manifest-driven and time-aware (resolved at export). No-op when there's no class→year map.
   *
   * `senateSpecialElections` overrides that class year for one member: a special election pulls
   * a single seat forward off its class's normal cycle (Ohio's and Florida's Class-3 seats are
   * contested in 2026, not 2028), so the (seat, class) it names is stamped with the special's
   * year and shows up in the "up in 2026" filter alongside the regular class. That member is
   * also stamped `last` with its baseline election's year (2022), since a special breaks the
   * "last = up − one term" rule the popup otherwise applies.
   *
   * `senateBaselineOverrides` names a seat and class whose last contest was a different
   * election from the rest of its class (Florida and Ohio were filled at 2026 specials, so
   * their Class-3 members are next up in 2028 but were last contested in 2026). The member of
   * that state and class, when next up in the parliament's `nextElectionYear`, is stamped
   * `last` with the override election's year; unlike a special it does not change `up`. The
   * class test keeps a state's other-class seat from inheriting the override.
   * @returns {void}
   */
  #resolveMemberCycles() {
    const cycleMap = this.mapConfig?.senateClassNextElection;
    const specials = this.mapConfig?.senateSpecialElections || [];
    const overrides = this.mapConfig?.senateBaselineOverrides || [];
    if (!cycleMap && !specials.length) return;
    const nextYear = Number(manifest.parliamentConfig(this.currentParliament)?.nextElectionYear);
    const overrideLastBySeat = new Map();
    overrides.forEach((override) => {
      const seatKey = seatLookupKey(override?.seat || "");
      const lastYear = electionIdYear(override?.baselineElectionId);
      if (seatKey && lastYear != null)
        overrideLastBySeat.set(`${seatKey}|${Number(override?.class)}`, lastYear);
    });
    const specialBySeatClass = new Map();
    specials.forEach((special) => {
      const seatKey = seatLookupKey(special?.seat || "");
      if (!seatKey || special?.year == null) return;
      specialBySeatClass.set(`${seatKey}|${Number(special?.class)}`, special);
    });
    this.electionData?.currentSeats?.forEach((seat) => {
      const seatKey = seatLookupKey(seat?.seat || "");
      (seat.members || []).forEach((member) => {
        const special = specialBySeatClass.get(`${seatKey}|${Number(member?.class)}`);
        const year = special?.year ?? cycleMap?.[member?.class];
        if (year != null) member.up = year;
        const lastYear =
          electionIdYear(special?.baselineElectionId) ??
          (year === nextYear
            ? overrideLastBySeat.get(`${seatKey}|${Number(member?.class)}`)
            : undefined);
        if (lastYear != null) member.last = lastYear;
      });
    });
  }

  /**
   * Computes all derived per-render data for the active map view: applies filters,
   * builds the choropleth config, and produces the aggregated summaries plus the
   * list-seat specialisation slice. drawMap calls this once per render and then reads
   * the populated fields off `state` rather than recomputing locally.
   *
   * Sets: mapConfig, hasListSeats, listRegionSummary, listFilteredSeats, seatSearchNames,
   *   currentSeatNameByKey. Also refreshes the mapSeatsVisible slice (via applyMapFilters),
   *   the choroplethConfig (via buildChoroplethConfig), and the vote-totals column flags +
   *   summaries (via recomputeVoteTotalsForMode) as a side effect.
   * @returns {void}
   */
  setupMapData() {
    this.mapConfig = manifest.mapModes[String(this.currentElection.mapId)];
    // Stamp each member's next-up year from its class before filtering, so the cycle filter
    // and tally (which read member.up) see the manifest-driven, time-aware year.
    this.#resolveMemberCycles();

    this.applyMapFilters();
    this.buildChoroplethConfig();

    // Partition the chamber into list / non-list seats in a single pass — the predicate
    // (Seat.isList, a regex test) was previously evaluated three separate times per render
    // (hasListSeats .some, the listRegionSummary .filter, and the listFilteredSeats .filter).
    const chamberListSeats = this.electionData.currentSeats.filter((s) => Seat.isList(s));
    this.hasListSeats = chamberListSeats.length > 0;

    this.recomputeVoteTotalsForMode();

    // List-seat specialisation. Holyrood elections need a per-region rollup for the
    // region-table overlay (list seats render there rather than on the map), and the
    // seat-list panel shows constituencies only — list seats appear in the region table
    // instead. Westminster / by-elections / referenda have no list seats, so both vars
    // stay at their defaults: no region rollup, and the seat list shows every visible
    // seat unmodified.
    this.listRegionSummary = this.hasListSeats
      ? ElectionSummary.summarizeByRegion(chamberListSeats)
      : null;
    this.listFilteredSeats = this.hasListSeats
      ? this.mapSeatsVisible.seats.filter((s) => !Seat.isList(s))
      : this.mapSeatsVisible.seats;

    // Seat search index. Built from listFilteredSeats (not mapSeatsVisible.seats) so that on
    // list elections the autocomplete and postcode-lookup paths only see constituencies — list
    // seats have no map polygon to zoom to, so users reach them via the region table.
    // Two parallel structures are produced:
    //   - currentSeatNameByKey: lookup-key → display name, used to resolve a typed query or
    //     postcode-API constituency name back to the canonical seat name.
    //   - seatSearchNames: alphabetised display names for the autocomplete dropdown.
    // Dedupe-by-key drops collisions where two seats normalise to the same lookup key
    // (e.g. accent variants); the first wins.
    this.currentSeatNameByKey = new Map();
    const seatNames = [];
    this.listFilteredSeats.forEach((seat) => {
      const seatName = String(seat?.seat || "").trim();
      if (!seatName) return;
      const key = seatLookupKey(seatName);
      if (this.currentSeatNameByKey.has(key)) return;
      this.currentSeatNameByKey.set(key, seatName);
      seatNames.push(seatName);
    });
    seatNames.sort((a, b) => a.localeCompare(b));
    this.seatSearchNames = seatNames;
  }

  /**
   * Refreshes the vote-totals fields that depend on the active tab plus the comparison
   * column flags: `voteTotals.columns.{votes, votePct}` and the
   * filteredSeatsSummary / filteredSeatsComparisonSummary aggregates. Called by
   * setupMapData and by the vote-totals tab click handler — the latter avoids the full
   * setupMapData (filters, choropleth, search index) since none of that depends on the
   * active tab.
   *
   * Vote-percent columns are gated by the active tab only — Holyrood 'all' mixes
   * constituency vote counts with list seat counts (ElectionSummary.summarize counts only
   * constituency votes in that mode while seat counts include both, so the mismatch is
   * misleading). The raw vote-count column is gated by tab AND by election capability —
   * predict / model / referendum elections have no meaningful raw counts but still
   * display vote shares. The comparison column is toggled directly from comparisonSummary in the render.
   * @returns {void}
   */
  recomputeVoteTotalsForMode() {
    // A multi-member chamber view has no vote tallies, so both vote columns hide.
    const multiMember = !!this.currentElection.multiMember;
    const electionAllowsVoteCounts = !(
      this.currentElection.model ||
      this.isReferendumType ||
      this.view === "predict" ||
      multiMember
    );
    const tabAllowsVotes = (!this.hasListSeats || this.voteTotals.mode !== "all") && !multiMember;
    this.voteTotals.columns.votePct = tabAllowsVotes;
    this.voteTotals.columns.votes = tabAllowsVotes && electionAllowsVoteCounts;

    const memberFilter = { party: this.mapFilters.party, upcoming: this.mapFilters.upcoming };
    const visibleSpecials = this.visibleSpecials();
    this.filteredSeatsSummary = ElectionSummary.summarize(
      this.mapSeatsVisible.seats,
      this.voteTotals.mode,
      memberFilter,
      visibleSpecials,
    );
    const hasComparison =
      !!this.comparisonElectionData?.currentSeats.length &&
      !(this.comparesTotalsOnly && this.#hasFiltersBesidesRegion());
    this.filteredSeatsComparisonSummary = hasComparison
      ? this.#comparisonSummary(visibleSpecials, memberFilter)
      : null;
    this.filteredSeatsDeltaSummary =
      hasComparison && this.comparesMatchingSeatsOnly
        ? ElectionSummary.summarize(
            this.#matchedSeats().current,
            this.voteTotals.mode,
            memberFilter,
            [],
          )
        : null;
  }

  /**
   * True when the comparison election is on another map (the manifest entry's
   * `comparisonTotalsOnly`), so only party totals can be compared. Many seat names are the same
   * on both maps without being the same place. A projection in the predict view runs against a
   * baseline on its own map, whatever election the URL names, so it is never totals only.
   * @returns {boolean}
   */
  get comparesTotalsOnly() {
    return this.view !== "predict" && Boolean(this.currentElection?.comparisonTotalsOnly);
  }

  /**
   * The comparison election's seat for a seat key: the only way any per-seat change, gain or
   * shading may look one up. Always null when only totals are compared.
   * @param {string} seatKey - A `seatLookupKey` value.
   * @returns {Seat|null}
   */
  comparisonSeatFor(seatKey) {
    if (this.comparesTotalsOnly) return null;
    return this.comparisonElectionData?.seatsByKey.get(seatKey) ?? null;
  }

  /**
   * True when the totals table's seat and vote deltas compare only the states that were up in
   * both elections. This is the US Senate (election type `us_senate`, the same type the export
   * keys its six-years-earlier comparison on): each cycle contests one class of states, so a
   * Senate election and the one six years earlier share only the states of that class, while
   * off-cycle specials (and a state's special folded into the same file) have no counterpart.
   * Comparing everything would show those as gains or losses. Every other election, the US
   * House included, compares against the whole comparison election.
   * @returns {boolean}
   */
  get comparesMatchingSeatsOnly() {
    return this.currentElection?.type === "us_senate";
  }

  /**
   * The visible current seats that also exist in the comparison election, each paired by seat
   * key with its comparison seat. Specials are never part of either list, and neither are
   * off-cycle seats (those carrying a `previous` result): they compare with their own last
   * race, not with the comparison election's seat for the same state.
   * @returns {{current: Seat[], comparison: Seat[]}}
   */
  #matchedSeats() {
    const current = [];
    const comparison = [];
    this.mapSeatsVisible.seats.forEach((seat) => {
      if (seat.previous) return;
      const match = this.comparisonSeatFor(seatLookupKey(seat.seat));
      if (!match) return;
      current.push(seat);
      comparison.push(match);
    });
    return { current, comparison };
  }

  /**
   * The comparison summary behind the totals table's deltas. Votes cover everything
   * {@link AppState#comparisonTotalsInputs} selects, but the SEAT counts leave out each
   * comparison seat whose district is uncalled in the current election, so the seat change
   * compares called seats only (an uncalled seat has no settled winner to be a gain or a loss;
   * it is reported on the "uncalled" line instead). Comparison seats whose key does not exist in
   * the current election still count in full. Without uncalled seats, or when only totals are
   * compared (no seat has a counterpart), it is the plain summary.
   * @param {Seat[]} visibleSpecials - Current specials passing the filters.
   * @param {{party?: string, upcoming?: string}} memberFilter
   * @returns {object} An {@link ElectionSummary.summarize} result.
   */
  #comparisonSummary(visibleSpecials, memberFilter) {
    const inputs = this.comparisonTotalsInputs(visibleSpecials, memberFilter);
    const summary = ElectionSummary.summarize(...inputs);
    if (this.comparesTotalsOnly) return summary;
    const uncalledKeys = (seats) =>
      new Set(
        seats.filter((seat) => seat.called === false).map((seat) => seatLookupKey(seat.seat)),
      );
    const skipSeats = uncalledKeys(this.mapSeatsVisible.seats);
    const skipSpecials = uncalledKeys(visibleSpecials);
    if (!skipSeats.size && !skipSpecials.size) return summary;
    const [seats, mode, filter, specials] = inputs;
    const calledOnly = ElectionSummary.summarize(
      seats.filter((seat) => !skipSeats.has(seatLookupKey(seat.seat))),
      mode,
      filter,
      specials.filter((special) => !skipSpecials.has(seatLookupKey(special.seat))),
    );
    const calledSeats = new Map(calledOnly.parties.map((row) => [row.party, row.seats]));
    summary.parties.forEach((row) => {
      row.seats = calledSeats.get(row.party) ?? 0;
    });
    return summary;
  }

  /**
   * Returns true when any primary map filter differs from its default, i.e. the visible seat
   * set may be a subset of the chamber.
   * @returns {boolean}
   */
  hasActiveFilters() {
    return this.mapFilters.region !== "all" || this.#hasFiltersBesidesRegion();
  }

  /**
   * Returns true when any primary map filter other than the region differs from its default.
   * @returns {boolean}
   */
  #hasFiltersBesidesRegion() {
    const f = this.mapFilters;
    return (
      f.party !== "all" ||
      f.secondParty !== "all" ||
      f.majorityMin !== 0 ||
      f.majorityMax !== 100 ||
      f.gainsOnly ||
      f.upcoming !== "all"
    );
  }

  /**
   * The current election's special-election seats that pass the active filters. Each special is
   * tested on its own result (party, region, majority), not on its state's regular seat, so a
   * party filter counts a party's special win even where the regular race went the other way.
   * Gains-only never matches a special, since it has no comparison seat.
   * @returns {Seat[]}
   */
  visibleSpecials() {
    const specials = Array.from(this.electionData?.specials?.values() ?? []);
    if (!specials.length || !this.hasActiveFilters()) return specials;
    return specials.filter((special) =>
      Seat.matchesPrimaryFilters(
        special,
        null,
        this.mapFilters,
        this.currentElection.byElectionSeats,
      ),
    );
  }

  /**
   * Arguments for the comparison column's {@link ElectionSummary.summarize} call.
   *
   * With no filter active the comparison covers the WHOLE comparison election, not only the
   * seats whose key also exists in the current election. A comparison on a different seat set
   * (US House after reapportionment: 435 districts against the previous cycle's 428 matching
   * keys) would otherwise drop the unmatched comparison seats and misreport the seat change.
   * Per-seat gain/hold labels stay key-matched either way. With a filter active it is the
   * comparison counterparts of the visible seats, as the filter intends.
   *
   * The US Senate ({@link AppState#comparesMatchingSeatsOnly}) always uses the key-matched
   * comparison seats, filter or not, and no specials from the comparison election: only states
   * up in both elections are compared.
   *
   * An election compared by totals only ({@link AppState#comparesTotalsOnly}) has no counterpart
   * seats, so a region filter takes the comparison election's own seats in that region. Any other
   * filter has nothing to compare with, and recomputeVoteTotalsForMode drops the comparison.
   * @param {Seat[]} visibleSpecials - Current specials passing the filters (see {@link AppState#visibleSpecials}).
   * @param {{party?: string, upcoming?: string}} memberFilter
   * @returns {[Seat[], string, object, Seat[]]} Arguments for `ElectionSummary.summarize`.
   */
  comparisonTotalsInputs(visibleSpecials, memberFilter) {
    const comparison = this.comparisonElectionData;
    if (this.comparesMatchingSeatsOnly) {
      return [this.#matchedSeats().comparison, this.voteTotals.mode, memberFilter, []];
    }
    if (!this.hasActiveFilters()) {
      return [
        comparison.currentSeats,
        this.voteTotals.mode,
        memberFilter,
        Array.from(comparison.specials?.values() ?? []),
      ];
    }
    if (this.comparesTotalsOnly) {
      const inRegion = comparison.currentSeats.filter(
        (seat) => normalizeRegionKey(seat.region) === this.mapFilters.region,
      );
      return [inRegion, this.voteTotals.mode, memberFilter, []];
    }
    const comparisonSpecials = visibleSpecials
      .map((special) => comparison.specials?.get(seatLookupKey(special.seat)))
      .filter(Boolean);
    return [
      this.mapSeatsVisible.comparisonSeats,
      this.voteTotals.mode,
      memberFilter,
      comparisonSpecials,
    ];
  }

  /**
   * Recomputes mapSeatsVisible.{seatKeys, seats, comparisonSeats} by applying the active mapFilters
   * to electionData.currentSeats. Reads comparison seats through comparisonSeatFor.
   * @returns {void}
   */
  applyMapFilters() {
    const seatKeys = new Set();
    this.electionData.currentSeats.forEach((seat) => {
      const seatKey = seatLookupKey(seat.seat);
      const comparisonSeat = this.comparisonSeatFor(seatKey);
      if (
        Seat.matchesPrimaryFilters(
          seat,
          comparisonSeat,
          this.mapFilters,
          this.currentElection.byElectionSeats,
        )
      ) {
        seatKeys.add(seatKey);
      }
    });
    this.mapSeatsVisible.seatKeys = seatKeys;
    this.mapSeatsVisible.seats = this.electionData.currentSeats.filter((seat) =>
      seatKeys.has(seatLookupKey(seat.seat)),
    );
    this.mapSeatsVisible.comparisonSeats = Array.from(seatKeys)
      .map((seatKey) => this.comparisonSeatFor(seatKey))
      .filter(Boolean);
  }

  /**
   * Returns option rows for the party filter, second-party filter, and choropleth-party
   * selects. Each row is `{ value, label }` ready for direct <option> rendering.
   *
   * The party set is the union of every key seen as a winner or as a voter across both
   * the current and (when present) comparison elections. Including comparison parties
   * means a party that has since lost all seats still appears as a filter option, so the
   * user can target it in the comparison data. When only totals are compared
   * ({@link AppState#comparesTotalsOnly}) the comparison's parties are left out: its seats
   * are not matched to these, so picking such a party would match nothing.
   *
   * Two normalisations are applied:
   *   - The legacy 'other' key is folded into the canonical 'others'. Older results files
   *     used 'other'; without folding, both would appear as separate rows.
   *   - Seats with no recorded winner contribute the synthetic 'others' key (rather than
   *     being skipped), matching how the rest of the app treats unattributed seats.
   *
   * Rows are sorted by their human-readable party label (via manifest.labelParty), with
   * an 'all parties...' row prepended as the dropdown default.
   *
   * @returns {Array<{value: string, label: string}>} Option rows for <option> rendering.
   */
  mapControlParties() {
    const mergeKey = (key) => (key === "other" ? "others" : key);
    const keys = new Set();
    // Walks one seat array, adding the winner key and every voter key into the shared
    // `keys` set. Run over each seat array to avoid duplicating the scan body.
    // The optional chain handles a null comparisonElectionData (election with no comparison).
    const addFromSeats = (seats) => {
      seats?.forEach((seat) => {
        // An uncalled seat with no leader has no winner key; don't invent an 'others' entry.
        if (seat.winner || seat.called !== false) keys.add(mergeKey(seat.winner || "others"));
        Object.keys(seat.votes || {}).forEach((partyKey) => {
          keys.add(mergeKey(partyKey));
        });
      });
    };
    addFromSeats(this.electionData?.currentSeats);
    if (!this.comparesTotalsOnly) addFromSeats(this.comparisonElectionData?.currentSeats);
    // Specials can carry a party the regular races don't, and the party filter applies to them.
    addFromSeats(Array.from(this.electionData?.specials?.values() ?? []));

    const sorted = Array.from(keys).sort((a, b) =>
      manifest.labelParty(a).localeCompare(manifest.labelParty(b)),
    );

    return [
      { value: "all", label: "all parties..." },
      ...sorted.map((key) => ({ value: key, label: manifest.labelParty(key) })),
    ];
  }

  /**
   * Returns option rows for the region filter select. Each row is `{ value, label }`
   * ready for direct <option> rendering.
   *
   * Walks current seats only — the region list is intrinsic to the active election's map
   * geometry, so there's no equivalent need to extend it from the comparison election.
   * Region keys are normalised (so spelling/case variants collapse onto a single row) and
   * resolved to display labels via getRegionLabel. Seats with no resolvable region key
   * (e.g. a UK-wide referendum row that has no regional breakdown) are dropped.
   *
   * Rows are sorted by label, with an 'all regions...' row prepended as the dropdown default.
   *
   * @returns {Array<{value: string, label: string}>} Option rows for <option> rendering.
   */
  mapControlRegions() {
    const byKey = new Map();
    this.electionData?.currentSeats?.forEach((seat) => {
      const key = normalizeRegionKey(seat.region);
      if (!key || byKey.has(key)) return;
      byKey.set(key, getRegionLabel(seat.region, this.currentRegionLabelsByKey));
    });

    const rows = Array.from(byKey.entries())
      .map(([value, label]) => ({ value, label }))
      .sort((a, b) => a.label.localeCompare(b.label));

    return [{ value: "all", label: "all regions..." }, ...rows];
  }

  /**
   * Distinct "next up for election" cycle years across the current seats' members, ascending,
   * for the upcoming-elections filter dropdown. Derived from the data (each member's `up`
   * year), so the option list tracks the loaded snapshot automatically.
   *
   * @returns {Array<{value: string, label: string}>} Option rows, with an 'all cycles...' default.
   */
  mapControlUpcomingYears() {
    const years = new Set();
    this.electionData?.currentSeats?.forEach((seat) => {
      (seat.members || []).forEach((member) => {
        const year = Number(member?.up);
        if (Number.isFinite(year)) years.add(year);
      });
    });

    const rows = Array.from(years)
      .sort((a, b) => a - b)
      .map((year) => ({ value: String(year), label: String(year) }));

    return [{ value: "all", label: "all cycles..." }, ...rows];
  }

  /**
   * Returns true when both choropleth dropdowns have been changed from their defaults
   * (type 'none', party 'all'), meaning the user has selected a real choropleth metric.
   * @returns {boolean}
   */
  choroplethOptionsSelected() {
    return this.mapChoropleths.type !== "none" && this.mapChoropleths.party !== "all";
  }

  /**
   * Builds the choropleth rendering configuration for visible seats (this.mapSeatsVisible.seatKeys).
   * Returns { enabled: false } when no choropleth is selected.
   * For voteShareChange returns a diverging red-white-blue scale; for voteShare returns a white-to-party-colour scale.
   * Includes valueBySeatKey, toColour, and legend metadata.
   * Sets this.choroplethConfig. { enabled: false } when no choropleth is active;
   * otherwise enabled is true with valueBySeatKey, toColour, and legend metadata.
   * legendText is absent for the referendum kind, which uses only the legend object.
   *
   * Layering note: this builds d3 colour scales + legend metadata (presentation concerns) inside
   * the state layer, so state.js carries a d3 dependency. Kept here deliberately for now — the
   * `toColour`/legend output is consumed wholesale by dom.js. If state.js needs to become
   * d3-free / Node-testable, move the scale construction into the render layer and have this
   * method emit only the raw values + scale kind.
   * @returns {void}
   */
  buildChoroplethConfig() {
    // Multi-member chambers (composition snapshots, no votes) have no vote-share metric to
    // colour by — disable choropleths without touching the user's selection, which stays
    // intact for other elections. The choropleths control is also hidden for these maps.
    if (this.currentElection?.multiMember) {
      this.choroplethConfig = { enabled: false };
      return;
    }
    const visibleSeatKeys = this.mapSeatsVisible.seatKeys;
    if (!this.choroplethOptionsSelected() && !this.isReferendumType) {
      this.choroplethConfig = { enabled: false };
      return;
    }
    if (visibleSeatKeys.size === 0) {
      this.choroplethConfig = { enabled: false };
      return;
    }

    const config = { enabled: true };
    const valueBySeatKey = new Map();
    const values = [];

    // Referendum elections render a Leave-share map by default, but a user can still
    // pick choropleth dropdown options to override that. Only treat this as the
    // referendum special case when the dropdowns are at their defaults.
    const isReferendumTypeWithDefaults = this.isReferendumType && !this.choroplethOptionsSelected();
    const isDelta = this.mapChoropleths.type === "voteShareChange";

    // Referendum choropleth params, manifest-driven via the election's `referendum` block.
    // Defaults preserve the legacy EU-referendum behaviour when the block is absent/partial
    // (e.g. an election that still sets `referendum: true`).
    const refCfg = this.referendumConfig || {};
    const refHighParty = refCfg.highParty || "leave";
    const refLowParty = refCfg.lowParty || "remain";
    const refThreshold = Number.isFinite(refCfg.threshold) ? refCfg.threshold : 50;
    const refMetricLabel = refCfg.metricLabel || "Leave vote share";

    // Walk all seats to compute the choropleth metric value for each visible seat.
    // Seats outside visibleSeatKeys are skipped (they are filtered out on the map).
    // Null metric values (e.g. a voteShareChange where the comparison seat is missing)
    // are silently dropped rather than breaking the colour scale.
    this.electionData.currentSeats.forEach((seat) => {
      const seatKey = seatLookupKey(seat.seat);
      if (!visibleSeatKeys.has(seatKey)) return;
      let value;
      if (isReferendumTypeWithDefaults) {
        value = Seat.voteSharePct(seat, refHighParty);
      } else {
        const comparisonSeat = this.comparisonSeatFor(seatKey);
        value = Seat.choroplethValue(seat, comparisonSeat, isDelta, this.mapChoropleths.party);
        if (value === null) return;
      }
      valueBySeatKey.set(seatKey, value);
      values.push(value);
    });

    // Belt-and-braces: visibleSeatKeys.size > 0 above gets the common case, but we can still
    // end up empty here if all seats return null metric values (e.g. voteShareChange with no comparison data).
    if (!values.length) {
      this.choroplethConfig = { enabled: false };
      return;
    }

    config.valueBySeatKey = valueBySeatKey;

    const minValue = Math.min(...values);
    const maxValue = Math.max(...values);
    // Referendum-with-defaults uses a fixed Leave/Remain colour scale with no party association,
    // so partyLabel and partyColour are unused in that branch. Set to empty string to avoid
    // passing them into legend text that doesn't need them.
    const partyLabel = isReferendumTypeWithDefaults
      ? ""
      : manifest.labelParty(this.mapChoropleths.party);
    const partyColour = isReferendumTypeWithDefaults
      ? ""
      : manifest.colourParty(this.mapChoropleths.party);

    // Near-white used as the neutral/zero anchor across all colour scales.
    const neutralColour = "#f8fbff";

    let kind;
    if (isReferendumTypeWithDefaults) kind = "referendum";
    else if (isDelta) kind = "delta";
    else if (Math.abs(maxValue - minValue) < 1e-9) kind = "uniform";
    else kind = "absolute";

    switch (kind) {
      case "referendum": {
        // Three-point scale anchored at the configured threshold (50% for EU). Low high-party
        // share maps to the low-party colour, high share to the high-party colour. Both colours
        // come from the manifest so they stay in sync with the party list. Party pair, threshold,
        // and metric label are driven by the election's `referendum` block.
        const highColour = manifest.colourParty(refHighParty);
        const lowColour = manifest.colourParty(refLowParty);
        // d3.scaleLinear requires a monotonic domain. Normally minValue < threshold < maxValue,
        // but a filter that leaves only seats on one side of the threshold (e.g. party=Leave on
        // the EU map) can push minValue above — or maxValue below — refThreshold, producing a
        // non-monotonic [min, threshold, max] that d3 interpolates incorrectly. Clamp the
        // threshold anchor into [minValue, maxValue] so the domain is always non-decreasing; the
        // degenerate one-sided case collapses to a clean two-stop scale.
        const midPoint = clampNumber(refThreshold, minValue, maxValue);
        const scale = d3
          .scaleLinear()
          .domain([minValue, midPoint, maxValue])
          .range([lowColour, neutralColour, highColour]);
        config.toColour = (value) => scale(value);
        config.legend = {
          isDelta: true,
          title: refMetricLabel,
          startColour: lowColour,
          midColour: neutralColour,
          endColour: highColour,
          minLabel: `${formatPct(minValue)}%`,
          midLabel: `${refThreshold}%`,
          maxLabel: `${formatPct(maxValue)}%`,
        };
        break;
      }
      case "delta": {
        // Symmetric diverging scale centred on zero. maxAbs is the largest absolute swing
        // across visible seats, so both ends are equidistant and colour distance correctly
        // encodes magnitude. The tiny floor prevents a degenerate single-point domain when
        // all swings happen to be exactly zero.
        const maxAbs = Math.max(...values.map((value) => Math.abs(value)), 0.000001);
        const scale = d3
          .scaleLinear()
          .domain([-maxAbs, 0, maxAbs])
          .range(["#991b1b", neutralColour, "#1d4ed8"]);
        config.toColour = (value) => scale(value);
        config.legendText = `${partyLabel} vote share change (${formatSigned(maxAbs, 2)} max abs)`;
        config.legend = {
          isDelta: true,
          title: `${partyLabel} vote share change`,
          startColour: "#991b1b",
          midColour: neutralColour,
          endColour: "#1d4ed8",
          minLabel: formatSigned(-maxAbs, 2),
          midLabel: "0",
          maxLabel: formatSigned(maxAbs, 2),
        };
        break;
      }
      case "uniform": {
        // Every visible seat has an identical value — there is no range to interpolate.
        // Paint flat in the party colour to signal presence without implying a gradient.
        config.toColour = () => partyColour;
        config.legendText = `${partyLabel} vote share (uniform)`;
        break;
      }
      case "absolute": {
        // Linear near-white → party-colour scale across the actual value range.
        // Darker seats have a stronger showing for the selected party.
        const scale = d3
          .scaleLinear()
          .domain([minValue, maxValue])
          .range([neutralColour, partyColour]);
        config.toColour = (value) => scale(value);
        config.legendText = `${partyLabel} vote share (${formatPct(minValue)} to ${formatPct(maxValue)})`;
        config.legend = {
          isDelta: false,
          title: `${partyLabel} vote share`,
          startColour: neutralColour,
          endColour: partyColour,
          minLabel: formatPct(minValue),
          maxLabel: formatPct(maxValue),
        };
        break;
      }
    }

    this.choroplethConfig = config;
  }

  /**
   * Returns whether the named column should be visible in the vote totals panel.
   * @param {string} column - Column key in this.voteTotals.columns (e.g. 'votes').
   * @returns {boolean}
   */
  voteTotalsColumnVisible(column) {
    return !!this.voteTotals.columns[column];
  }

  /**
   * Updates voteTotals.sort: toggles direction if the same key is re-selected, otherwise
   * switches to the new key with a default direction.
   * @param {string} sortKey - Column key to sort by (e.g. 'seats', 'votes', 'party').
   * @returns {void}
   */
  setSortDirection(sortKey) {
    if (this.voteTotals.sort.key === sortKey) {
      this.voteTotals.sort.direction = this.voteTotals.sort.direction === "asc" ? "desc" : "asc";
      return;
    }
    this.voteTotals.sort.key = sortKey;
    this.voteTotals.sort.direction = sortKey === "party" ? "asc" : "desc";
  }

  /**
   * Resets all primary filter state (party, region, second party, majority range, gains toggle)
   * to their defaults. Does not sync UI controls or re-render — callers are responsible for both.
   * @returns {void}
   */
  resetFilters() {
    this.mapFilters.party = "all";
    this.mapFilters.region = "all";
    this.mapFilters.secondParty = "all";
    this.mapFilters.majorityMin = 0;
    this.mapFilters.majorityMax = 100;
    this.mapFilters.gainsOnly = false;
    this.mapFilters.upcoming = "all";
  }

  /**
   * Resets choropleth type and party to defaults.
   * Does not sync UI controls or re-render — callers are responsible for both.
   * @returns {void}
   */
  resetChoropleths() {
    this.mapChoropleths.type = "none";
    this.mapChoropleths.party = "all";
  }
}

export const state = new AppState();

/**
 * Builds a URLSearchParams for the given view, setting/removing the election and predict
 * params as appropriate — the inverse of the URL parsing in {@link AppState#init}. The
 * predict payload is sourced from `state.predictModel.serialize()` when view==='predict'.
 * Lives here (rather than in the orchestrator) so both electionmaps.js and the predict
 * controller can serialise routes without a circular import.
 * @param {string} view - View name to set ('election' | 'predict' | 'polltracker').
 * @returns {URLSearchParams}
 */
export function buildRouteSearchParams(view) {
  const params = new URLSearchParams(window.location.search);
  params.set("view", view);
  if (view !== "predict") params.delete("predict");

  if (view === "polltracker") {
    params.delete("election");
    return params;
  }

  if (view === "predict" && state.predictModel) {
    // Reflect the model's current state in the URL. When the model hasn't been built
    // yet (activateElection runs first and calls this before activatePredictView), leave
    // any incoming `?predict=` payload alone so the shared scenario can be deserialised.
    const payload = state.predictModel.serialize();
    if (payload) params.set("predict", payload);
    else params.delete("predict");
  }

  if (state.currentElection.id) {
    params.set("election", state.currentElection.id);
  }
  return params;
}

// ─── Init ────────────────────────────────────────────────────────────────────

/**
 * Initialises shared state for a page load: sets the manifest, hydrates lookup maps,
 * and resolves initial URL params into state.
 * @param {object} manifestData - Raw manifest object from map-modes.json.
 * @param {string} view - Active view name ('election' | 'predict' | 'polltracker').
 * @returns {Promise<void>}
 */
export async function initState(manifestData, view) {
  manifest.init(manifestData);
  const params = new URLSearchParams(window.location.search);
  await state.init(view, params.get("parliament"), params.get("election"));
}
