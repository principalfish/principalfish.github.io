// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

// The seats are given as GeoJSON already, so only d3 is needed to draw them.
vi.mock("../../site/vendor/topojson-client.v3.esm.js", () => ({
  feature: (_data, object) => object,
  mesh: () => null,
  merge: () => null,
}));

const LABOUR = "#E4003B";
const REFORM = "#12B6CF";
const FILTERED = "#cbd5e1";

let d3;
let dom;
let stateModule;
let shading;

beforeAll(async () => {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  globalThis.IntersectionObserver = globalThis.ResizeObserver;
  // jsdom has no SVG viewBox, which both the map and d3's zoom read.
  Object.defineProperty(window.SVGSVGElement.prototype, "viewBox", {
    configurable: true,
    value: { baseVal: { x: 0, y: 0, width: 1200, height: 900 } },
  });
  document.body.innerHTML =
    '<h1 class="maps-title"></h1><p id="mapsSubtitle"></p>' +
    readFileSync(resolve(process.cwd(), "electionmapslogic/shell.html"), "utf8");
  d3 = await import("../../site/vendor/d3.v7.esm.js");
  stateModule = await import("../state.js");
  shading = await import("../uncertainty.js");
  dom = await import("../dom.js");
  dom.wireInit();
});

/** Map data with one square seat per name, side by side, wound clockwise as d3 expects. */
const mapData = (names) => ({
  objects: {
    seats: {
      type: "FeatureCollection",
      features: names.map((name, i) => ({
        type: "Feature",
        properties: { name },
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [i, 50],
              [i, 51],
              [i + 1, 51],
              [i + 1, 50],
              [i, 50],
            ],
          ],
        },
      })),
    },
  },
});

/** A seat won by `winner` with that chance; the other party holds the rest. */
const seat = (n, winner, chance, extra = {}) => ({
  n,
  r: "r",
  w: winner,
  p: [
    [winner, 60],
    [winner === 1 ? 2 : 1, 40],
  ],
  u: [
    [winner, 30, 50, chance],
    [winner === 1 ? 2 : 1, 20, 40, 1 - chance],
  ],
  ...extra,
});

const SEATS = [
  seat("Sure", 1, 0.95),
  seat("Likely", 1, 0.8),
  seat("Leaning", 2, 0.7),
  // The other party is likelier here; the shade still follows the winner on the map.
  seat("Tight", 2, 0.4),
];

/** Draws `seats` as an election; `uncertainty` is the saved run's summary, null for none. */
function draw(seats, { election = {}, view = "election", uncertainty = { parties: {} } } = {}) {
  const { state, ElectionData } = stateModule;
  state.view = view;
  state.currentElection = { id: "e", name: "E", mapId: 1, model: true, ...election };
  // List seats are in the results but not on the map.
  state.setMapData(mapData(seats.map(({ n }) => n).filter((name) => !/ List \d+$/.test(name))));
  state.electionData = new ElectionData({ seats });
  state.electionData.uncertainty = uncertainty && { national: uncertainty, regions: {} };
  state.setupMapData();
  dom.renderMapControlOptions();
  dom.renderMap();
}

const $ = (id) => document.getElementById(id);
const paths = () => [...document.querySelectorAll(".maps-region-path")];
const path = (name) => paths().find((node) => d3.select(node).datum().properties.name === name);
const fills = () =>
  Object.fromEntries(
    paths().map((node) => [d3.select(node).datum().properties.name, d3.select(node).attr("fill")]),
  );
function change(id, value) {
  const input = $(id);
  if (typeof value === "boolean") input.checked = value;
  else input.value = value;
  input.dispatchEvent(new Event("change"));
}
const tick = (on = true) => change("mapsShadeByCertainty", on);

const PLAIN = { Sure: LABOUR, Likely: LABOUR, Leaning: REFORM, Tight: REFORM };
const SHADED = { Sure: LABOUR, Likely: "#eb406c", Leaning: "#7fd8e5", Tight: "#aae5ee" };

beforeEach(() => {
  const { manifest, state } = stateModule;
  manifest.init({
    parties: [
      { id: 1, key: "labour", name: "Labour", colour: LABOUR },
      { id: 2, key: "reform", name: "Reform UK", colour: REFORM },
      { id: 3, key: "snp", name: "Scottish National Party", colour: "#FFF95D" },
      { id: 4, key: "green", name: "Green", colour: "#6AB023" },
    ],
    mapModes: { 1: {} },
    elections: [],
    defaultElection: null,
    files: {},
    parliamentFeatures: {},
    partyKeyAliases: {},
    misc: {},
  });
  state.comparisonElectionData = null;
  state.currentRegionLabelsByKey = new Map();
  state.resetFilters();
  state.resetChoropleths();
  state.shadeByCertainty = false;
  // The controls outlive each test, and a change to one reads them all.
  for (const id of ["mapsFilterParty", "mapsChoroplethType", "mapsChoroplethParty"]) {
    $(id).selectedIndex = 0;
  }
  $("mapsFilterMajorityMin").value = "0";
});

