import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../files.js", () => ({ fetchJson: vi.fn() }));
// The table never draws the map, and the vendored topojson build points at a missing source map.
vi.mock("../../site/vendor/topojson-client.v3.esm.js", () => ({
  feature: vi.fn(),
  mesh: vi.fn(),
  merge: vi.fn(),
}));

// jsdom 24 is a devDependency (AGENTS.md pins 24: later majors fail to load on Node 21).
// PF_TEST_JSDOM overrides it; the suites skip if the chosen jsdom fails to load.
let JSDOM;
try {
  ({ JSDOM } = createRequire(import.meta.url)(process.env.PF_TEST_JSDOM || "jsdom"));
} catch {
  /* Without jsdom the browser suites below are skipped. */
}

// The page's own header holds the title and subtitle the engine renders into.
const pageHeader = `<header class="maps-header"><h1 class="maps-title"></h1>
  <p id="mapsSubtitle" class="maps-subtitle"></p>
  <p id="mapsElectionCountdown" hidden></p></header>`;
const shell = pageHeader + readFileSync(new URL("../shell.html", import.meta.url), "utf8");

/**
 * Stored simulations for Labour and Reform nationally and in London. Each party's uniform-swing
 * count (summary below) differs from its simulated median `s[1]`, mean and whole seats `m`, so a
 * stray simulated number shows up in the table text.
 */
function payload() {
  return {
    schema: "pf-uncertainty-v1",
    uncertaintyId: "saved-run",
    interval: 0.9,
    simulations: 10000,
    basis: "Nowcast: if an election were held today.",
    national: {
      parties: {
        1: { v: [21.7, 29.3], s: [199, 282, 359], mean: 279.6, m: 280, pm: 0.19, pl: 0.94 },
        2: { v: [19.2, 27.1], s: [114, 120, 130], mean: 118.4, m: 118, pm: 0, pl: 0.06 },
      },
      hung: 0.81,
    },
    regions: {
      17: {
        parties: {
          1: { v: [30, 40], s: [40, 48, 55], m: 47 },
          2: { v: [10, 20.5], s: [2, 5, 9], m: 6 },
        },
        hung: null,
      },
    },
  };
}

/**
 * The same with each ballot's ranges, as a Holyrood run stores them. Green is below the floor of
 * London's block, so it has no row there, but has list votes.
 */
function twoBallotPayload() {
  const stored = payload();
  Object.assign(stored.national, {
    constituency_seats: { 1: [31, 33, 35], 2: [0, 1, 4], 6: [0, 0, 0] },
    list_seats: { 1: [0, 3, 6], 2: [11, 13, 17], 6: [7, 8, 9] },
  });
  Object.assign(stored.regions[17], {
    constituency_seats: { 1: [5, 6, 7], 2: [0, 0, 1], 6: [0, 0, 0] },
    list_seats: { 1: [0, 0, 0], 2: [2, 3, 4], 6: [0, 1, 2] },
    list_vote: { 1: [30.2, 38.1], 2: [20, 27.5], 6: [4.4, 9.6] },
  });
  return stored;
}

/** The map count: Labour 300, Reform 109, Green 3 (Green has no stored simulations). */
const summary = {
  totalVotes: 1000,
  totalSeats: 650,
  parties: [
    { party: "labour", seats: 300, votes: 600 },
    { party: "reform", seats: 109, votes: 380 },
    { party: "green", seats: 3, votes: 20 },
  ],
};

/** The same seats at the 2024 election. */
const comparison = {
  totalVotes: 1000,
  parties: [
    { party: "labour", seats: 411, votes: 500 },
    { party: "reform", seats: 5, votes: 200 },
    { party: "green", seats: 4, votes: 100 },
  ],
};

