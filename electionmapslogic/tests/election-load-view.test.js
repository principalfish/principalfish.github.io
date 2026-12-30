import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const fetchJson = vi.hoisted(() => vi.fn());
vi.mock("../files.js", () => ({ fetchJson }));
// The vendored topojson build points at a missing source map; one square seat is enough here.
vi.mock("../../site/vendor/topojson-client.v3.esm.js", () => ({
  feature: () => ({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { name: "Testtown", region: "london" },
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [0, 51],
              [0, 52],
              [1, 52],
              [1, 51],
              [0, 51],
            ],
          ],
        },
      },
    ],
  }),
  mesh: () => ({ type: "MultiLineString", coordinates: [] }),
  merge: () => null,
}));

// jsdom 24 is a devDependency (AGENTS.md pins 24: later majors fail to load on Node 21).
// PF_TEST_JSDOM overrides it; the suites skip if the chosen jsdom fails to load.
let JSDOM;
try {
  ({ JSDOM } = createRequire(import.meta.url)(process.env.PF_TEST_JSDOM || "jsdom"));
} catch {
  /* Without jsdom the browser suites below are skipped. */
}

// The page's own header (electionmaps/index.html) holds the title, subtitle and countdown the
// engine renders into; the shell holds the rest.
const header = `<header class="maps-header"><h1 class="maps-title"></h1>
  <p id="mapsSubtitle" class="maps-subtitle"></p>
  <p id="mapsElectionCountdown" hidden></p></header>`;
const shell = header + readFileSync(new URL("../shell.html", import.meta.url), "utf8");

const CHANCES = "In 10,000 simulations: hung parliament 81% · Labour largest party 94%";
const BASIS =
  "Nowcast: if an election were held today. 90% ranges and probabilities from 10,000 " +
  "simulations, conditional on current polls and the model's error assumptions.";
const SEATS_NOTE =
  "Seats shows who leads now. A party close behind in many seats can have a range that " +
  "stretches much higher.";
const LATEST = "Latest poll used: Opinium (2026-10-28 to 2026-10-30)";
// The one-seat map's own result, which leads whether or not the simulations have loaded.
const MAP_RESULT = "Current prediction · Labour majority: 1";

function mapModes() {
  return {
    misc: { title: "UK Election Maps" },
    defaultElection: "current-prediction",
    parties: [
      { id: 1, key: "labour", name: "Labour", colour: "#e4003b" },
      { id: 2, key: "reform", name: "Reform UK", colour: "#12b6cf" },
    ],
    elections: [
      {
        id: "current-prediction",
        name: "Current prediction",
        mapId: 2,
        parliament: "westminster",
        model: true,
      },
      { id: "2024-general", name: "2024 General Election", mapId: 2, parliament: "westminster" },
    ],
    mapModes: { 2: { name: "westminster-2024", regions: [{ id: 17, name: "London" }] } },
    files: {
      elections: {
        mapsById: { 2: "maps/map-2.topo.json" },
        electionsById: {
          "current-prediction": "results/prediction.json",
          "2024-general": "results/2024.json",
        },
      },
      meta: { westminster: "results/meta.json" },
    },
    parliamentFeatures: {
      westminster: {
        predictAnchorElectionId: "current-prediction",
        uncertaintyDataPath: "results/uncertainty.json",
      },
    },
  };
}

/** One seat whose saved run carries a per-party band: Reform's win chance rounds to "<1%". */
function results(
  u = [
    [1, 48.5, 61.25, 0.87],
    [2, 30, 41, 0],
  ],
) {
  return {
    uncertaintyId: "saved-run",
    seats: [
      {
        n: "Testtown",
        r: 17,
        w: 1,
        p: [
          [1, 600],
          [2, 400],
        ],
        u,
      },
    ],
  };
}

function uncertainty() {
  return {
    schema: "pf-uncertainty-v1",
    uncertaintyId: "saved-run",
    interval: 0.9,
    simulations: 10000,
    basis: BASIS,
    national: {
      parties: {
        1: { v: [21.7, 29.3], s: [199, 282, 359], m: 280, pm: 0.19, pl: 0.94 },
        2: { v: [19.2, 27.1], s: [114, 120, 130], m: 118, pm: 0, pl: 0.06 },
      },
      hung: 0.81,
    },
    regions: {},
  };
}

