import { beforeEach, describe, expect, it } from "vitest";
import { ElectionData, manifest, Seat, state } from "../state.js";
import {
  activeUncertainty,
  decodeUncertainty,
  formatProbability,
  listUncertaintyText,
  seatRangesForTotals,
  seatUncertaintyText,
  simulatedChances,
  uncertaintyRange,
} from "../uncertainty.js";

function publicSummary() {
  return {
    schema: "pf-uncertainty-v1",
    uncertaintyId: "matching-run",
    interval: 0.9,
    simulations: 10000,
    basis: "90% ranges from 10,000 simulations.",
    national: {
      parties: {
        1: { v: [22.8, 30.6], s: [220, 301, 376], m: 298, pm: 0.306, pl: 0.97 },
        4: { v: [18.1234, 27.5678], s: [80, 120, 150], m: 117, pm: 0, pl: 0.03 },
      },
      hung: 0.694,
    },
    regions: { 12: { parties: { 1: { v: [30, 40], s: [20, 30, 40], m: 31 } } } },
  };
}

function decoded(payload = publicSummary()) {
  return decodeUncertainty(
    payload,
    "matching-run",
    (party) => manifest.resolvePartyRef(party),
    manifest.regionsById,
  );
}

beforeEach(() => {
  manifest.init({
    parties: [
      { id: 1, key: "labour", name: "Labour" },
      { id: 4, key: "conservative", name: "Conservative" },
    ],
    mapModes: { 1: { regions: [{ id: 12, name: "North East" }] } },
  });
  state.currentElection = { model: true, mapId: 1 };
  state.view = "election";
  state.voteTotals.mode = "all";
  state.mapFilters = {
    party: "all",
    secondParty: "all",
    region: "all",
    gainsOnly: false,
    majorityMin: 0,
    majorityMax: 100,
    upcoming: "all",
  };
  state.electionData = new ElectionData({
    uncertaintyId: "matching-run",
    seats: [
      {
        n: "Test",
        r: 12,
        w: 1,
        p: [
          [1, 60],
          [4, 40],
        ],
        u: [[1, 50, 70, 0.87654]],
      },
    ],
  });
  state.electionData.uncertainty = decoded();
});

describe("seat uncertainty", () => {
  it("keeps party-ID-aligned bands and isolates raw, base and cloned seat arrays", () => {
    const raw = {
      n: "Test",
      p: [
        [4, 40],
        [1, 60],
      ],
      u: [[1, 50, 70, 0.9]],
    };
    const seat = Seat.fromRaw(raw);
    const copy = new Seat(seat);
    raw.u[0][1] = 1;
    copy.u.labour[0] = 2;
    expect(seat.u).toEqual({ labour: [50, 70, 0.9] });
    expect(copy.u.conservative).toBeUndefined();
    expect(state.electionData.baseSeats[0].u).toEqual(state.electionData.currentSeats[0].u);
    expect(state.electionData.baseSeats[0].u.labour).not.toBe(
      state.electionData.currentSeats[0].u.labour,
    );
  });

  it("rejects malformed ranges and odds and leaves ordinary seats unchanged", () => {
    expect(Seat.fromRaw({ u: [[1, 70, 50, 0.2], [4, 10, 30, 12], null] }).u).toEqual({});
    expect(new Seat({}).u).toEqual({});
  });

  it("formats share ranges at two decimals and the win chance as a whole percentage", () => {
    expect(seatUncertaintyText([23.123456, 38.987654, 0.87654])).toBe("(23.12–38.99%) · win 88%");
    expect(seatUncertaintyText([0, 100, 0])).toBe("(0–100%) · win <1%");
    expect(seatUncertaintyText([40, 60, 1])).toBe("(40–60%) · win >99%");
    expect(seatUncertaintyText(undefined)).toBe("");
    expect(uncertaintyRange([220, 301, 376])).toBe("220–376");
    expect(uncertaintyRange(undefined)).toBe("—");
  });
});

describe("published probabilities", () => {
  it.each([
    [0, "<1%"],
    [0.004, "<1%"],
    [0.005, "1%"],
    [0.5, "50%"],
    [0.994, "99%"],
    [0.995, ">99%"],
    [1, ">99%"],
    // Exact half-percents that value * 100 puts just below the half.
    [0.145, "15%"],
    [0.285, "29%"],
    [0.565, "57%"],
    // Four-place inputs (older published files) round once, not via tenths.
    [0.0049, "<1%"],
    [0.9949, "99%"],
    [0.1449, "14%"],
  ])("shows %s as %s", (value, text) => {
    expect(formatProbability(value)).toBe(text);
  });
});

