// Published uncertainty is optional. Keep decoding and display rules independent of the DOM.

import { formatInt } from "./utils.js";

function finite(value, min = 0, max = Infinity) {
  return typeof value === "number" && Number.isFinite(value) && value >= min && value <= max;
}

function validRange(values, length, max = Infinity) {
  return (
    Array.isArray(values) &&
    values.length === length &&
    values.every(
      (value, index) => finite(value, 0, max) && (index === 0 || value >= values[index - 1]),
    )
  );
}

/** Normalize compact seat rows, or defensively copy an already normalized party map. */
export function decodeSeatUncertainty(value, resolveParty) {
  const entries = Array.isArray(value)
    ? value.map((row) => (Array.isArray(row) ? [row[0], row.slice(1)] : []))
    : Object.entries(value || {});
  const result = {};
  for (const [party, band] of entries) {
    if (
      party == null ||
      !Array.isArray(band) ||
      band.length !== 3 ||
      !validRange(band.slice(0, 2), 2, 100) ||
      !finite(band[2], 0, 1)
    )
      continue;
    result[resolveParty(party)] = [...band];
  }
  return result;
}

/**
 * Decode public identifiers once, when a matching summary arrives. Only what the page shows is
 * kept: each party's seat range and its majority and largest-party chances, and, where the file
 * has them, its ranges on each ballot (null where it does not). The file's simulated
 * mean seats are left behind, because every seat number on the page is the map count.
 */
export function decodeUncertainty(payload, identity, resolveParty, regionsById) {
  if (
    !identity ||
    payload?.schema !== "pf-uncertainty-v1" ||
    payload.uncertaintyId !== identity ||
    !finite(payload.interval, 0, 1) ||
    payload.interval === 0 ||
    !Number.isInteger(payload.simulations) ||
    payload.simulations <= 0 ||
    !payload.national?.parties
  )
    return null;
  /** One figure's ranges by party, or null when the file does not have it. */
  function decodeRanges(ranges, length, max) {
    if (!ranges) return null;
    return Object.fromEntries(
      Object.entries(ranges)
        .filter(([, range]) => validRange(range, length, max))
        .map(([id, range]) => [resolveParty(id), [...range]]),
    );
  }
  function decodeBlock(block) {
    const parties = {};
    for (const [id, row] of Object.entries(block?.parties || {})) {
      if (!validRange(row?.s, 3)) continue;
      parties[resolveParty(id)] = {
        s: [...row.s],
        pm: finite(row.pm, 0, 1) ? row.pm : null,
        pl: finite(row.pl, 0, 1) ? row.pl : null,
      };
    }
    return {
      parties,
      hung: finite(block?.hung, 0, 1) ? block.hung : null,
      constituencySeats: decodeRanges(block?.constituency_seats, 3),
      listSeats: decodeRanges(block?.list_seats, 3),
      listVote: decodeRanges(block?.list_vote, 2, 100),
    };
  }
  const national = decodeBlock(payload.national);
  if (!Object.keys(national.parties).length) return null;
  const regions = {};
  for (const [id, block] of Object.entries(payload.regions || {})) {
    const region = regionsById.get(Number(id));
    if (region) regions[region] = decodeBlock(block);
  }
  return { ...payload, national, regions };
}

/**
 * The stored simulation the current view shows: only the saved model result has one, never a
 * user-created scenario. The one gate for every simulated figure on the map page (subtitle,
 * table, popups, notes).
 */
export function activeUncertainty(state) {
  return state.view === "election" && state.currentElection?.model
    ? (state.electionData?.uncertainty ?? null)
    : null;
}

// --- shade by certainty ---

/**
 * The steps of the "Shade by certainty" map, surest first: the lowest chance each covers, how
 * much of the winner's colour it keeps (the rest is white), and its legend text. The palest keeps
 * enough of a bright party colour to stand apart from the grey of filtered-out seats. Others is
 * itself grey, so its palest step is close to that one.
 */
export const CERTAINTY_STEPS = [
  { min: 0.9, strength: 1, label: "90% or more" },
  { min: 0.75, strength: 0.75, label: "75% to under 90%" },
  { min: 0.6, strength: 0.54, label: "60% to under 75%" },
  { min: 0, strength: 0.36, label: "Under 60%" },
];

/** An opaque `#rrggbb` mix of white and `strength` (0 to 1) of a `#rrggbb` colour. */
export function mixWithWhite(colour, strength) {
  if (strength >= 1) return colour;
  const channels = [1, 3, 5].map((start) => {
    const value = Number.parseInt(colour.slice(start, start + 2), 16);
    return Math.round(255 - (255 - value) * strength)
      .toString(16)
      .padStart(2, "0");
  });
  return `#${channels.join("")}`;
}

/** The winner's colour in the step its chance of winning the seat falls in. */
export function certaintyColour(colour, chance) {
  return mixWithWhite(colour, CERTAINTY_STEPS.find((step) => chance >= step.min).strength);
}

/** The seats with a place on the map: list seats have none, and no chance of their own. */
export function seatsOnMap(seats) {
  return seats.filter((seat) => !seat.isListSeat());
}

/**
 * Whether the map can be shaded by certainty: a saved run whose called seats on the map all carry
 * their winner's chance, coloured by winner rather than as a choropleth. A run missing any of
 * those chances is not offered, because no step would be true of the seat without one.
 */
export function certaintyAvailable(state) {
  if (!activeUncertainty(state) || state.choroplethConfig?.enabled) return false;
  const called = seatsOnMap(state.electionData.currentSeats).filter(
    (seat) => seat.fillKind() === "called",
  );
  return called.length > 0 && called.every((seat) => seat.u[seat.winner]);
}

