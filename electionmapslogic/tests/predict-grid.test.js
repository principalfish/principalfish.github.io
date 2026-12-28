// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// The grid and the controller are the real ones; only the map page around them is stubbed.
vi.mock("../dom.js", () => ({
  renderHeader: vi.fn(),
  renderMap: vi.fn(),
  renderMapControlOptions: vi.fn(),
  syncRightPanelHeight: vi.fn(),
  initRegionTable: vi.fn(),
  refreshOpenSeatPopup: vi.fn(),
}));
vi.mock("../files.js", () => ({ fetchJson: vi.fn() }));

// predict-view looks its elements up when it loads.
document.body.innerHTML = `
  <div id="mapsPredictWindow"><div id="mapsPredictTabNav"></div><div id="mapsPredictGrid"></div></div>
  ${["apply", "submit", "share", "reset"].map((a) => `<button data-predict-action="${a}"></button>`).join("")}`;
const { activatePredictView } = await import("../features/predict-controller.js");
const { wirePredictControls } = await import("../features/predict-view.js");
const { fetchJson } = await import("../files.js");
const { manifest, state, ElectionData } = await import("../state.js");
const { base64urlEncode } = await import("../utils.js");
wirePredictControls();

const seat = (name, region, labour, conservative, reform, others) => ({
  n: name,
  r: region,
  w: "labour",
  p: [
    ["labour", labour],
    ["conservative", conservative],
    ["reform", reform],
    ["others", others],
  ],
});
// South 45.4 / 30.6 / 23.4 and north 33.33 / 30 / 20 make England 36.35 / 30.15 / 20.85.
const BASELINE = {
  seats: [seat("S", "south", 454, 306, 234, 6), seat("N", "north", 1000, 900, 600, 500)],
};
// South 45.6 / 25.6 / 28.2, north 30 / 28 / 34.
const FORECAST = {
  seats: [seat("S", "south", 456, 256, 282, 6), seat("N", "north", 900, 840, 1020, 240)],
};

const inputFor = (region, party) =>
  document.querySelector(`input[data-region-key="${region}"][data-party-key="${party}"]`);
const type = (region, party, value) => {
  const input = inputFor(region, party);
  input.value = String(value);
  input.dispatchEvent(new Event("change"));
};
const click = (action) => document.querySelector(`[data-predict-action="${action}"]`).click();
const toggle = () => document.querySelector(".maps-predict-expand-btn").click();
const tableRow = (region) => inputFor(region, "labour").closest("tr");
const otherCell = (region) => tableRow(region).lastElementChild;
const rowText = (region) => [
  ...[...tableRow(region).querySelectorAll("input")].map((input) => Number(input.value)),
  Number(otherCell(region).textContent),
];
const isRed = (region) => otherCell(region).classList.contains("maps-predict-grid-total-over");
const projection = () => state.electionData.currentSeats.map(({ votes }) => votes);
const baselineVotes = () => state.comparisonElectionData.currentSeats.map(({ votes }) => votes);

async function open(search = "") {
  window.history.replaceState({}, "", `/maps${search}`);
  await activatePredictView();
}