describe("uncertainty totals and headline", () => {
  it("maps identifiers to canonical keys and uses national or one-region ranges", () => {
    expect(seatRangesForTotals(state).labour).toEqual([220, 301, 376]);
    state.mapFilters.region = "northeast";
    expect(seatRangesForTotals(state).labour).toEqual([20, 30, 40]);
    expect(seatRangesForTotals(state).conservative).toBeUndefined();
  });

  it("has no stored totals for a region stored without party rows", () => {
    state.electionData.uncertainty.regions.northeast = { parties: {}, hung: null };
    state.mapFilters.region = "northeast";
    expect(seatRangesForTotals(state)).toBeNull();
  });

  it.each([
    ["party", "labour"],
    ["secondParty", "conservative"],
    ["gainsOnly", true],
    ["majorityMin", 1],
    ["majorityMax", 99],
    ["upcoming", "2026"],
    ["region", ["northeast", "london"]],
    ["region", "northeast,london"],
  ])("hides ranges for the unsupported %s filter", (filter, value) => {
    state.mapFilters[filter] = value;
    expect(seatRangesForTotals(state)).toBeNull();
  });

  it("keeps the national chances under a region filter", () => {
    state.mapFilters.region = "northeast";
    expect(simulatedChances(activeUncertainty(state), (party) => manifest.labelParty(party))).toBe(
      "In 10,000 simulations: hung parliament 69% · Labour largest party 97%",
    );
  });

  it("suppresses stored uncertainty for real elections and user predictions", () => {
    state.currentElection.model = false;
    expect(activeUncertainty(state)).toBeNull();
    state.currentElection.model = true;
    state.view = "predict";
    expect(seatRangesForTotals(state)).toBeNull();
    state.view = "election";
    state.setElectionDataFromSeats(state.electionData.currentSeats);
    expect(activeUncertainty(state)).toBeNull();
  });

  it("rejects a mismatched artifact and does not fabricate invalid or missing party ranges", () => {
    const payload = publicSummary();
    payload.uncertaintyId = "another-run";
    expect(decoded(payload)).toBeNull();
    payload.uncertaintyId = "matching-run";
    payload.national.parties[4].s = [150, 120, 80];
    expect(decoded(payload).national.parties.conservative).toBeUndefined();
    expect(decoded(null)).toBeNull();
  });

  it("has no uncertainty when every national party's seat range is invalid", () => {
    const payload = publicSummary();
    payload.national.parties[1].s = [376, 301, 220];
    payload.national.parties[4].s = null;
    expect(decoded(payload)).toBeNull();
  });

  it("keeps only what the page shows, never the simulated mean or whole seats", () => {
    const payload = publicSummary();
    payload.national.parties[1].mean = 297.84;
    expect(decoded(payload).national.parties.labour).toEqual({
      s: [220, 301, 376],
      pm: 0.306,
      pl: 0.97,
    });
  });
});