/** The plain table body, as rendered before simulated seats existed. */
const PLAIN_BODY = [
  [
    "labour",
    "Labour",
    "#e4003b",
    "300",
    "maps-delta-positive",
    "+300",
    "600",
    "60.00",
    "maps-delta-positive",
    "+60.00",
  ],
  [
    "reform",
    "Reform UK",
    "#12b6cf",
    "109",
    "maps-delta-positive",
    "+109",
    "380",
    "38.00",
    "maps-delta-positive",
    "+38.00",
  ],
  [
    "green",
    "Green",
    "#02a95b",
    "3",
    "maps-delta-positive",
    "+3",
    "20",
    "2.00",
    "maps-delta-positive",
    "+2.00",
  ],
]
  .map(
    ([, name, colour, seats, seatClass, seatDelta, votes, pct, pctClass, pctDelta]) => `<tr>
      <td><span class="maps-party-cell"><span class="maps-party-swatch" style="background:${colour}"></span>${name}</span></td>
      <td>${seats}</td>
      <td class="comparison-col ${seatClass}">${seatDelta}</td>
      <td class="vote-total-col">${votes}</td>
      <td class="vote-pct-col">${pct}</td>
      <td class="comparison-col vote-pct-comparison-col ${pctClass}">${pctDelta}</td>
    </tr>`,
  )
  .join("");

