import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as d3 from "../../site/vendor/d3.v7.esm.js";

const fetchJson = vi.hoisted(() => vi.fn());
vi.mock("../files.js", () => ({ fetchJson }));
// The view's d3 import is written relative to the built bundle, not this source tree.
vi.mock("../site/vendor/d3.v7.esm.js", () => import("../../site/vendor/d3.v7.esm.js"));
// dom.js (imported for the header test) loads topojson, whose vendored build points at a missing
// source map; no map is drawn here.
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

const shell = readFileSync(new URL("../shell.html", import.meta.url), "utf8");
const fragment = readFileSync(new URL("../fragments/polltracker.html", import.meta.url), "utf8");

/** Forty daily Westminster runs in one segment, each with seat/vote bands and chances. */
function history() {
  return Array.from({ length: 40 }, (_, index) => ({
    as_of_date: new Date(Date.UTC(2026, 8, 1 + index)).toISOString().slice(0, 10),
    segment_id: "stable-meaning",
    hung: 0.4,
    parties: {
      20: { s: 320, v: 38, sl: 280, sh: 360, vl: 35, vh: 41, pm: 0.55, pl: 0.8 },
      21: { s: 180, v: 27, sl: 140, sh: 220, vl: 24, vh: 30, pm: 0.05, pl: 0.2 },
    },
  }));
}

/** Forty simulated daily runs from Saturday 2026-08-29, so the first weekly tick is a day in. */
function historyFromSaturday() {
  return history().map((run, index) => ({
    ...run,
    as_of_date: new Date(Date.UTC(2026, 7, 29 + index)).toISOString().slice(0, 10),
  }));
}

/** A central-only election-day run a month before the simulated history begins on 09-01. */
function historyWithElectionDay() {
  return [
    { as_of_date: "2026-08-01", parties: { 20: { s: 411, v: 34 }, 21: { s: 121, v: 24 } } },
    ...history(),
  ];
}