/** Whether the map is shaded by certainty now: the box is ticked and applies to this map. */
export function certaintyShown(state) {
  return state.shadeByCertainty && certaintyAvailable(state);
}

// --- totals ---

/** Each totals tab's seat ranges by party, from a decoded block. */
const TAB_SEAT_RANGES = {
  all: (block) =>
    Object.fromEntries(Object.entries(block.parties).map(([party, row]) => [party, row.s])),
  constituency: (block) => block.constituencySeats,
  list: (block) => block.listSeats,
};

/**
 * The seat ranges of the open totals tab by party, each `[lo, median, hi]`. Whole-country and
 * exactly-one-region totals have them stored; arbitrary slices do not, nor does a run or region
 * stored without the tab's figures, and these give null.
 */
export function seatRangesForTotals(state) {
  const summary = activeUncertainty(state);
  const filters = state.mapFilters;
  if (
    !summary ||
    filters.party !== "all" ||
    filters.secondParty !== "all" ||
    filters.majorityMin !== 0 ||
    filters.majorityMax !== 100 ||
    filters.gainsOnly ||
    filters.upcoming !== "all" ||
    typeof filters.region !== "string"
  )
    return null;
  const block = filters.region === "all" ? summary.national : summary.regions[filters.region];
  const ranges = block && TAB_SEAT_RANGES[state.voteTotals.mode]?.(block);
  return ranges && Object.keys(ranges).length ? ranges : null;
}

/**
 * Whether the note on reading Seats beside its range applies to the open totals tab. It explains
 * close constituency contests, so not on the List tab: those seats are shared out by D'Hondt.
 */
export function seatsNoteApplies(state) {
  return state.voteTotals.mode !== "list" && seatRangesForTotals(state) !== null;
}

export function uncertaintyNumber(value) {
  return Number(value.toFixed(2)).toString();
}

export function uncertaintyRange(values, suffix = "") {
  if (!Array.isArray(values) || values.length < 2) return "—";
  return `${uncertaintyNumber(values[0])}–${uncertaintyNumber(values.at(-1))}${suffix}`;
}

/**
 * A probability as an unclamped whole percentage: the one rounding behind every displayed odds
 * figure, so a cut-off or tie judged on it always agrees with the text the reader sees.
 */
function probabilityPercent(value) {
  // Strip float noise before rounding: value * 100 lands just below an exact half-percent
  // (0.145 * 100 is 14.499...). Rounding to 12 significant digits fixes that without rounding
  // twice, so inputs at any published precision (3 dp now, 4 dp in older files) round correctly.
  return Math.round(Number((value * 100).toPrecision(12)));
}

/**
 * A published probability as a whole percentage. At the default 10,000 simulations its Monte
 * Carlo standard error reaches half a percentage point, so finer figures are noise; and no run
 * proves an outcome certain or impossible, so the ends read "<1%" and ">99%", never "0%" or "100%".
 */
export function formatProbability(value) {
  const percent = probabilityPercent(value);
  if (percent < 1) return "<1%";
  if (percent > 99) return ">99%";
  return `${percent}%`;
}

/** Text only: the caller escapes it or assigns textContent. */
export function seatUncertaintyText(band) {
  if (!band) return "";
  return `(${uncertaintyRange(band.slice(0, 2))}%) · win ${formatProbability(band[2])}`;
}

/**
 * A party's list vote and list seat ranges in one region, e.g. "(18.2–27.4%) · 2–4 seats", from
 * the region's decoded block. "" where the run has neither. Text only.
 */
export function listUncertaintyText(block, party) {
  const vote = block?.listVote?.[party];
  const seats = block?.listSeats?.[party];
  return [
    ...(vote ? [`(${uncertaintyRange(vote)}%)`] : []),
    ...(seats ? [`${uncertaintyRange(seats)} seats`] : []),
  ].join(" · ");
}

// --- headline ---

/**
 * The subtitle's second line for a saved run: the simulated chances, never a seat number, e.g.
 * "In 10,000 simulations: hung parliament 63% · Labour largest party 99%". It gives the most
 * likely outcome (the highest of the hung chance and each party's majority chance), the hung
 * chance when that is not it, then the party most often ahead on seats. Every rival showing the
 * same percentage as the leader is listed too, so a tie is never settled by a decimal the reader
 * cannot see. "" without national odds. Text only.
 */
export function simulatedChances(summary, labelParty) {
  if (!summary) return "";
  const { parties, hung } = summary.national;
  const rows = Object.entries(parties)
    .filter(([, row]) => row.pl !== null && row.pm !== null)
    .map(([party, row]) => ({ name: labelParty(party), majority: row.pm, largest: row.pl }))
    .sort((a, b) => a.name.localeCompare(b.name));
  if (!rows.length || hung === null) return "";
  /** The rows level with the highest chance as displayed, in name order. */
  const leading = (key, floor = 0) => {
    const best = formatProbability(Math.max(floor, ...rows.map((row) => row[key])));
    return rows.filter((row) => formatProbability(row[key]) === best);
  };
  const majorities = leading("majority", hung).map(
    (row) => `${row.name} majority ${formatProbability(row.majority)}`,
  );
  const hungChance = `hung parliament ${formatProbability(hung)}`;
  const hungLeads = rows.every(
    (row) => probabilityPercent(row.majority) <= probabilityPercent(hung),
  );
  const chances = [
    ...(hungLeads ? [hungChance, ...majorities] : [...majorities, hungChance]),
    ...leading("largest").map(
      (row) => `${row.name} largest party ${formatProbability(row.largest)}`,
    ),
  ];
  return `In ${formatInt(summary.simulations)} simulations: ${chances.join(" · ")}`;
}