afterEach(() => {
  stateModule.state.electionData = null;
  stateModule.state.currentElection = null;
  stateModule.state.view = "election";
});

describe("shade by certainty", () => {
  it("offers a labelled box, unticked, and leaves the winner colours alone", () => {
    draw(SEATS);
    expect($("mapsCertaintyCard").hidden).toBe(false);
    expect($("mapsShadeByCertainty").labels[0].textContent.trim()).toBe("Shade by certainty");
    expect($("mapsShadeByCertainty").checked).toBe(false);
    expect($("mapsCertaintyLegend").hidden).toBe(true);
    expect($("mapsCertaintyLegend").textContent).toBe("");
    expect(fills()).toEqual(PLAIN);
  });

  it("shades by the winner's own chance while ticked and restores the colours after", () => {
    draw(SEATS);
    tick();
    expect(fills()).toEqual(SHADED);
    tick(false);
    expect(fills()).toEqual(PLAIN);
  });

  it("explains the steps in words only while ticked", () => {
    draw(SEATS);
    tick();
    const legend = $("mapsCertaintyLegend");
    expect(legend.hidden).toBe(false);
    expect(legend.querySelector("p").textContent).toBe("Chance that the party shown wins the seat");
    expect([...legend.querySelectorAll("li")].map((row) => row.textContent)).toEqual([
      "90% or more",
      "75% to under 90%",
      "60% to under 75%",
      "Under 60%",
    ]);
    // One swatch per party with seats, in the colours the map uses for that step.
    const palest = legend.querySelectorAll("li:last-child .maps-certainty-swatches > span");
    expect([...palest].map((swatch) => swatch.style.background)).toEqual([
      "rgb(245, 163, 184)",
      "rgb(170, 229, 238)",
    ]);
    tick(false);
    expect(legend.hidden).toBe(true);
    expect(legend.textContent).toBe("");
  });

  it("shows each step for the three parties with most coloured seats, most first", () => {
    // Smallest first in the data, so the order can only come from the seat counts.
    const wins = [4, 3, 3, 2, 2, 2, 1, 1, 1, 1];
    draw(wins.map((winner, i) => seat(`Seat ${i}`, winner, 0.95)));
    const rows = () =>
      [...$("mapsCertaintyLegend").querySelectorAll("li")].map((row) =>
        [...row.querySelectorAll(".maps-certainty-swatches > span")].map(
          (swatch) => swatch.style.background,
        ),
      );
    tick();
    expect(rows().map((row) => row.length)).toEqual([3, 3, 3, 3]);
    expect(rows()[0]).toEqual(["rgb(228, 0, 59)", "rgb(18, 182, 207)", "rgb(255, 249, 93)"]);
    // Filtered to the smallest party, its colour is the only one left on the map.
    change("mapsFilterParty", "green");
    expect(rows().map((row) => row.length)).toEqual([1, 1, 1, 1]);
    expect(rows()[0]).toEqual(["rgb(106, 176, 35)"]);
    // A filter no seat passes leaves nothing coloured, so the whole result is used again.
    change("mapsFilterMajorityMin", "99");
    expect(new Set(Object.values(fills()))).toEqual(new Set([FILTERED]));
    expect(rows().map((row) => row.length)).toEqual([3, 3, 3, 3]);
  });

  it("places the region key against the map alone, away from the notes below it", () => {
    const area = document.getElementById("mapsViewport").parentElement;
    expect(area.className).toBe("maps-map-area");
    expect([...area.children].map((child) => child.id)).toEqual(["mapsRegionCard", "mapsViewport"]);
  });

  it("shades the constituencies and leaves list seats out of the box, map and legend", () => {
    const list = (n, winner) => ({ n: `Glasgow List ${n}`, r: "r", w: winner, p: [[winner, 9]] });
    // List seats alone would put Green first and Labour last.
    const lists = [4, 4, 4, 4, 2, 2].map((winner, i) => list(i + 1, winner));
    const constituencies = [seat("A", 2, 0.95), seat("B", 1, 0.95), seat("C", 1, 0.8)];
    draw([...lists, ...constituencies]);
    expect($("mapsCertaintyCard").hidden).toBe(false);
    tick();
    expect(fills()).toMatchObject({ A: REFORM, B: LABOUR, C: "#eb406c" });
    const surest = () =>
      [...$("mapsCertaintyLegend").querySelectorAll("li:first-child span > span")].map(
        (swatch) => swatch.style.background,
      );
    const both = ["rgb(228, 0, 59)", "rgb(18, 182, 207)"];
    expect(surest()).toEqual(both);
    // Green won list seats only, so its filter leaves no seat on the map coloured.
    change("mapsFilterParty", "green");
    expect(surest()).toEqual(both);
    // A constituency without its winner's chance still hides the box.
    draw([...lists, ...constituencies, { ...seat("D", 1, 0.9), u: undefined }]);
    expect($("mapsCertaintyCard").hidden).toBe(true);
  });

  it("keeps the zoom, the selected seat and its open popup", () => {
    draw(SEATS);
    const svg = document.querySelector(".maps-svg");
    path("Likely").dispatchEvent(new MouseEvent("click", { bubbles: true }));
    // Stop the click's animation part-way, at a zoom the first draw never has.
    d3.select(svg).interrupt();
    const layer = document.querySelector(".maps-geo-layer");
    svg.__zoom = d3.zoomIdentity.translate(-300, -200).scale(3);
    layer.setAttribute("transform", svg.__zoom.toString());
    const node = path("Likely");
    for (const on of [true, false]) {
      tick(on);
      expect(d3.zoomTransform(svg).toString()).toBe("translate(-300,-200) scale(3)");
      expect(document.querySelector(".maps-geo-layer")).toBe(layer);
      expect(layer.getAttribute("transform")).toBe("translate(-300,-200) scale(3)");
      expect(path("Likely")).toBe(node);
      expect(node.classList.contains("maps-region-path-active")).toBe(true);
      expect(document.querySelector(".maps-seat-row.is-selected").textContent).toContain("Likely");
      expect($("mapsSeatPopup").hidden).toBe(false);
    }
  });

  it("leaves seats greyed out by a filter grey, whichever is set first", () => {
    draw(SEATS);
    change("mapsFilterParty", "reform");
    tick();
    const expected = { ...SHADED, Sure: FILTERED, Likely: FILTERED };
    expect(fills()).toEqual(expected);
    expect($("mapsFilterParty").value).toBe("reform");
    change("mapsFilterParty", "all");
    expect(fills()).toEqual(SHADED);
    change("mapsFilterParty", "reform");
    expect(fills()).toEqual(expected);
  });

  it("hides under a choropleth, which it never shades, and returns still ticked", () => {
    draw(SEATS);
    change("mapsChoroplethType", "voteShare");
    change("mapsChoroplethParty", "labour");
    const choropleth = fills();
    expect($("mapsCertaintyCard").hidden).toBe(true);
    change("mapsChoroplethType", "none");
    tick();
    change("mapsChoroplethType", "voteShare");
    expect(fills()).toEqual(choropleth);
    expect($("mapsCertaintyCard").hidden).toBe(true);
    expect($("mapsCertaintyLegend").hidden).toBe(true);
    change("mapsChoroplethType", "none");
    expect($("mapsShadeByCertainty").checked).toBe(true);
    expect(fills()).toEqual(SHADED);
  });

  it("leaves uncalled seats, with or without a leader, as they were", () => {
    draw([
      ...SEATS,
      seat("Counting", 1, 0.5, { c: false }),
      { n: "Unstarted", r: "r", p: [], c: false },
    ]);
    const before = fills();
    expect(before.Counting).toMatch(/^url\(#maps-uncalled-/);
    expect(before.Unstarted).toBe("#d1d5db");
    tick();
    expect(fills()).toEqual({ ...before, ...SHADED });
  });

  it("is unticked by the map's Reset button", () => {
    draw(SEATS);
    tick();
    document.querySelector('[data-map-action="reset-view"]').click();
    expect($("mapsShadeByCertainty").checked).toBe(false);
    expect($("mapsCertaintyLegend").hidden).toBe(true);
    expect(fills()).toEqual(PLAIN);
  });

  it("appears, with any shading, once the simulations load after the first draw", () => {
    draw(SEATS, { uncertainty: null });
    stateModule.state.shadeByCertainty = true;
    expect($("mapsCertaintyCard").hidden).toBe(true);
    stateModule.state.electionData.uncertainty = { national: { parties: {} }, regions: {} };
    dom.refreshCertaintyShading();
    expect($("mapsCertaintyCard").hidden).toBe(false);
    expect(fills()).toEqual(SHADED);
  });

  const bare = SEATS.map(({ u: _u, ...rest }) => rest);
  it.each([
    ["a past election", SEATS, { election: { model: false } }],
    ["a reader's own prediction", SEATS, { view: "predict" }],
    ["a saved run without simulations", SEATS, { uncertainty: null }],
    ["a saved run without seat chances", bare, {}],
    ["a saved run missing one winner's chance", [...SEATS.slice(1), bare[0]], {}],
  ])("is hidden, and shades nothing, for %s", (_name, seats, options) => {
    stateModule.state.shadeByCertainty = true;
    draw(seats, options);
    expect($("mapsCertaintyCard").hidden).toBe(true);
    expect($("mapsCertaintyLegend").hidden).toBe(true);
    expect(fills()).toEqual(PLAIN);
  });
});

describe("certainty steps", () => {
  it.each([
    [1, "#E4003B"],
    [0.9, "#E4003B"],
    [0.899, "#eb406c"],
    [0.75, "#eb406c"],
    [0.749, "#f07595"],
    [0.6, "#f07595"],
    [0.599, "#f5a3b8"],
    [0, "#f5a3b8"],
  ])("a chance of %s gives %s", (chance, colour) => {
    expect(shading.certaintyColour(LABOUR, chance)).toBe(colour);
  });

  it("mixes towards white and stays opaque", () => {
    expect(shading.mixWithWhite("#000000", 0)).toBe("#ffffff");
    expect(shading.mixWithWhite("#00ff80", 0.5)).toBe("#80ffc0");
  });
});