describe.skipIf(!JSDOM)("actual poll tracker view", () => {
  let dom;
  let state;
  let view;
  beforeEach(async () => {
    vi.resetModules();
    fetchJson.mockReset();
    dom = new JSDOM(shell + fragment, { url: "http://localhost/electionmaps/" });
    vi.stubGlobal("window", dom.window);
    vi.stubGlobal("document", dom.window.document);
    vi.stubGlobal("navigator", dom.window.navigator);
    const module = await import("../state.js");
    state = module.state;
    module.manifest.init({
      parties: [
        { id: 20, key: "labour", name: "Labour", colour: "#e4003b" },
        { id: 21, key: "conservative", name: "Conservative", colour: "#0087dc" },
      ],
      mapModes: {},
      files: {},
      parliamentFeatures: {
        westminster: {
          polltrackerDataPath: "results/model_output_trends.json",
          polltrackerDefaultParties: [20, 21],
        },
      },
    });
    state.view = "polltracker";
    state.currentParliament = "westminster";
    state.currentElection = { model: true, mapId: 1 };
    view = await import("../features/polltracker-view.js");
    view.wirePollTrackerControls();
    fetchJson.mockResolvedValue(history());
  });
  afterEach(() => {
    dom?.window.close();
    vi.unstubAllGlobals();
  });

  /** Tick or untick the tracker's Uncertainty box as a reader would. */
  const tickUncertainty = (checked = true) => {
    const input = document.getElementById("mapsPollTrackerShowUncertainty");
    input.checked = checked;
    input.dispatchEvent(new window.Event("change"));
  };

  /** Choose a view (Seats, Votes, Chances or Majority) as a reader would. */
  const choose = (attribute, value) => {
    const radio = document.querySelector(`[data-polltracker-${attribute}="${value}"]`);
    radio.checked = true;
    radio.dispatchEvent(new window.Event("change"));
  };
  const chosen = (attribute) =>
    document
      .querySelector(`[data-polltracker-${attribute}]:checked`)
      .getAttribute(`data-polltracker-${attribute}`);
  const isHidden = (id) => document.getElementById(id).hidden;
  const bandCounts = () =>
    ["seats", "votes"].map(
      (metric) => document.querySelectorAll(`.maps-polltracker-band--${metric}`).length,
    );
  /** Titles of the drawn y axes: every axis label but the date's. */
  const yLabels = () =>
    [...document.querySelectorAll(".maps-polltracker-axis-label")]
      .map((node) => node.textContent)
      .filter((label) => label !== "Date");
  /** Each party's visible line, as its stroke, dash pattern and latest value. */
  const lines = () =>
    [...document.querySelectorAll("#mapsPollTrackerChartWrap path[stroke-width='2.1']")].map(
      (path) => [
        path.getAttribute("stroke"),
        path.getAttribute("stroke-dasharray"),
        path.__data__.at(-1),
      ],
    );
  const note = () => document.getElementById("mapsPollTrackerUncertaintyNote");

  it("opens on Seats alone, with both parties selected, Uncertainty unticked and no bands or note", async () => {
    await view.activatePollTrackerMode();
    expect(chosen("view")).toBe("seats");
    expect(document.getElementById("mapsPollTrackerShowUncertainty").checked).toBe(false);
    expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(false);
    expect(isHidden("mapsPollTrackerChancesOption")).toBe(false);
    expect(isHidden("mapsPollTrackerMajorityOption")).toBe(false);
    expect(
      [...document.querySelectorAll(".maps-polltracker-party-toggle input")].map((node) => [
        node.value,
        node.checked,
      ]),
    ).toEqual([
      ["20", true],
      ["21", true],
    ]);
    expect(document.querySelectorAll("#mapsPollTrackerChartWrap svg")).toHaveLength(1);
    expect(yLabels()).toEqual(["Seats"]);
    expect(lines()).toEqual([
      ["#e4003b", null, 320],
      ["#0087dc", null, 180],
    ]);
    expect(bandCounts()).toEqual([0, 0]);
    expect([note().hidden, note().textContent]).toEqual([true, ""]);
    expect(document.getElementById("mapsPollTrackerChartWrap").textContent).not.toContain("Solid");
  });

  it("draws only the chosen metric, in solid lines against one left axis", async () => {
    await view.activatePollTrackerMode();
    // The grid, the date axis and one y axis.
    const axes = () => document.querySelectorAll("g.maps-polltracker-axis").length;
    expect(axes()).toBe(3);
    // Whether each y tick label ends in %; the grid's ticks are blank and the date ticks left out.
    const percentTicks = () => {
      const labels = [...document.querySelectorAll(".maps-polltracker-axis .tick text")]
        .map((node) => node.textContent)
        .filter((label) => label && !/^\d{4}-/.test(label));
      expect(labels.length).toBeGreaterThan(2);
      return [...new Set(labels.map((label) => label.endsWith("%")))];
    };
    expect(percentTicks()).toEqual([false]);
    choose("view", "votes");
    expect(percentTicks()).toEqual([true]);
    expect(yLabels()).toEqual(["Vote %"]);
    expect(axes()).toBe(3);
    expect(lines()).toEqual([
      ["#e4003b", null, 38],
      ["#0087dc", null, 27],
    ]);
    choose("view", "chances");
    expect(yLabels()).toEqual(["Probability %"]);
    expect(percentTicks()).toEqual([true]);
    expect(axes()).toBe(3);
    expect(lines().map(([stroke, dash]) => [stroke, dash])).toEqual([
      ["#e4003b", null],
      ["#0087dc", null],
      ["#475569", "2 4"],
    ]);
    choose("view", "seats");
    expect(yLabels()).toEqual(["Seats"]);
    expect(percentTicks()).toEqual([false]);
    expect(lines()[0]).toEqual(["#e4003b", null, 320]);
  });

  it("adds bands and the note for the chosen metric only, the tick surviving every switch", async () => {
    await view.activatePollTrackerMode();
    const box = document.getElementById("mapsPollTrackerShowUncertainty");
    tickUncertainty();
    expect(bandCounts()).toEqual([2, 0]);
    expect(document.querySelectorAll(".maps-polltracker-band-shade")).toHaveLength(32);
    expect(note().hidden).toBe(false);
    expect(note().textContent).toContain("Shaded bands show 90% seat ranges");
    choose("view", "votes");
    expect(box.checked).toBe(true);
    expect(bandCounts()).toEqual([0, 2]);
    expect(note().textContent).toMatch(/^Shaded bands show 90% vote-share ranges/);
    choose("view", "chances");
    expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(true);
    expect(bandCounts()).toEqual([0, 0]);
    choose("view", "seats");
    expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(false);
    expect(box.checked).toBe(true);
    expect(bandCounts()).toEqual([2, 0]);
    tickUncertainty(false);
    expect(bandCounts()).toEqual([0, 0]);
    expect([note().hidden, note().textContent]).toEqual([true, ""]);
    choose("view", "votes");
    expect(bandCounts()).toEqual([0, 0]);
  });

  /** The forty runs with the named fields taken out of every party, and hung if named. */
  const historyWithout = (...fields) =>
    history().map((run) => {
      const copy = structuredClone(run);
      for (const field of fields) {
        if (field === "hung") delete copy.hung;
        for (const party of Object.values(copy.parties)) delete party[field];
      }
      return copy;
    });

  it("offers just Seats and Votes when the data has neither bands nor chances", async () => {
    fetchJson.mockResolvedValue(historyWithout("hung", "sl", "sh", "vl", "vh", "pm", "pl"));
    await view.activatePollTrackerMode();
    for (const metric of ["seats", "votes"]) {
      choose("view", metric);
      expect(isHidden("mapsPollTrackerChancesOption")).toBe(true);
      expect(isHidden("mapsPollTrackerMajorityOption")).toBe(true);
      expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(true);
      expect(note().hidden).toBe(true);
      expect(lines()).toHaveLength(2);
    }
  });

  it("hides Uncertainty on a metric without bands, leaving its lines plain and Chances offered", async () => {
    fetchJson.mockResolvedValue(historyWithout("vl", "vh"));
    await view.activatePollTrackerMode();
    tickUncertainty();
    choose("view", "votes");
    expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(true);
    expect(isHidden("mapsPollTrackerChancesOption")).toBe(false);
    expect(isHidden("mapsPollTrackerMajorityOption")).toBe(false);
    expect(bandCounts()).toEqual([0, 0]);
    expect(note().hidden).toBe(true);
    choose("view", "seats");
    expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(false);
    expect(bandCounts()).toEqual([2, 0]);
  });

  it("resets to Seats with Uncertainty unticked when a tracker is opened again", async () => {
    await view.activatePollTrackerMode();
    tickUncertainty();
    choose("view", "majority");
    await view.activatePollTrackerMode();
    expect(chosen("view")).toBe("seats");
    expect(document.getElementById("mapsPollTrackerShowUncertainty").checked).toBe(false);
    expect(yLabels()).toEqual(["Seats"]);
    expect(bandCounts()).toEqual([0, 0]);
    expect(note().hidden).toBe(true);
  });

  it("asks for a party when none is ticked, though Chances still draws the hung line", async () => {
    await view.activatePollTrackerMode();
    document.querySelectorAll(".maps-polltracker-party-toggle input").forEach((input) => {
      input.checked = false;
      input.dispatchEvent(new window.Event("change"));
    });
    expect(document.getElementById("mapsPollTrackerChartWrap").textContent).toBe(
      "Select at least one party.",
    );
    choose("view", "chances");
    expect(lines().map(([stroke]) => stroke)).toEqual(["#475569"]);
  });

  it("offers four views, with the Uncertainty box below them on Seats and Votes only", async () => {
    await view.activatePollTrackerMode();
    const [choices, range] = document.querySelector(".maps-polltracker-controls").children;
    expect(range.getAttribute("aria-label")).toBe("Poll tracker date range");
    const [views, box, ballots] = choices.children;
    expect([...views.children].map((label) => label.textContent.trim())).toEqual([
      "Seats",
      "Votes",
      "Chances",
      "Majority",
    ]);
    expect(box.textContent.trim()).toBe("Uncertainty");
    const boxHidden = ["seats", "votes", "chances", "majority"].map((name) => {
      choose("view", name);
      return box.hidden;
    });
    expect(boxHidden).toEqual([false, false, true, true]);
    // Westminster has one ballot, so no switch between two.
    for (const name of ["seats", "votes", "chances", "majority"]) {
      choose("view", name);
      expect(ballots.hidden).toBe(true);
    }
  });

  describe("with a list ballot", () => {
    /** The forty runs with a list vote, and its range on Labour alone. */
    const twoBallots = () =>
      history().map((run) => {
        const { 20: labour, 21: conservative } = run.parties;
        return {
          ...run,
          parties: {
            20: { ...labour, lv: 31, lvl: 28, lvh: 55 },
            21: { ...conservative, lv: 22 },
          },
        };
      });
    beforeEach(() => fetchJson.mockResolvedValue(twoBallots()));
    const latest = () => lines().map(([, , value]) => value);

    it("says the seat lines count both ballots' seats", async () => {
      await view.activatePollTrackerMode();
      tickUncertainty();
      expect(note().textContent).toMatch(
        /^Seat lines show the seats each party wins, constituency and list together\./,
      );
    });

    it("switches Votes between the ballots, opening on Constituency", async () => {
      await view.activatePollTrackerMode();
      const offered = ["seats", "votes", "chances", "majority"].map((name) => {
        choose("view", name);
        return !isHidden("mapsPollTrackerBallotSwitch");
      });
      expect(offered).toEqual([false, true, false, false]);
      choose("view", "votes");
      expect(chosen("ballot")).toBe("constituency");
      expect(latest()).toEqual([38, 27]);
      choose("ballot", "list");
      expect(latest()).toEqual([31, 22]);
      // Seats and chances cover both ballots, and the choice is still there on return.
      choose("view", "seats");
      expect(latest()).toEqual([320, 180]);
      choose("view", "votes");
      expect(chosen("ballot")).toBe("list");
      expect(latest()).toEqual([31, 22]);
      choose("ballot", "constituency");
      expect(latest()).toEqual([38, 27]);
      choose("ballot", "list");
      await view.activatePollTrackerMode();
      choose("view", "votes");
      expect(chosen("ballot")).toBe("constituency");
      expect(latest()).toEqual([38, 27]);
    });

    it("draws the chosen ballot's own ranges, in the bands and the tooltip", async () => {
      await view.activatePollTrackerMode();
      tickUncertainty();
      choose("view", "votes");
      expect(bandCounts()).toEqual([0, 2]);
      choose("ballot", "list");
      expect(bandCounts()).toEqual([0, 1]);
      expect(document.querySelector(".maps-polltracker-band--votes").__data__.at(-1)).toEqual([
        28, 55,
      ]);
      document
        .querySelector('#mapsPollTrackerChartWrap path[stroke="transparent"]')
        .dispatchEvent(
          new window.MouseEvent("mousemove", { clientX: 300, clientY: 100, bubbles: true }),
        );
      expect(document.querySelector(".maps-polltracker-tooltip").textContent).toMatch(
        /Vote %: 31\.00%\s*90% vote range: 28\.00–55\.00%/,
      );
    });

    it("hides Uncertainty on a list ballot stored without ranges", async () => {
      const runs = twoBallots();
      for (const run of runs) {
        delete run.parties[20].lvl;
        delete run.parties[20].lvh;
      }
      fetchJson.mockResolvedValue(runs);
      await view.activatePollTrackerMode();
      tickUncertainty();
      choose("view", "votes");
      expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(false);
      choose("ballot", "list");
      expect(isHidden("mapsPollTrackerUncertaintyToggle")).toBe(true);
      expect(bandCounts()).toEqual([0, 0]);
      expect(note().hidden).toBe(true);
      expect(latest()).toEqual([31, 22]);
    });

    it("shows a tracker without a list ballot its one vote, whatever was chosen before", async () => {
      await view.activatePollTrackerMode();
      choose("view", "votes");
      choose("ballot", "list");
      fetchJson.mockResolvedValue(history());
      await view.activatePollTrackerMode();
      choose("view", "votes");
      expect(isHidden("mapsPollTrackerBallotSwitch")).toBe(true);
      expect(latest()).toEqual([38, 27]);
    });
  });

  it("lists only the chosen metric in the tooltip, with its range only while ticked", async () => {
    await view.activatePollTrackerMode();
    const hover = () => {
      document
        .querySelector('#mapsPollTrackerChartWrap path[stroke="transparent"]')
        .dispatchEvent(
          new window.MouseEvent("mousemove", { clientX: 300, clientY: 100, bubbles: true }),
        );
      return [...document.querySelector(".maps-polltracker-tooltip").children]
        .map((node) => node.textContent)
        .slice(2);
    };
    expect(hover()).toEqual(["Seats: 320"]);
    choose("view", "votes");
    expect(hover()).toEqual(["Vote %: 38.00%"]);
    tickUncertainty();
    expect(hover()).toEqual(["Vote %: 38.00%", "90% vote range: 35.00–41.00%"]);
    choose("view", "seats");
    expect(hover()).toEqual(["Seats: 320", "90% seat range: 280–360"]);
    choose("view", "chances");
    expect(hover()).toEqual(["Largest-party chance: 80%"]);
    choose("view", "majority");
    expect(hover()).toEqual(["Majority chance: 55%"]);
  });

  it("puts the latest poll below the chart, inside the tracker card and not in the subtitle", async () => {
    const footer = document.getElementById("mapsPollTrackerFooter");
    expect(footer.parentElement.classList.contains("maps-polltracker-card")).toBe(true);
    expect(footer.previousElementSibling.id).toBe("mapsPollTrackerChartWrap");
    // dom.js observes panel sizes at module load; jsdom has no layout to observe.
    const Observer = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    vi.stubGlobal("ResizeObserver", Observer);
    vi.stubGlobal("IntersectionObserver", Observer);
    // The page's own header, as in electionmaps/index.html.
    const header = document.createElement("header");
    header.innerHTML =
      '<h1 class="maps-title"></h1><p id="mapsSubtitle"></p><p id="mapsElectionCountdown" hidden></p>';
    document.body.prepend(header);
    const subtitle = document.getElementById("mapsSubtitle");
    state.predictionSnippet = "Latest poll used: Opinium (2026-10-28 to 2026-10-30)";
    const { renderHeader } = await import("../dom.js");
    renderHeader();
    expect(subtitle.textContent).toBe("Poll tracker · model output trends");
    expect(footer.hidden).toBe(false);
    expect([...footer.children].map((node) => [node.className, node.textContent])).toEqual([
      ["maps-map-footer-latest", state.predictionSnippet],
    ]);
  });

  it("draws the largest-party chance on Chances and the majority chance on Majority, each with hung", async () => {
    await view.activatePollTrackerMode();
    const wrap = document.getElementById("mapsPollTrackerChartWrap");
    choose("view", "chances");
    expect(lines().map(([stroke, , latest]) => [stroke, Math.round(latest)])).toEqual([
      ["#e4003b", 80],
      ["#0087dc", 20],
      ["#475569", 40],
    ]);
    expect(wrap.textContent).toContain("Solid = Largest-party chance, Dotted = Hung");
    expect(note().hidden).toBe(false);
    expect(note().textContent).toMatch(/^Chances of being the largest party if an election/);
    choose("view", "majority");
    expect(yLabels()).toEqual(["Probability %"]);
    expect(lines().map(([stroke, , latest]) => [stroke, Math.round(latest)])).toEqual([
      ["#e4003b", 55],
      ["#0087dc", 5],
      ["#475569", 40],
    ]);
    expect(wrap.textContent).toContain("Solid = Majority chance, Dotted = Hung");
    expect(note().textContent).toMatch(/^Chances of a majority if an election were held/);
    expect(note().textContent).toContain("Hung means no party wins a majority");
  });

  it("applies All / 30 / 90 windows by dates, keeping the range across a switch of metric", async () => {
    await view.activatePollTrackerMode();
    tickUncertainty();
    expect(document.querySelector(".maps-polltracker-band--seats").__data__).toHaveLength(40);
    document.querySelector('[data-polltracker-range="30"]').click();
    const band = document.querySelector(".maps-polltracker-band--seats");
    expect(band.__data__).toHaveLength(30);
    choose("view", "votes");
    expect(document.querySelector(".maps-polltracker-band--votes").__data__).toHaveLength(30);
    document.querySelector('[data-polltracker-range="90"]').click();
    expect(document.querySelector(".maps-polltracker-band--votes").__data__).toHaveLength(40);
  });

  it("keeps a view chosen while the data is still loading", async () => {
    let deliver;
    fetchJson.mockImplementation(
      () =>
        new Promise((done) => {
          deliver = done;
        }),
    );
    const loading = view.activatePollTrackerMode();
    choose("view", "votes");
    deliver(history());
    await loading;
    expect(chosen("view")).toBe("votes");
    expect(yLabels()).toEqual(["Vote %"]);
    expect(lines()).toEqual([
      ["#e4003b", null, 38],
      ["#0087dc", null, 27],
    ]);
  });

  it.each(["parliament", "view", "newer activation"])(
    "ignores delayed data after the %s changes",
    async (change) => {
      const pending = [];
      fetchJson.mockImplementation(
        () =>
          new Promise((done) => {
            pending.push(done);
          }),
      );
      const loading = view.activatePollTrackerMode();
      if (change === "parliament") state.currentParliament = "scottish_parliament";
      if (change === "view") state.view = "election";
      if (change === "newer activation") view.activatePollTrackerMode();
      pending[0](history());
      await loading;
      expect(state.pollTrackerData.timeline).toEqual([]);
      expect(document.querySelectorAll("#mapsPollTrackerChartWrap svg")).toHaveLength(0);
    },
  );

  describe("chart layout", () => {
    // jsdom has no layout, so the chart is drawn at its 760px floor: a 70px left gutter for the
    // y axis and a 16px right margin.
    const INNER_WIDTH = 760 - 70 - 16;
    const plot = () => document.querySelector("#mapsPollTrackerChartWrap svg > g");
    const MODES = {
      Seats: () => choose("view", "seats"),
      Votes: () => choose("view", "votes"),
      Chances: () => choose("view", "chances"),
      Majority: () => choose("view", "majority"),
    };

    it.each(Object.keys(MODES))("keeps the gridlines inside the plot: %s", async (mode) => {
      await view.activatePollTrackerMode();
      MODES[mode]();
      expect(plot().getAttribute("transform")).toBe("translate(70,14)");
      const grid = document
        .querySelector(".maps-polltracker-grid-line")
        .closest("g.maps-polltracker-axis");
      expect(grid.getAttribute("transform")).toBeNull();
      const gridLines = [...grid.querySelectorAll(".maps-polltracker-grid-line")];
      expect(gridLines.length).toBeGreaterThan(2);
      for (const line of gridLines) {
        expect(Number(line.getAttribute("x1") ?? 0)).toBe(0);
        expect(Number(line.getAttribute("x2"))).toBe(INNER_WIDTH);
      }
    });

    const timelineStart = () => state.pollTrackerData.timeline[0].dateKey;
    const hungPath = () =>
      document.querySelector('#mapsPollTrackerChartWrap path[stroke="#475569"]');
    const labourPath = () =>
      document.querySelector('#mapsPollTrackerChartWrap path[stroke="#e4003b"]');

    it.each(["Chances", "Majority"])(
      "starts the %s timeline on the first date with chances",
      async (mode) => {
        fetchJson.mockResolvedValue(historyWithElectionDay());
        await view.activatePollTrackerMode();
        expect(timelineStart()).toBe("2026-08-01");
        MODES[mode]();
        // The 40 simulated days fill the plot from its left edge.
        expect(hungPath().__data__).toHaveLength(40);
        expect(hungPath().getAttribute("d")).toMatch(/^M0,/);
        expect(labourPath().__data__).toHaveLength(40);
        expect(labourPath().getAttribute("d")).toMatch(/^M0,/);
        const ticks = [...document.querySelectorAll(".maps-polltracker-axis .tick text")].map(
          (node) => node.textContent,
        );
        expect(
          ticks.filter((tick) => /^\d{4}-/.test(tick)).every((tick) => tick >= "2026-09-01"),
        ).toBe(true);
      },
    );

    it("leaves a range window that starts after the first chance unchanged", async () => {
      fetchJson.mockResolvedValue(historyWithElectionDay());
      await view.activatePollTrackerMode();
      MODES.Majority();
      document.querySelector('[data-polltracker-range="30"]').click();
      expect(hungPath().__data__).toHaveLength(30);
      expect(hungPath().__data__).toEqual(
        state.pollTrackerData.hung.slice(-30).map((value) => value * 100),
      );
    });

    const xTicks = () =>
      [...document.querySelectorAll(".maps-polltracker-axis .tick")]
        .filter((tick) => /^\d{4}-/.test(tick.textContent))
        .map((tick) => [
          tick.textContent,
          Number(tick.getAttribute("transform").match(/translate\(([-\d.]+)/)[1]),
        ]);

    it.each(Object.keys(MODES))(
      "keeps the natural date ticks in the left gutter, even one a day in: %s",
      async (mode) => {
        fetchJson.mockResolvedValue(historyFromSaturday());
        await view.activatePollTrackerMode();
        MODES[mode]();
        const natural = d3
          .scaleTime()
          .domain(d3.extent(state.pollTrackerData.timeline, (entry) => entry.dateValue))
          .range([0, INNER_WIDTH])
          .ticks(Math.floor(INNER_WIDTH / 105))
          .map((tick) => d3.timeFormat("%Y-%m-%d")(tick));
        expect(xTicks().map(([date]) => date)).toEqual(natural);
        expect(xTicks()[0][0]).toBe("2026-08-30");
        // A rotated label reaches about 56px left of its tick.
        expect(70 + xTicks()[0][1]).toBeGreaterThanOrEqual(56);
      },
    );

    it("starts the chances timeline at the first largest-party chance when no hung odds exist", async () => {
      await view.activatePollTrackerMode();
      const data = state.pollTrackerData;
      data.hung = data.hung.map(() => null);
      for (const series of data.seriesByParty.values()) {
        series.pMaj = series.pMaj.map(() => null);
        series.pLargest = series.pLargest.map((value, index) => (index < 15 ? null : value));
      }
      MODES.Chances();
      expect(labourPath().__data__).toHaveLength(data.timeline.length - 15);
      expect(labourPath().getAttribute("d")).toMatch(/^M0,/);
      expect(xTicks().every(([date]) => date >= data.timeline[15].dateKey)).toBe(true);
    });

    it("keeps the Seats timeline from the election-day point", async () => {
      fetchJson.mockResolvedValue(historyWithElectionDay());
      await view.activatePollTrackerMode();
      const length = state.pollTrackerData.continuous.timeline.length;
      expect(length).toBeGreaterThan(40);
      expect(labourPath().__data__).toHaveLength(length);
      expect(labourPath().__data__[0]).toBe(411);
      expect(labourPath().getAttribute("d")).toMatch(/^M0,/);
    });

    const axisTop = () =>
      Math.max(
        ...[...document.querySelectorAll(".maps-polltracker-axis .tick text")]
          .map((node) => node.textContent)
          .filter((label) => /^[\d.]+%?$/.test(label))
          .map(Number.parseFloat),
      );

    it("sizes the axis to the drawn bands only while they are shown", async () => {
      fetchJson.mockResolvedValue(
        history().map((run) => ({
          ...run,
          parties: { ...run.parties, 20: { ...run.parties[20], sh: 500, vh: 60 } },
        })),
      );
      await view.activatePollTrackerMode();
      expect(axisTop()).toBe(350);
      tickUncertainty();
      expect(axisTop()).toBe(500);
      choose("view", "votes");
      expect(axisTop()).toBe(60);
      tickUncertainty(false);
      expect(axisTop()).toBe(45);
    });

    it.each(["Seats", "Votes"])(
      "runs the %s line through the election-day point unticked, and keeps it separate ticked",
      async (mode) => {
        fetchJson.mockResolvedValue(historyWithElectionDay());
        await view.activatePollTrackerMode();
        MODES[mode]();
        const segments = () => labourPath().getAttribute("d").match(/M/g);
        expect(labourPath().__data__).not.toContain(null);
        expect(segments()).toHaveLength(1);
        expect(labourPath().__data__).toHaveLength(
          state.pollTrackerData.continuous.timeline.length,
        );
        tickUncertainty();
        expect(labourPath().__data__).toContain(null);
        expect(segments()).toHaveLength(2);
        expect(labourPath().__data__).toHaveLength(state.pollTrackerData.timeline.length);
        tickUncertainty(false);
        expect(segments()).toHaveLength(1);
      },
    );

    it("marks a lone reading with a filled dot", async () => {
      fetchJson.mockResolvedValue(history().slice(0, 1));
      await view.activatePollTrackerMode();
      const dots = () =>
        [...document.querySelectorAll("#mapsPollTrackerChartWrap circle")].map((dot) =>
          dot.getAttribute("fill"),
        );
      expect(dots()).toEqual(["#e4003b", "#0087dc"]);
      choose("view", "votes");
      expect(dots()).toEqual(["#e4003b", "#0087dc"]);
    });

    it("draws the map count ticked and unticked, with the bands around it when ticked", async () => {
      const [electionDay, ...runs] = historyWithElectionDay();
      fetchJson.mockResolvedValue([
        electionDay,
        // A different count each day, so a shifted or reordered line shows up.
        ...runs.map((run, index) => ({
          ...run,
          parties: { ...run.parties, 20: { ...run.parties[20], s: 300 + index, sm: 317.4 } },
        })),
      ]);
      // The election-day result carried through August, then the forty daily runs.
      const august = Array(31).fill(411);
      const daily = Array.from({ length: 40 }, (_, index) => 300 + index);
      await view.activatePollTrackerMode();
      expect(labourPath().__data__).toEqual([...august, ...daily]);
      expect(document.querySelectorAll(".maps-polltracker-band--seats")).toHaveLength(0);
      expect(note().textContent).toBe("");
      tickUncertainty();
      // The same counts; the null breaks the line where the simulated runs begin.
      expect(labourPath().__data__).toEqual([...august, null, ...daily]);
      const band = document.querySelector(".maps-polltracker-band--seats").__data__;
      expect(band.at(-1)).toEqual([280, 360]);
      expect(note().textContent).toMatch(
        /^Seat lines show the seats each party wins on the map\. Shaded bands show 90% seat ranges/,
      );
    });
  });

  it("draws separate Westminster segments and restarts trailing smoothing at each boundary", async () => {
    fetchJson.mockResolvedValue(
      Array.from({ length: 6 }, (_, index) => ({
        as_of_date: `2026-09-0${index + 1}`,
        segment_id: index < 3 ? "old-config" : "new-config",
        hung: 0.5,
        parties: {
          20: {
            s: 300,
            v: 40,
            sl: index < 3 ? 200 - index * 100 : 400,
            sh: index < 3 ? 400 - index * 100 : 600,
            pm: 0.5,
          },
        },
      })),
    );
    await view.activatePollTrackerMode();
    tickUncertainty();
    const band = document.querySelector(".maps-polltracker-band--seats");
    expect(band.getAttribute("d").match(/M/g)).toHaveLength(2);
    expect(band.__data__).toEqual([
      [200, 400],
      [150, 350],
      [100, 300],
      [null, null],
      [400, 600],
      [400, 600],
      [400, 600],
    ]);
    expect(state.pollTrackerData.seriesByParty.get("20").seatLo).toEqual([
      200,
      100,
      0,
      null,
      400,
      400,
      400,
    ]);
    expect(document.getElementById("mapsPollTrackerUncertaintyNote").textContent).toContain(
      "trailing average over up to 5 model updates",
    );
  });
});