/** Serve each data path; a function value is called per request (e.g. to hold it pending). */
function serve(overrides = {}) {
  const files = {
    "data/map-modes.json": mapModes(),
    "data/results/meta.json": { latest_poll_snippet: "" },
    "data/maps/map-2.topo.json": {
      type: "Topology",
      objects: { seats: { type: "GeometryCollection", geometries: [] } },
      arcs: [],
    },
    "data/results/prediction.json": results(),
    "data/results/2024.json": results(),
    "data/results/uncertainty.json": uncertainty(),
    ...overrides,
  };
  fetchJson.mockImplementation(async (url) => {
    if (!(url in files)) throw new Error(`unexpected fetch ${url}`);
    const value = files[url];
    return typeof value === "function" ? value() : structuredClone(value);
  });
}

/** A promise held open until the test resolves it. */
function pending() {
  let resolve;
  const promise = new Promise((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

describe.skipIf(!JSDOM)("actual election load", () => {
  let dom;
  let state;
  let startApp;
  let consoleError;
  let d3;

  async function boot(search = "") {
    dom = new JSDOM(shell, { url: `http://localhost/electionmaps/${search}` });
    vi.stubGlobal("window", dom.window);
    vi.stubGlobal("document", dom.window.document);
    vi.stubGlobal("navigator", dom.window.navigator);
    // d3-zoom sizes its extent from the svg's viewBox via the global SVGElement; jsdom has
    // the constructor but no SVGAnimatedRect, so serve the declared viewBox attribute.
    vi.stubGlobal("SVGElement", dom.window.SVGElement);
    // Zooming to a selected seat raises its path with d3's Node-based ordering.
    vi.stubGlobal("Node", dom.window.Node);
    Object.defineProperty(dom.window.SVGSVGElement.prototype, "viewBox", {
      get() {
        const [x, y, width, height] = this.getAttribute("viewBox").split(/\s+/).map(Number);
        return { baseVal: { x, y, width, height } };
      },
    });
    // startApp reports load failures to the console; any here is a broken harness or a bug.
    consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    // dom.js observes panel sizes at module load; jsdom has no layout to observe.
    const Observer = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    vi.stubGlobal("ResizeObserver", Observer);
    vi.stubGlobal("IntersectionObserver", Observer);
    ({ state } = await import("../state.js"));
    ({ startApp } = await import("../app.js"));
    // The same d3 instance dom.js loaded, so afterEach can stop its zoom transitions.
    d3 = await import("../../site/vendor/d3.v7.esm.js");
  }

  beforeEach(() => {
    vi.resetModules();
    fetchJson.mockReset();
    serve();
  });
  afterEach(() => {
    const errors = consoleError?.mock.calls ?? [];
    consoleError?.mockRestore();
    // Clicking a seat starts a 1.5 s zoom; left running, it ticks after the globals it reads
    // (SVGElement) are unstubbed and fails the run with an unhandled error.
    if (dom) d3?.selectAll(dom.window.document.querySelectorAll("svg")).interrupt();
    d3 = null;
    dom?.window.close();
    vi.unstubAllGlobals();
    vi.doUnmock("../uncertainty.js");
    // Last, so a failure here cannot skip the cleanup above.
    expect(errors).toEqual([]);
  });

  // 2010 compares with 2005, which is on another map with region ids of its own. Testtown is on
  // both and changed hands; London has a second seat in 2005 only.
  describe("with a comparison election on another map", () => {
    const seat = (n, r, w, labour, reform) => ({
      n,
      r,
      w,
      p: [
        [1, labour],
        [2, reform],
      ],
    });

    async function load(marked) {
      const manifest = mapModes();
      manifest.elections.push(
        {
          id: "2010-general",
          name: "2010 Election",
          mapId: 1,
          parliament: "westminster",
          comparisonElectionId: "2005-general",
          ...(marked ? { comparisonTotalsOnly: true } : {}),
        },
        { id: "2005-general", name: "2005 Election", mapId: 4, parliament: "westminster" },
      );
      const regions = (london, wales) => ({
        regions: [
          { id: london, name: "London" },
          { id: wales, name: "Wales" },
        ],
      });
      Object.assign(manifest.mapModes, { 1: regions(31, 32), 4: regions(41, 42) });
      manifest.files.elections.mapsById[1] = "maps/map-2.topo.json";
      Object.assign(manifest.files.elections.electionsById, {
        "2010-general": "results/2010.json",
        "2005-general": "results/2005.json",
      });
      serve({
        "data/map-modes.json": manifest,
        "data/results/2010.json": {
          seats: [seat("Testtown", 31, 1, 600, 400), seat("Valley", 32, 1, 700, 300)],
        },
        "data/results/2005.json": {
          seats: [
            seat("Testtown", 41, 2, 300, 700),
            seat("Oldtown", 41, 2, 100, 900),
            seat("Valley", 42, 1, 600, 400),
          ],
        },
      });
      await boot("?election=2010-general");
      await startApp();
    }
    const $ = (id) => document.getElementById(id);
    const filter = (id, value) => {
      $(id).value = value;
      $(id).dispatchEvent(new window.Event("change"));
    };
    const changesHidden = () => $("mapsVoteTotalsTable").classList.contains("hide-comparison-cols");
    const gainsInList = () => document.querySelectorAll("#mapsSeatList .maps-seat-gain").length;

    it("shows total changes and no seat change when marked", async () => {
      await load(true);
      expect(changesHidden()).toBe(false);
      expect(column(2)).toEqual(["+1", "-2"]);
      expect(column(5)).toEqual(["+31.67", "-31.67"]);
      expect(document.querySelectorAll("#mapsSeatList .maps-seat-row")).toHaveLength(2);
      expect(gainsInList()).toBe(0);
      expect($("mapsFilterGainsOnly").hidden).toBe(true);
      expect($("mapsChoroplethVoteShareChangeOption").hidden).toBe(true);

      openSeatPopup();
      expect($("mapsSeatPopupTitle").textContent).toBe("Testtown");
      expect($("mapsSeatPopupMeta").textContent).not.toContain("FROM");
      expect(popupRows()).toHaveLength(2);
      expect($("mapsSeatPopupList").querySelector("[class*=maps-delta]")).toBeNull();
    });

    it("filters totals by region, and hides the change columns for a party", async () => {
      await load(true);
      filter("mapsFilterRegion", "london");
      expect(changesHidden()).toBe(false);
      expect(column(1)).toEqual(["1", "0"]);
      expect(column(2)).toEqual(["+1", "-2"]);
      expect(column(5)).toEqual(["+40.00", "-40.00"]);
      filter("mapsFilterParty", "labour");
      expect(changesHidden()).toBe(true);
      expect(column(2)).toEqual(["", ""]);
      filter("mapsFilterParty", "all");
      expect(column(2)).toEqual(["+1", "-2"]);
    });

    it("still shows seat changes when unmarked", async () => {
      await load(false);
      expect(gainsInList()).toBe(1);
      expect($("mapsFilterGainsOnly").hidden).toBe(false);
      expect($("mapsChoroplethVoteShareChangeOption").hidden).toBe(false);
      openSeatPopup();
      expect($("mapsSeatPopupMeta").textContent).toContain("FROM Reform UK");
      expect($("mapsSeatPopupList").querySelectorAll("[class*=maps-delta]")).toHaveLength(2);
      filter("mapsFilterParty", "labour");
      expect(changesHidden()).toBe(false);
    });
  });

  const chances = () => document.querySelector("#mapsSubtitle .maps-subtitle-uncertainty");
  const mainLine = () => document.querySelector("#mapsSubtitle .maps-subtitle-main");
  const basisNote = () => document.getElementById("mapsUncertaintyBasis");
  const seatsNote = () => document.getElementById("mapsUncertaintySeatsNote");
  const lines = (id) =>
    [...document.getElementById(id).children].map((node) => [node.className, node.textContent]);
  const subtitleLines = () => lines("mapsSubtitle");
  const footerLines = () => lines("mapsMapFooter");
  const footer = () => document.getElementById("mapsMapFooter");
  const rangeHeader = () => document.getElementById("mapsVoteTotalsRangeHeader");
  const column = (index) =>
    [...document.querySelectorAll("#mapsVoteTotalsBody tr")].map(
      (tr) => tr.cells[index].textContent,
    );
  const describedBy = () =>
    document.getElementById("mapsVoteTotalsTable").getAttribute("aria-describedby");
  const popupBands = () => [
    ...document.querySelectorAll("#mapsSeatPopupList .maps-popup-uncertainty"),
  ];
  const popupRows = () => [...document.querySelectorAll("#mapsSeatPopupList .maps-popup-row")];
  const openSeatPopup = () => document.querySelector("#mapsSeatList .maps-seat-row").click();
  /** No simulated figure anywhere: the page of an election without stored simulations. */
  const expectNoSimulation = () => {
    expect(chances()).toBeNull();
    expect(rangeHeader().hidden).toBe(true);
    expect(document.querySelectorAll("#mapsVoteTotalsBody .seat-range-col")).toHaveLength(0);
    expect(column(1)).toEqual(["1", "0"]);
    expect(basisNote()).toBeNull();
    expect(seatsNote()).toBeNull();
    expect(describedBy()).toBe("mapsSenateForecastComparison");
  };
  /** The saved run: the map's result, its seats with their ranges, and the chances. */
  const expectRanges = () => {
    expect(subtitleLines()).toEqual([
      ["maps-subtitle-main", MAP_RESULT],
      ["maps-subtitle-uncertainty", CHANCES],
    ]);
    expect(rangeHeader().hidden).toBe(false);
    expect(column(1)).toEqual(["1", "0"]);
    expect(column(2)).toEqual(["199–359", "114–130"]);
    expect(seatsNote().hidden).toBe(false);
    expect(describedBy()).toContain("mapsUncertaintySeatsNote");
  };

  describe("a saved run with stored simulations", () => {
    it("opens on the map result with ranges and chances, and records the route", async () => {
      await boot();
      await startApp();
      expect(state.electionData.uncertainty.national.hung).toBe(0.81);
      expectRanges();
      expect(document.querySelectorAll("#mapContent .maps-region-path")).toHaveLength(1);
      expect(dom.window.location.search).toBe("?view=election&election=current-prediction");
    });

    it("shows no simulated mean or median seat number anywhere on the page", async () => {
      await boot();
      await startApp();
      openSeatPopup();
      expect(document.body.textContent).not.toMatch(/\b(280|282|118|120)\b/);
    });

    it("leads with the map result before the simulations arrive", async () => {
      const held = pending();
      serve({ "data/results/uncertainty.json": () => held.promise });
      await boot();
      const loading = startApp();
      await vi.waitFor(() =>
        expect(fetchJson).toHaveBeenCalledWith("data/results/uncertainty.json"),
      );
      expect(mainLine().textContent).toBe(MAP_RESULT);
      expectNoSimulation();
      held.resolve(uncertainty());
      await loading;
      expectRanges();
    });

    it("resizes the right panel to the map area once the ranges arrive", async () => {
      const held = pending();
      serve({ "data/results/uncertainty.json": () => held.promise });
      await boot();
      const loading = startApp();
      await vi.waitFor(() =>
        expect(fetchJson).toHaveBeenCalledWith("data/results/uncertainty.json"),
      );
      const panel = document.querySelector(".maps-panel-right");
      // The stage grows with the footer, so a sync before the footer re-renders reads the old height.
      document.querySelector(".maps-stage").getBoundingClientRect = () => ({
        height: 600 + footer().childElementCount * 35,
      });
      held.resolve(uncertainty());
      await loading;
      expect(panel.style.height).toBe("670px");
      expect(panel.style.maxHeight).toBe("670px");
    });

    it("keeps the national subtitle across a region change, where the table is the region's", async () => {
      const payload = uncertainty();
      payload.regions[17] = { parties: { 1: { s: [0, 1, 1] } } };
      serve({ "data/results/uncertainty.json": payload });
      await boot();
      await startApp();
      const region = document.getElementById("mapsFilterRegion");
      region.value = [...region.options].find((option) => option.value !== "all").value;
      region.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
      expect(state.mapFilters.region).not.toBe("all");
      expect(mainLine().textContent).toBe(MAP_RESULT);
      expect(chances().textContent).toBe(CHANCES);
      expect(column(1)).toEqual(["1", "0"]);
      expect(column(2)).toEqual(["0–1", "—"]);
      region.value = "all";
      region.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
      expectRanges();
    });

    it("hides the range column and its note under a party filter and brings them back", async () => {
      await boot();
      await startApp();
      const panel = document.querySelector(".maps-panel-right");
      document.querySelector(".maps-stage").getBoundingClientRect = () => ({
        height: seatsNote().hidden ? 600 : 635,
      });
      const party = document.getElementById("mapsFilterParty");
      party.value = "labour";
      party.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
      expect(state.mapFilters.party).toBe("labour");
      expect(rangeHeader().hidden).toBe(true);
      expect(seatsNote().hidden).toBe(true);
      expect(panel.style.height).toBe("600px");
      expect(describedBy()).toBe("mapsSenateForecastComparison mapsUncertaintyBasis");
      expect(column(1)).toEqual(["1", "0"]);
      expect(mainLine().textContent).toBe(MAP_RESULT);
      party.value = "all";
      party.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
      expectRanges();
      expect(panel.style.height).toBe("635px");
    });

    it("ignores results that arrive after the election changes", async () => {
      const held = pending();
      serve({ "data/results/prediction.json": () => held.promise });
      await boot();
      const loading = startApp();
      await vi.waitFor(() =>
        expect(fetchJson).toHaveBeenCalledWith("data/results/prediction.json"),
      );
      const original = state.currentElection;
      state.currentElection = { ...original, id: "2024-general", model: false };
      held.resolve(results());
      await loading;
      expect(state.electionData).toBeNull();
      expect(fetchJson).not.toHaveBeenCalledWith("data/results/uncertainty.json");
      expect(chances()).toBeNull();
      expect(dom.window.location.search).toBe("");
    });

    it("ignores an uncertainty summary that arrives after the election changes", async () => {
      const held = pending();
      serve({ "data/results/uncertainty.json": () => held.promise });
      await boot();
      const loading = startApp();
      await vi.waitFor(() =>
        expect(fetchJson).toHaveBeenCalledWith("data/results/uncertainty.json"),
      );
      const loaded = state.electionData;
      state.currentElection = { ...state.currentElection };
      held.resolve(uncertainty());
      await loading;
      expect(loaded.uncertainty).toBeNull();
      expect(chances()).toBeNull();
      expect(mainLine().textContent).toBe(MAP_RESULT);
      expect(dom.window.location.search).toBe("");
    });
  });

  describe("footer below the map", () => {
    it("leaves the simulation's notes out of the poll tracker", async () => {
      serve({ "data/results/meta.json": { latest_poll_snippet: LATEST } });
      await boot();
      await startApp();
      expect(seatsNote().hidden).toBe(false);
      state.view = "polltracker";
      const { renderHeader } = await import("../dom.js");
      renderHeader();
      expect(footerLines()).toEqual([["maps-map-footer-latest", LATEST]]);
    });

    it("says nothing below the reader's own prediction, which uses no polls", async () => {
      serve({ "data/results/meta.json": { latest_poll_snippet: LATEST } });
      await boot();
      await startApp();
      expect(footer().hidden).toBe(false);
      state.view = "predict";
      const { renderHeader } = await import("../dom.js");
      renderHeader();
      expect(footerLines()).toEqual([]);
      expect(footer().hidden).toBe(true);
    });

    it("shows the latest poll, the nowcast note and the Seats note, with no beta line", async () => {
      serve({ "data/results/meta.json": { latest_poll_snippet: LATEST } });
      await boot();
      await startApp();
      expect(footer().hidden).toBe(false);
      expect(footerLines()).toEqual([
        ["maps-map-footer-latest", LATEST],
        ["maps-map-footer-basis", BASIS],
        ["maps-map-footer-seats", SEATS_NOTE],
      ]);
      expect(describedBy()).toBe(
        "mapsSenateForecastComparison mapsUncertaintyBasis mapsUncertaintySeatsNote",
      );
      expect(basisNote().textContent).toBe(BASIS);
      expect(footer().textContent).not.toMatch(/beta/i);
    });

    it("keeps the map result and latest poll, with no note, when the summary is missing", async () => {
      serve({
        "data/results/meta.json": { latest_poll_snippet: LATEST },
        "data/results/uncertainty.json": () => Promise.reject(new Error("missing")),
      });
      await boot();
      await startApp();
      expect(state.electionData.uncertainty).toBeNull();
      expect(subtitleLines()).toEqual([["maps-subtitle-main", MAP_RESULT]]);
      expect(footerLines()).toEqual([["maps-map-footer-latest", LATEST]]);
      expectNoSimulation();
    });
  });

  describe("views without stored simulations", () => {
    it("leaves a historical election's subtitle, table and footer as they were", async () => {
      serve({ "data/results/meta.json": { latest_poll_snippet: LATEST } });
      await boot("?parliament=westminster&election=2024-general");
      await startApp();
      expect(subtitleLines()).toEqual([
        ["maps-subtitle-main", "2024 General Election · Labour majority: 1"],
      ]);
      expectNoSimulation();
      // A historical election shows no latest poll.
      expect(footer().hidden).toBe(true);
    });

    it("drops the chances and note in predict view", async () => {
      await boot();
      await startApp();
      expect(chances().textContent).toBe(CHANCES);
      state.view = "predict";
      const { renderHeader } = await import("../dom.js");
      renderHeader("Current prediction · Labour majority: 1");
      expect(subtitleLines()).toEqual([
        ["maps-subtitle-main", "Current prediction · Labour majority: 1"],
      ]);
      expect(basisNote()).toBeNull();
      expect(seatsNote()).toBeNull();
    });

    it("keeps the summary line on a US-style model election with no uncertainty path", async () => {
      serve({
        "data/map-modes.json": {
          misc: { title: "US Elections" },
          defaultElection: "current-us-house",
          parties: [
            { id: 1, key: "democrat", name: "Democratic", colour: "#3333ff" },
            { id: 2, key: "republican", name: "Republican", colour: "#e81b23" },
          ],
          elections: [
            {
              id: "current-us-house",
              name: "2026 Prediction",
              mapId: 21,
              parliament: "us_house",
              model: true,
            },
          ],
          mapModes: { 21: { name: "us-house-2024", regions: [{ id: 17, name: "California" }] } },
          files: {
            elections: {
              mapsById: { 21: "maps/map-21.topo.json" },
              electionsById: { "current-us-house": "results/us-house.json" },
            },
          },
          parliamentFeatures: { us_house: { predictAnchorElectionId: "current-us-house" } },
        },
        "data/maps/map-21.topo.json": {
          type: "Topology",
          objects: { seats: { type: "GeometryCollection", geometries: [] } },
          arcs: [],
        },
        "data/results/us-house.json": results(),
      });
      await boot();
      await startApp();
      expect(state.electionData.uncertainty).toBeFalsy();
      expect(fetchJson).not.toHaveBeenCalledWith(expect.stringContaining("uncertainty"));
      expect(mainLine().textContent).toBe(state.electionData.summary.text);
      expect(mainLine().textContent).toBe("2026 Prediction · Democratic majority: 1");
      expectNoSimulation();
    });

    it("inserts party names as text, not markup", async () => {
      const modes = mapModes();
      modes.parties[0].name = "<b>Labour</b> & co";
      serve({ "data/map-modes.json": modes });
      await boot();
      await startApp();
      expect(mainLine().textContent).toBe("Current prediction · <b>Labour</b> & co majority: 1");
      expect(mainLine().children).toHaveLength(0);
      expect(chances().textContent).toContain("<b>Labour</b> & co largest party 94%");
      expect(chances().children).toHaveLength(0);
    });
  });

  describe("seat popup band", () => {
    it("shows each party's range and win chance as soon as it opens", async () => {
      await boot();
      await startApp();
      openSeatPopup();
      expect(document.getElementById("mapsSeatPopup").hidden).toBe(false);
      expect(popupRows()).toHaveLength(2);
      expect(popupBands().map((node) => node.textContent)).toEqual([
        "(48.5–61.25%) · win 87%",
        "(30–41%) · win <1%",
      ]);
    });

    it("escapes the band text as text, not markup", async () => {
      vi.doMock("../uncertainty.js", async (importOriginal) => ({
        ...(await importOriginal()),
        seatUncertaintyText: () => "win <1% & <b>bold</b>",
      }));
      await boot();
      await startApp();
      openSeatPopup();
      const [band] = popupBands();
      expect(band.textContent).toBe("win <1% & <b>bold</b>");
      expect(band.children).toHaveLength(0);
      expect(band.innerHTML).toBe("win &lt;1% &amp; &lt;b&gt;bold&lt;/b&gt;");
    });

    it("leaves the band out in predict view", async () => {
      await boot();
      await startApp();
      openSeatPopup();
      expect(popupBands()).toHaveLength(2);
      // A predict projection refreshes the open popup in place.
      state.view = "predict";
      const { refreshOpenSeatPopup } = await import("../dom.js");
      refreshOpenSeatPopup();
      expect(document.getElementById("mapsSeatPopup").hidden).toBe(false);
      expect(popupBands()).toHaveLength(0);
    });

    it("leaves the band out when the election is not a model", async () => {
      await boot("?parliament=westminster&election=2024-general");
      await startApp();
      expect(state.currentElection.model).toBeUndefined();
      openSeatPopup();
      expect(popupRows()).toHaveLength(2);
      expect(popupBands()).toHaveLength(0);
    });

    it("leaves the band out when the seat carries none", async () => {
      serve({ "data/results/prediction.json": results([]) });
      await boot();
      await startApp();
      openSeatPopup();
      expect(popupRows()).toHaveLength(2);
      expect(popupBands()).toHaveLength(0);
    });
  });
});