describe("ranges by ballot", () => {
  /** The same run with each ballot's ranges; Conservatives have no row in the region's block. */
  function twoBallots() {
    const payload = publicSummary();
    payload.national.constituency_seats = { 1: [30, 40, 50], 4: [0, 0, 1] };
    payload.national.list_seats = { 1: [0, 2, 5], 4: [9, 12, 15] };
    payload.regions[12].constituency_seats = { 1: [3, 4, 6], 4: [0, 0, 0] };
    payload.regions[12].list_seats = { 1: [0, 0, 0], 4: [1, 2, 3] };
    payload.regions[12].list_vote = { 1: [20.1, 28.4], 4: [10, 15.5] };
    return payload;
  }

  it("gives each tab its own seat ranges, nationally and for one region", () => {
    state.electionData.uncertainty = decoded(twoBallots());
    const ranges = (mode, region) => {
      state.voteTotals.mode = mode;
      state.mapFilters.region = region;
      return seatRangesForTotals(state);
    };
    expect(ranges("all", "all").labour).toEqual([220, 301, 376]);
    expect(ranges("constituency", "all")).toEqual({
      labour: [30, 40, 50],
      conservative: [0, 0, 1],
    });
    expect(ranges("list", "all")).toEqual({ labour: [0, 2, 5], conservative: [9, 12, 15] });
    expect(ranges("all", "northeast")).toEqual({ labour: [20, 30, 40] });
    expect(ranges("constituency", "northeast").labour).toEqual([3, 4, 6]);
    expect(ranges("list", "northeast")).toEqual({ labour: [0, 0, 0], conservative: [1, 2, 3] });
    state.mapFilters.gainsOnly = true;
    expect(ranges("list", "all")).toBeNull();
  });

  it.each(["constituency", "list", "another"])(
    "has none on the %s tab of a run without",
    (mode) => {
      state.voteTotals.mode = mode;
      expect(seatRangesForTotals(state)).toBeNull();
      state.mapFilters.region = "northeast";
      expect(seatRangesForTotals(state)).toBeNull();
    },
  );

  it("drops a malformed range and keeps the rest", () => {
    const payload = twoBallots();
    payload.regions[12].list_vote[1] = [20, 120];
    payload.regions[12].list_seats[4] = [3, 2, 1];
    const region = decoded(payload).regions.northeast;
    expect(region.listVote).toEqual({ conservative: [10, 15.5] });
    expect(region.listSeats).toEqual({ labour: [0, 0, 0] });
  });

  it("words a party's list ranges, or nothing without them", () => {
    const { northeast } = decoded(twoBallots()).regions;
    expect(listUncertaintyText(northeast, "conservative")).toBe("(10–15.5%) · 1–3 seats");
    expect(listUncertaintyText(northeast, "labour")).toBe("(20.1–28.4%) · 0–0 seats");
    expect(listUncertaintyText(northeast, "green")).toBe("");
    expect(listUncertaintyText(decoded().regions.northeast, "labour")).toBe("");
    expect(listUncertaintyText(undefined, "labour")).toBe("");
  });
});

describe("simulated chances line", () => {
  const NAMES = { labour: "Labour", reform: "Reform UK", conservative: "Conservative" };

  /** The line for a decoded national summary; each party row is [pm, pl]. */
  function line(rows, hung, simulations = 10000) {
    const parties = {};
    for (const [party, [pm, pl]] of Object.entries(rows)) {
      parties[party] = { s: [100, 200, 300], pm, pl };
    }
    return simulatedChances({ simulations, national: { parties, hung } }, (party) => NAMES[party]);
  }

  it("gives the hung chance and the largest party, and no seat number", () => {
    expect(line({ labour: [0.375, 0.986], reform: [0, 0.003] }, 0.625)).toBe(
      "In 10,000 simulations: hung parliament 63% · Labour largest party 99%",
    );
    expect(line({ labour: [0.3, 0.7], reform: [0.25, 0.3] }, 0.45, 2000)).toBe(
      "In 2,000 simulations: hung parliament 45% · Labour largest party 70%",
    );
  });

  it("puts a likelier majority first and keeps the hung chance", () => {
    expect(line({ labour: [0.72, 0.99], reform: [0, 0.01] }, 0.28)).toBe(
      "In 10,000 simulations: Labour majority 72% · hung parliament 28% · Labour largest party 99%",
    );
  });

  it("lists every outcome level on the displayed percentage, hung first then by name", () => {
    expect(line({ labour: [0.502, 0.9], reform: [0, 0.1] }, 0.498)).toBe(
      "In 10,000 simulations: hung parliament 50% · Labour majority 50% · Labour largest party 90%",
    );
    expect(line({ reform: [0.4, 0.502], labour: [0.404, 0.498] }, 0.196)).toBe(
      "In 10,000 simulations: Labour majority 40% · Reform UK majority 40% · hung parliament 20% · " +
        "Labour largest party 50% · Reform UK largest party 50%",
    );
  });

  it("bounds the chances at <1% and >99%", () => {
    expect(line({ labour: [0.997, 0.999], reform: [0, 0.001] }, 0.003)).toBe(
      "In 10,000 simulations: Labour majority >99% · hung parliament <1% · Labour largest party >99%",
    );
  });

  it("gives no line without national chances", () => {
    expect(simulatedChances(null, () => "")).toBe("");
    expect(line({ labour: [0.1, 0.9] }, null)).toBe("");
    expect(line({ labour: [null, 0.9] }, 0.5)).toBe("");
    expect(line({}, 0.5)).toBe("");
  });
});