describe("the prediction grid", () => {
  beforeEach(async () => {
    manifest.init({
      parliamentFeatures: {
        p: {
          predictAnchorElectionId: "anchor",
          nextElectionYear: 2030,
          predict: {
            model: "fptp",
            modelledPartyKeys: ["labour", "conservative", "reform"],
            aggregate: { key: "england", label: "England" },
            gridSections: [
              {
                id: "all",
                columnKeys: ["labour", "conservative", "reform"],
                containsAggregate: true,
              },
            ],
          },
        },
      },
      mapModes: { 1: { regions: [{ name: "South" }, { name: "North" }] } },
      elections: [{ id: "anchor", mapId: 1, model: true }],
      files: {
        elections: {
          mapsById: { 1: "maps/m.topo.json" },
          electionsById: { anchor: "results/r.json" },
        },
      },
    });
    fetchJson.mockResolvedValue(FORECAST);
    state.currentParliament = "p";
    state.currentElection = { id: "anchor", mapId: 1 };
    state.currentRegionLabelsByKey = new Map([
      ["south", "South"],
      ["north", "North"],
    ]);
    state.comparisonElectionData = new ElectionData(BASELINE);
    vi.spyOn(state, "setupMapData").mockImplementation(() => {});
    vi.stubGlobal("alert", vi.fn());
    vi.stubGlobal("prompt", vi.fn());
    await open();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  const applyForecast = async () => {
    click("apply");
    await vi.waitFor(() => expect(inputFor("south", "conservative")?.value).toBe("26"));
  };

  it("opens on the published result", () => {
    expect(rowText("england")).toEqual([36, 30, 21, 13]);
    expect(projection()).toEqual(baselineVotes());
  });

  it("loads the forecast as whole numbers over exact shares, and an edit replaces one", async () => {
    await applyForecast();
    expect(rowText("south")).toEqual([46, 26, 28, 1]);
    expect(rowText("england")).toEqual([34, 27, 33, 6]);
    expect(inputFor("england", "labour").disabled).toBe(true);
    expect(projection()[0].labour).toBeCloseTo(456, 6);

    type("south", "labour", 45);
    click("submit");
    expect(inputFor("south", "labour").value).toBe("45");
    // 45 is the rounded baseline, so Labour has not moved from 45.4.
    expect(state.predictModel.ballots[0].swing("south", "labour")).toBe(0);
    expect(rowText("south")).toEqual([45, 26, 28, 1]);
    expect(window.alert).not.toHaveBeenCalled();
  });

  it("keeps the map and the link when regions are hidden, and edits them from the England row", async () => {
    await applyForecast();
    const projected = projection();
    const shown = rowText("england");
    toggle();
    expect(inputFor("south", "labour")).toBeNull();
    expect(rowText("england")).toEqual(shown);
    click("submit");
    expect(projection()).toEqual(projected);

    await open(window.location.search);
    expect(inputFor("south", "labour")).toBeNull();
    expect(rowText("england")).toEqual(shown);
    expect(projection()[1].reform).toBeCloseTo(projected[1].reform, 1);

    type("england", "reform", 30); // from 33
    expect(rowText("england")).toEqual([34, 27, 30, 9]);
    toggle();
    expect(rowText("south")).toEqual([46, 26, 25, 4]);
    type("south", "reform", 45);
    expect(rowText("south")).toEqual([46, 26, 45, -16]);
    expect(isRed("south")).toBe(true);
    expect(inputFor("england", "reform").value).toBe("35");
    type("south", "reform", "");
    expect(rowText("south")).toEqual([46, 26, 23, 6]);
    expect(isRed("south")).toBe(false);
  });

  it("shows, submits, hides and submits an England prediction without changing it", () => {
    type("england", "labour", 38);
    type("england", "reform", 19);
    click("submit");
    const shown = rowText("england");
    const projected = projection();
    for (let i = 0; i < 2; i++) {
      toggle();
      expect(rowText("england")).toEqual(shown);
      click("submit");
      projection().forEach((votes, index) => {
        Object.entries(votes).forEach(([party, count]) => {
          expect(count).toBeCloseTo(projected[index][party], 6);
        });
      });
    }
    expect(window.alert).not.toHaveBeenCalled();
  });

  it("shows and submits an England prediction that would take one region over 100", () => {
    type("england", "labour", 38); // the south would total 101
    click("submit");
    toggle();
    expect(rowText("south")).toEqual([47, 30, 23, 0]);
    expect(isRed("south")).toBe(false);
    expect(inputFor("england", "labour").value).toBe("38");
    click("submit");
    expect(window.alert).not.toHaveBeenCalled();
  });

  it("refuses to submit or share a prediction over 100, with its true total", () => {
    type("england", "reform", 70);
    expect(rowText("england")).toEqual([36, 30, 70, -36]);
    expect(isRed("england")).toBe(true);
    click("submit");
    click("share");
    const text =
      "Entered percentages exceed 100% for: England (136%). Please reduce inputs before submitting.";
    expect(window.alert.mock.calls).toEqual([[text], [text]]);
    expect(window.prompt).not.toHaveBeenCalled();
    expect(projection()).toEqual(baselineVotes());

    type("england", "reform", 30);
    expect(isRed("england")).toBe(false);
    click("share");
    expect(window.alert).toHaveBeenCalledTimes(2);
    expect(window.prompt.mock.calls[0][1]).toContain("predict=");
  });

  it("refuses an England entry over 100 while hidden regions hold the forecast", async () => {
    await applyForecast();
    const projected = projection();
    toggle();
    type("england", "reform", 70);
    expect(rowText("england")).toEqual([34, 27, 70, -31]);
    expect(isRed("england")).toBe(true);
    click("submit");
    click("share");
    expect(window.alert).toHaveBeenCalledTimes(2);
    expect(window.alert).toHaveBeenLastCalledWith(expect.stringContaining(": England (131%)."));
    expect(window.prompt).not.toHaveBeenCalled();
    expect(projection()).toEqual(projected);

    // The link such a prediction would have.
    await open(`?predict=${state.predictModel.serialize()}`);
    expect(rowText("england")).toEqual([34, 27, 70, -31]);
    expect(window.alert).toHaveBeenCalledTimes(3);
    expect(projection()).toEqual(baselineVotes());

    toggle();
    click("submit");
    expect(window.alert).toHaveBeenLastCalledWith(
      expect.stringMatching(/: North \(\d+%\), South \(\d+%\)\./),
    );
    toggle();
    type("england", "reform", 33);
    expect(rowText("england")).toEqual([34, 27, 33, 6]);
    expect(isRed("england")).toBe(false);
    click("submit");
    projection().forEach((votes, index) => {
      expect(votes.reform).toBeCloseTo(projected[index].reform, 1);
    });
    expect(window.alert).toHaveBeenCalledTimes(4);
  });

  it("steps an England cell down from the whole number shown over hidden forecast shares", async () => {
    await applyForecast();
    toggle();
    const input = inputFor("england", "labour"); // 33.9, shown as 34
    input.stepDown();
    input.dispatchEvent(new Event("change"));
    expect(rowText("england")).toEqual([33, 27, 33, 7]);
    expect(state.predictModel.ballots[0].cell("south", "labour").share).toBeCloseTo(44.6, 9);
  });

  it("opens a link over 100 with its shares, the alert and the starting result", async () => {
    const payload = base64urlEncode(JSON.stringify({ e: 0, r: [["england", "reform", 70]] }));
    await open(`?predict=${payload}`);
    expect(rowText("england")).toEqual([36, 30, 70, -36]);
    expect(isRed("england")).toBe(true);
    expect(window.alert).toHaveBeenCalledExactlyOnceWith(expect.stringContaining("England (136%)"));
    expect(projection()).toEqual(baselineVotes());
    // The address still holds the prediction the grid shows.
    expect(new URLSearchParams(window.location.search).get("predict")).toBe(payload);
  });
});