describe.skipIf(!JSDOM)("actual vote totals table", () => {
  let dom;
  let module;
  let state;
  let renderVoteTotals;
  let initRegionTable;
  let refreshOpenSeatPopup;
  let renderHeader;
  let renderSeatPopup;
  let store;
  beforeEach(async () => {
    vi.resetModules();
    dom = new JSDOM(shell, { url: "http://localhost/electionmaps/" });
    vi.stubGlobal("window", dom.window);
    vi.stubGlobal("document", dom.window.document);
    vi.stubGlobal("navigator", dom.window.navigator);
    // dom.js observes panel sizes at module load; jsdom has no layout to observe.
    const Observer = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    vi.stubGlobal("ResizeObserver", Observer);
    vi.stubGlobal("IntersectionObserver", Observer);
    module = await import("../state.js");
    const { decodeUncertainty } = await import("../uncertainty.js");
    state = module.state;
    module.manifest.init({
      parties: [
        { id: 1, key: "labour", name: "Labour", colour: "#e4003b" },
        { id: 2, key: "reform", name: "Reform UK", colour: "#12b6cf" },
        { id: 6, key: "green", name: "Green", colour: "#02a95b" },
      ],
      mapModes: { 2: { regions: [{ id: 17, name: "London" }] } },
      files: {},
    });
    state.view = "election";
    state.currentParliament = "westminster";
    state.currentElection = { model: true, mapId: 2 };
    state.electionData = new module.ElectionData({ seats: [], uncertaintyId: "saved-run" });
    store = (stored) => {
      state.electionData.uncertainty = decodeUncertainty(
        stored,
        "saved-run",
        (party) => module.manifest.resolvePartyRef(party),
        module.manifest.regionsById,
      );
    };
    store(payload());
    ({ renderVoteTotals, initRegionTable, refreshOpenSeatPopup, renderHeader, renderSeatPopup } =
      await import("../dom.js"));
  });
  afterEach(() => {
    dom?.window.close();
    vi.unstubAllGlobals();
  });

  /** The visible header cells: the range header stays in the markup, hidden, without ranges. */
  const header = () =>
    [...document.querySelectorAll("#mapsVoteTotalsTable thead th")]
      .filter((th) => !th.hidden)
      .map((th) => th.textContent);
  const table = () =>
    [...document.querySelectorAll("#mapsVoteTotalsBody tr")].map((tr) =>
      [...tr.cells].map((td) => td.textContent),
    );
  const describedBy = () =>
    document.getElementById("mapsVoteTotalsTable").getAttribute("aria-describedby");
  const PLAIN_HEADER = ["Party", "Seats", "±", "Votes", "Vote %", "±"];
  const RANGE_HEADER = ["Party", "Seats", "90% range", "±", "Votes", "Vote %", "±"];

  const london = {
    totalVotes: 100,
    totalSeats: 75,
    parties: [
      { party: "labour", seats: 60, votes: 70 },
      { party: "reform", seats: 1, votes: 30 },
    ],
  };
  const london2024 = {
    totalVotes: 100,
    parties: [
      { party: "labour", seats: 59, votes: 60 },
      { party: "reform", seats: 0, votes: 10 },
    ],
  };

  it("shows the map count with each party's seat range beside it, and a dash without one", () => {
    renderVoteTotals(summary, comparison);
    expect(header()).toEqual(RANGE_HEADER);
    expect(table()).toEqual([
      ["Labour", "300", "199–359", "-111", "600", "60.00", "+10.00"],
      ["Reform UK", "109", "114–130", "+104", "380", "38.00", "+18.00"],
      ["Green", "3", "—", "-1", "20", "2.00", "-8.00"],
    ]);
    expect(describedBy()).toBe(
      "mapsSenateForecastComparison mapsUncertaintyBasis mapsUncertaintySeatsNote",
    );
    // No simulated mean, median or vote-share range in the table.
    const html = document.getElementById("mapsVoteTotalsTable").outerHTML;
    expect(html).not.toMatch(/28[02]\b|279\.6|118|120|21\.7|29\.3/);
  });

  it("shows the same seats, changes and shares whether or not the ranges have loaded", () => {
    const stored = state.electionData.uncertainty;
    const withoutRange = () => table().map((row) => row.filter((_, index) => index !== 2));
    renderVoteTotals(summary, comparison);
    const ranged = withoutRange();
    state.electionData.uncertainty = null;
    renderVoteTotals(summary, comparison);
    expect(header()).toEqual(PLAIN_HEADER);
    expect(table()).toEqual(ranged);
    expect(document.querySelectorAll("#mapsVoteTotalsBody .seat-range-col")).toHaveLength(0);
    // The column returns with the ranges.
    state.electionData.uncertainty = stored;
    renderVoteTotals(summary, comparison);
    expect(header()).toEqual(RANGE_HEADER);
  });

  it("keeps the range cells on one line and tightens the table on a phone", () => {
    const css = readFileSync(new URL("../maps.css", import.meta.url), "utf8");
    expect(css).toMatch(/\.maps-table td\.seat-range-col \{\s*white-space: nowrap;/);
    expect(css).toMatch(/@media \(max-width: 480px\) \{\s*\.maps-table:has\(td\.seat-range-col\)/);
    const table = document.getElementById("mapsVoteTotalsTable");
    expect(table.parentElement.classList.contains("maps-vote-table-scroll")).toBe(true);
  });

  it("sorts Seats by the map count, breaking ties by vote share", () => {
    state.voteTotals.sort = { key: "seats", direction: "desc" };
    const seats = (labour, reform) => ({
      ...summary,
      parties: [
        { party: "labour", seats: labour, votes: 300 },
        { party: "reform", seats: reform, votes: 700 },
      ],
    });
    // Labour's simulated seats lead; Reform's map count does.
    renderVoteTotals(seats(100, 400), null);
    expect(table().map((row) => row[0])).toEqual(["Reform UK", "Labour"]);
    renderVoteTotals(seats(280, 280), null);
    expect(table().map((row) => row[0])).toEqual(["Reform UK", "Labour"]);
    state.voteTotals.sort = { key: "seats", direction: "asc" };
    renderVoteTotals(seats(100, 400), null);
    expect(table().map((row) => row[0])).toEqual(["Labour", "Reform UK"]);
  });

  it("shows one region's map count with that region's ranges, against its 2024 seats", () => {
    state.mapFilters.region = "london";
    renderVoteTotals(london, london2024);
    expect(header()).toEqual(RANGE_HEADER);
    expect(table()).toEqual([
      ["Labour", "60", "40–55", "+1", "70", "70.00", "+10.00"],
      ["Reform UK", "1", "2–9", "+1", "30", "30.00", "+20.00"],
    ]);
  });

  it.each([
    ["party", "labour"],
    ["majorityMin", 1],
    ["gainsOnly", true],
    ["upcoming", "2026"],
  ])("keeps the map count and hides the range column in the %s-filtered view", (filter, value) => {
    state.mapFilters[filter] = value;
    renderVoteTotals(summary, comparison);
    expect(header()).toEqual(PLAIN_HEADER);
    expect(table().map((row) => row.slice(1, 3))).toEqual([
      ["300", "-111"],
      ["109", "+104"],
      ["3", "-1"],
    ]);
    expect(table().flat().join(" ")).not.toMatch(/[–—]/);
    expect(describedBy()).toBe("mapsSenateForecastComparison mapsUncertaintyBasis");
  });

  it("shows each ballot's own seat ranges on its tab, for Scotland and for one region", () => {
    store(twoBallotPayload());
    const ranges = {
      all: {
        all: ["199–359", "114–130", "—"],
        constituency: ["31–35", "0–4", "0–0"],
        list: ["0–6", "11–17", "7–9"],
      },
      london: {
        all: ["40–55", "2–9", "—"],
        constituency: ["5–7", "0–1", "0–0"],
        list: ["0–0", "2–4", "0–2"],
      },
    };
    for (const [region, tabs] of Object.entries(ranges)) {
      state.mapFilters.region = region;
      for (const [mode, expected] of Object.entries(tabs)) {
        state.voteTotals.mode = mode;
        renderVoteTotals(summary, comparison);
        expect(header()).toEqual(RANGE_HEADER);
        expect(table().map((row) => row[2])).toEqual(expected);
      }
    }
    state.mapFilters.gainsOnly = true;
    renderVoteTotals(summary, comparison);
    expect(header()).toEqual(PLAIN_HEADER);
  });

  it("keeps the note on constituency contests off the List tab", () => {
    store(twoBallotPayload());
    const note = () => document.getElementById("mapsUncertaintySeatsNote");
    const expectNote = (shown) => {
      expect(note().hidden).toBe(!shown);
      expect(describedBy().includes("mapsUncertaintySeatsNote")).toBe(shown);
    };
    renderHeader("Result");
    for (const mode of ["all", "list", "constituency", "list", "all"]) {
      state.voteTotals.mode = mode;
      renderVoteTotals(summary, comparison);
      expect(header()).toEqual(RANGE_HEADER);
      expectNote(mode !== "list");
    }
    // The footer drawn afresh with the List tab open.
    state.voteTotals.mode = "list";
    renderHeader("Result");
    expect(note().hidden).toBe(true);
  });

  it("shows ranges on the All tab only for a run stored without each ballot's", () => {
    for (const region of ["all", "london"]) {
      state.mapFilters.region = region;
      for (const mode of ["all", "constituency", "list", "all"]) {
        state.voteTotals.mode = mode;
        renderVoteTotals(summary, comparison);
        const shown = mode === "all";
        expect(header()).toEqual(shown ? RANGE_HEADER : PLAIN_HEADER);
        expect(document.querySelectorAll("#mapsVoteTotalsBody .seat-range-col")).toHaveLength(
          shown ? 3 : 0,
        );
      }
    }
  });

  describe("region list popup", () => {
    const rows = () =>
      [...document.querySelectorAll("#mapsSeatPopupList .maps-popup-row")].map((row) =>
        [row.querySelector(".maps-popup-name"), ...row.querySelector(".maps-popup-values").children]
          .map((node) => node.textContent)
          .join(" | "),
      );
    const PLAIN_ROWS = [
      "Labour | 50.00% | 0 seats",
      "Reform UK | 40.00% | 1 seat",
      "Green | 10.00% | 1 seat",
    ];
    const RANGE_ROWS = [
      "Labour | 50.00% | 0 seats | (30.2–38.1%) · 0–0 seats",
      "Reform UK | 40.00% | 1 seat | (20–27.5%) · 2–4 seats",
      "Green | 10.00% | 1 seat | (4.4–9.6%) · 0–2 seats",
    ];
    const open = () => {
      state.listRegionSummary = new Map([
        [
          "london",
          {
            seatsByParty: { reform: 1, green: 1 },
            votesByParty: { labour: 50, reform: 40, green: 10 },
          },
        ],
      ]);
      initRegionTable();
      document.querySelector(".maps-region-table-row").click();
    };

    it("shows each party's list vote and list seat range, even one with no row in the block", () => {
      store(twoBallotPayload());
      open();
      expect(rows()).toEqual(RANGE_ROWS);
    });

    it("shows none for a run without them, a real election or a prediction", () => {
      open();
      expect(rows()).toEqual(PLAIN_ROWS);
      store(twoBallotPayload());
      state.currentElection.model = false;
      open();
      expect(rows()).toEqual(PLAIN_ROWS);
      state.currentElection.model = true;
      state.view = "predict";
      open();
      expect(rows()).toEqual(PLAIN_ROWS);
    });

    it("gives way to a seat's popup, which a refresh then keeps", () => {
      state.setElectionDataFromSeats([
        new module.Seat({
          seat: "Testtown",
          region: "london",
          winner: "labour",
          votes: { labour: 9 },
        }),
      ]);
      const title = () => document.getElementById("mapsSeatPopupTitle").textContent;
      open();
      expect(title()).toContain("List Vote");
      renderSeatPopup("Testtown");
      refreshOpenSeatPopup();
      expect(title()).toBe("Testtown");
    });

    it("gains the ranges when they arrive after it was opened, and stays closed once closed", () => {
      state.electionData.uncertainty = null;
      open();
      expect(rows()).toEqual(PLAIN_ROWS);
      store(twoBallotPayload());
      refreshOpenSeatPopup();
      expect(rows()).toEqual(RANGE_ROWS);
      document.getElementById("mapsSeatPopup").hidden = true;
      refreshOpenSeatPopup();
      expect(document.getElementById("mapsSeatPopup").hidden).toBe(true);
    });
  });

  describe("a party that won seats last time and did not stand again", () => {
    const now = {
      totalVotes: 1000,
      parties: [
        { party: "labour", seats: 9, votes: 600 },
        { party: "reform", seats: 1, votes: 400 },
      ],
    };
    /** The same parties last time, and Green, which has no row now. */
    const lastTime = (greenSeats, greenVotes = 250) => ({
      totalVotes: 1000,
      parties: [
        { party: "labour", seats: 8, votes: 500 },
        { party: "reform", seats: 0, votes: 500 - greenVotes },
        { party: "green", seats: greenSeats, votes: greenVotes },
      ],
    });
    const parties = () => table().map(([party]) => party);
    beforeEach(() => {
      state.currentElection = { model: false, mapId: 2 };
    });

    it("has a row with its seat and vote losses, sorted like any other", () => {
      renderVoteTotals(now, lastTime(2));
      expect(table()).toEqual([
        ["Labour", "9", "+1", "600", "60.00", "+10.00"],
        ["Reform UK", "1", "+1", "400", "40.00", "+15.00"],
        ["Green", "0", "-2", "0", "0.00", "-25.00"],
      ]);
      state.voteTotals.sort = { key: "party", direction: "asc" };
      renderVoteTotals(now, lastTime(2));
      expect(parties()).toEqual(["Green", "Labour", "Reform UK"]);
    });

    it("has no row if it had votes but no seats", () => {
      renderVoteTotals(now, lastTime(0));
      expect(parties()).toEqual(["Labour", "Reform UK"]);
    });

    it("has no row without a comparison", () => {
      renderVoteTotals(now, null);
      expect(parties()).toEqual(["Labour", "Reform UK"]);
    });

    it("stays hidden where the map hides it", () => {
      state.mapConfig = { hiddenVoteTotalsParties: ["green"] };
      renderVoteTotals(now, lastTime(2));
      expect(parties()).toEqual(["Labour", "Reform UK"]);
    });

    it("counts towards the seven rows shown before Show all", () => {
      const others = ["a", "b", "c", "d", "e"].map((party) => ({ party, seats: 1, votes: 10 }));
      const seven = { ...now, parties: [...now.parties, ...others] };
      const toggle = document.getElementById("mapsVoteTotalsToggle");
      renderVoteTotals(seven, lastTime(0));
      expect(toggle.hidden).toBe(true);
      renderVoteTotals(seven, lastTime(2));
      expect(toggle.hidden).toBe(false);
      expect(parties()).toHaveLength(7);
      expect(parties()).not.toContain("Green");
      state.voteTotals.expanded = true;
      renderVoteTotals(seven, lastTime(2));
      expect(parties()).toHaveLength(8);
      expect(parties().at(-1)).toBe("Green");
    });

    it("has a dash in the range column of a saved run with no range for it", () => {
      state.currentElection = { model: true, mapId: 2 };
      renderVoteTotals(now, lastTime(2));
      expect(header()).toEqual(RANGE_HEADER);
      expect(table().at(-1)).toEqual(["Green", "0", "—", "-2", "0", "0.00", "-25.00"]);
    });

    describe("from the seats in view", () => {
      const seat = (name, region, winner, votes, extra = {}) =>
        new module.Seat({ seat: name, region, winner, votes, ...extra });
      /** Sets up and renders the table for these seats, as a page load or filter change does. */
      const show = (type, current, comparisonSeats, region = "all") => {
        state.currentElection = { type, mapId: 2 };
        state.setElectionDataFromSeats(current);
        state.comparisonElectionData = module.ElectionData.fromSeats(comparisonSeats);
        state.mapFilters.region = region;
        state.setupMapData();
        renderVoteTotals();
      };
      const changes = () => table().map(([party, seats, change]) => [party, seats, change]);

      it("shows in its own region and not in another", () => {
        const current = [
          seat("Bow", "london", "labour", { labour: 60, reform: 40 }),
          seat("Leeds", "yorkshire", "labour", { labour: 70, reform: 30 }),
        ];
        const last = [
          seat("Bow", "london", "green", { green: 60, labour: 40 }),
          seat("Leeds", "yorkshire", "labour", { labour: 90, green: 10 }),
        ];
        const lost = [
          ["Labour", "2", "+1"],
          ["Reform UK", "0", "0"],
          ["Green", "0", "-1"],
        ];
        show("uk_general", current, last);
        expect(changes()).toEqual(lost);
        show("uk_general", current, last, "london");
        expect(changes()).toEqual([["Labour", "1", "+1"], ...lost.slice(1)]);
        show("uk_general", current, last, "yorkshire");
        expect(changes()).toEqual([
          ["Labour", "1", "0"],
          ["Reform UK", "0", "0"],
        ]);
      });

      it("shows nothing for a seat still to be called", () => {
        const current = [
          seat("Bow", "london", "labour", { labour: 60 }),
          seat("Leeds", "yorkshire", "labour", { labour: 5 }, { called: false }),
        ];
        const last = [
          seat("Bow", "london", "labour", { labour: 60 }),
          seat("Leeds", "yorkshire", "green", { green: 60 }),
        ];
        show("uk_general", current, last);
        expect(changes()).toEqual([["Labour", "1", "0"]]);
      });

      it("adds none to a Senate election for a state that was not up in both", () => {
        const current = [seat("Ohio", "midwest", "labour", { labour: 60, reform: 40 })];
        const last = [
          seat("Ohio", "midwest", "reform", { reform: 60, labour: 40 }),
          seat("Maine", "northeast", "green", { green: 60, labour: 40 }),
        ];
        show("us_senate", current, last);
        expect(changes()).toEqual([
          ["Labour", "1", "+1"],
          ["Reform UK", "0", "-1"],
        ]);
      });

      it("gives a party whose only Senate seat now is an off-cycle one a single row", () => {
        const previous = { winner: "green", votes: { green: 1 } };
        const current = [
          seat("Ohio", "midwest", "labour", { labour: 70 }),
          seat("Maine", "northeast", "green", { green: 60 }, { previous }),
        ];
        const last = [seat("Ohio", "midwest", "green", { green: 60, labour: 40 })];
        show("us_senate", current, last);
        expect(changes()).toEqual([
          ["Labour", "1", "+1"],
          ["Green", "1", "-1"],
        ]);
      });
    });
  });

  describe("without stored simulations the table is unchanged", () => {
    function expectPlain() {
      expect(header()).toEqual(PLAIN_HEADER);
      expect(document.getElementById("mapsVoteTotalsBody").innerHTML).toBe(PLAIN_BODY);
      expect(describedBy()).toBe("mapsSenateForecastComparison");
    }
    const empty = { totalVotes: 0, parties: [] };

    it("on a real election", () => {
      state.currentElection.model = false;
      renderVoteTotals(summary, empty);
      expectPlain();
    });

    it("in predict view", () => {
      state.view = "predict";
      renderVoteTotals(summary, empty);
      expectPlain();
    });

    it("on a user scenario", () => {
      state.setElectionDataFromSeats([]);
      renderVoteTotals(summary, empty);
      expectPlain();
    });

    it("on a saved model without uncertainty", () => {
      state.electionData.uncertainty = null;
      renderVoteTotals(summary, empty);
      expectPlain();
    });

    it("on a US electoral-vote map, which keeps its EV header", () => {
      state.electionData.uncertainty = null;
      state.mapConfig = { tally: "electoralVotes" };
      renderVoteTotals(summary, empty);
      expect(header()).toEqual(["Party", "EV", "±", "Votes", "Vote %", "±"]);
      expect(document.getElementById("mapsVoteTotalsBody").innerHTML).toBe(PLAIN_BODY);
    });
  });
});
