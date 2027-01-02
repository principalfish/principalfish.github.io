import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { JSDOM } from "jsdom";
import { describe, it, expect, beforeAll, afterAll, vi } from "vitest";

// Loads the real UK page (its header, the shell and fragments, the page entry, d3 and topojson)
// with the committed data files, once per election, and reads what the page then shows. The US
// page is loaded too, for the shading legend both pages share.

// The poll tracker's d3 import is written relative to the built bundle, not this source tree.
vi.mock("../site/vendor/d3.v7.esm.js", () => import("../../site/vendor/d3.v7.esm.js"));
// The vendored topojson build points at a missing source map, which Vite reports as an error if
// it loads the file itself. This is the same code, loaded by Node instead.
vi.mock("../../site/vendor/topojson-client.v3.esm.js", () => {
  const code = readFileSync(resolve(process.cwd(), "site/vendor/topojson-client.v3.esm.js"));
  return import(/* @vite-ignore */ `data:text/javascript;base64,${code.toString("base64")}`);
});

const PAGE_DIR = resolve(process.cwd(), "electionmaps");
const MANIFEST = JSON.parse(readFileSync(resolve(PAGE_DIR, "data/map-modes.json"), "utf8"));
const PAGES = {
  electionmaps: {
    fragments: ["postcode", "polltracker"],
    start: () => import("../../electionmaps/electionmaps.js"),
  },
  uselectionmaps: {
    fragments: [],
    start: () => import("../../uselectionmaps/uselectionmaps.js"),
  },
};
const SOURCE_NOTE = "Sources: UK Parliament, ONS, parlconst.org (edited).";
const SOURCE_NOTE_1992 =
  "Sources: UK Parliament, ONS, parlconst.org, Scottish Boundary Commission (edited).";

// The published seat totals, by the names the page shows, written out here so that a change to
// the data shows. They are those of UK Political Info (http://www.ukpolitical.info/1992.htm and
// likewise for the other years) and, for Northern Ireland, ARK
// (https://www.ark.ac.uk/elections/fw92.htm, fw97, fw01, fw05), as recorded in SEATS_WON in
// data/importers/results/westminster/convert_historic_results.py. "Others" is Tatton and the
// Speaker in 1997, the Speaker in 2001, and Blaenau Gwent and the Speaker in 2005.
const PUBLISHED_SEATS = {
  1992: {
    Conservative: 336,
    Labour: 271,
    "Liberal Democrats": 20,
    "Ulster Unionist Party": 9,
    "Plaid Cymru": 4,
    SDLP: 4,
    "Democratic Unionist Party": 3,
    "Scottish National Party": 3,
    "Ulster Popular Unionist Party": 1,
  },
  1997: {
    Labour: 418,
    Conservative: 165,
    "Liberal Democrats": 46,
    "Ulster Unionist Party": 10,
    "Scottish National Party": 6,
    "Plaid Cymru": 4,
    SDLP: 3,
    "Democratic Unionist Party": 2,
    "Sinn Féin": 2,
    Others: 2,
    "UK Unionist Party": 1,
  },
  2001: {
    Labour: 412,
    Conservative: 166,
    "Liberal Democrats": 52,
    "Ulster Unionist Party": 6,
    "Democratic Unionist Party": 5,
    "Scottish National Party": 5,
    "Plaid Cymru": 4,
    "Sinn Féin": 4,
    SDLP: 3,
    "Health Concern": 1,
    Others: 1,
  },
  2005: {
    Labour: 355,
    Conservative: 198,
    "Liberal Democrats": 62,
    "Democratic Unionist Party": 9,
    "Scottish National Party": 6,
    "Sinn Féin": 5,
    "Plaid Cymru": 3,
    SDLP: 3,
    Others: 2,
    "Health Concern": 1,
    Respect: 1,
    "Ulster Unionist Party": 1,
  },
};

const $ = (id) => document.getElementById(id);
const all = (selector) => [...document.querySelectorAll(selector)];

let dom;
let pageDir;
let requested;
let consoleError;

/** Serves the page's requests from the repo: the shell by its URL, data relative to the page. */
async function fetchFromDisk(url) {
  requested.push(String(url));
  const path = url instanceof URL ? fileURLToPath(url) : resolve(pageDir, url);
  const text = readFileSync(path, "utf8");
  return { ok: true, status: 200, text: async () => text, json: async () => JSON.parse(text) };
}

const openElection = (year) => openPage(`${year}-general`);

/** Loads a map page at `?election=<id>`, as its index.html does. */
async function openPage(id, name = "electionmaps") {
  const { fragments, start } = PAGES[name];
  pageDir = resolve(process.cwd(), name);
  requested = [];
  vi.resetModules();
  const search = `?election=${id}`;
  dom?.window.close();
  // The page's own scripts don't run in this window: the lines below stand in for them.
  dom = new JSDOM(readFileSync(resolve(pageDir, "index.html"), "utf8"), {
    url: `http://localhost/${name}/${search}`,
  });
  const { window: page } = dom;
  vi.stubGlobal("window", page);
  for (const key of ["document", "navigator", "SVGElement", "Node"]) {
    vi.stubGlobal(key, page[key]);
  }
  // d3-zoom sizes its extent from the svg's viewBox, which jsdom doesn't parse.
  Object.defineProperty(page.SVGSVGElement.prototype, "viewBox", {
    get() {
      const [x, y, width, height] = this.getAttribute("viewBox").split(/\s+/).map(Number);
      return { baseVal: { x, y, width, height } };
    },
  });

  const { loadShell } = await import("../shell-loader.js");
  await loadShell(fragments);
  await start();
  // The entry doesn't expose its promise. A load ends by rewriting the URL, or with an error.
  await vi.waitFor(
    () => {
      if (window.location.search === search && !consoleError.mock.calls.length) {
        throw new Error(`${id} is still loading`);
      }
    },
    { timeout: 30_000 },
  );
  expect(consoleError.mock.calls).toEqual([]);
  if (!$("mapsVoteTotalsToggle").hidden) $("mapsVoteTotalsToggle").click();
}

/** The totals table's rows. The change columns are null where blank. */
function totals() {
  const change = (cell) => (cell.textContent === "" ? null : Number(cell.textContent));
  return all("#mapsVoteTotalsBody tr").map(({ cells }) => ({
    party: cells[0].textContent,
    seats: Number(cells[1].textContent),
    seatsChange: change(cells[2]),
    votes: Number(cells[3].textContent.replaceAll(",", "")),
    shareChange: change(cells[5]),
  }));
}

const seatsByParty = () =>
  Object.fromEntries(totals().flatMap(({ party, seats }) => (seats ? [[party, seats]] : [])));

/** Each row's seat change against a published result, from the seats the row shows. */
const changesFrom = (published) =>
  totals().map(({ party, seats }) => [party, seats - (published[party] ?? 0)]);
const shownChanges = () => totals().map(({ party, seatsChange }) => [party, seatsChange]);

const changesHidden = () => $("mapsVoteTotalsTable").classList.contains("hide-comparison-cols");
const shapes = () => all("#mapContent .maps-region-path");
const seatRows = () => all("#mapsSeatList .maps-seat-row");
const mapRequests = () => requested.filter((url) => url.startsWith("data/maps/"));

// The page adds the "other" party (a winning independent or Speaker) to "Others".
const foldOther = (party) => (party === "Other" ? "Others" : party);

/** The seats in the list marked as gains, each with its winner and the party it was won from. */
const gains = () =>
  seatRows().flatMap((row) => {
    const from = row.querySelector(".maps-seat-gain .maps-seat-icon");
    if (!from) return [];
    const winner = row.querySelector(".maps-seat-owner-icon");
    return [{ to: foldOther(winner.title), from: foldOther(from.title) }];
  });

function expectCreditLine(note) {
  const line = $("mapsSourceNote");
  expect(line.hidden).toBe(false);
  expect(line.textContent).toBe(`${note} Full credits`);
  const link = line.querySelector("a");
  expect(link.textContent).toBe("Full credits");
  expect(link.getAttribute("href")).toBe("credits.html");
}

beforeAll(() => {
  const Observer = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  vi.stubGlobal("ResizeObserver", Observer);
  vi.stubGlobal("IntersectionObserver", Observer);
  vi.stubGlobal("fetch", fetchFromDisk);
  // startApp reports a failed load to the console.
  consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
});

afterAll(() => {
  consoleError.mockRestore();
  dom?.window.close();
  vi.unstubAllGlobals();
});

describe.each([
  { year: 1992, seatCount: 651, mapName: "westminster-1992" },
  { year: 1997, seatCount: 659, mapName: "westminster-1997" },
  { year: 2001, seatCount: 659, mapName: "westminster-1997" },
  { year: 2005, seatCount: 646, mapName: "westminster-2005" },
])("the $year general election page", ({ year, seatCount, mapName }) => {
  beforeAll(() => openElection(year), 60_000);

  it("gives the published seat totals", () => {
    expect($("mapsSubtitle").textContent).toContain(`${year} Election`);
    expect(seatsByParty()).toEqual(PUBLISHED_SEATS[year]);
  });

  it("draws its own map, with a shape for every seat", () => {
    const [mapId] = Object.entries(MANIFEST.mapModes).find(([, mode]) => mode.name === mapName);
    expect(mapRequests()).toEqual([`data/${MANIFEST.files.elections.mapsById[mapId]}`]);

    const onMap = shapes().map((path) => path.__data__.properties.name.toLowerCase());
    expect(onMap).toHaveLength(seatCount);
    expect(onMap.sort()).toEqual(
      seatRows()
        .map((row) => row.dataset.seatKey)
        .sort(),
    );
    expect(shapes().filter((path) => !/^M.*Z$/.test(path.getAttribute("d")))).toEqual([]);
  });

  it("colours the map with the published number of seats for each party", () => {
    const partyByColour = new Map(
      MANIFEST.parties
        .filter(({ name }) => name in PUBLISHED_SEATS[year])
        .map(({ name, colour }) => [colour, name]),
    );
    const coloured = {};
    for (const path of shapes()) {
      const fill = path.getAttribute("fill");
      const party = partyByColour.get(fill) ?? fill;
      coloured[party] = (coloured[party] ?? 0) + 1;
    }
    expect(coloured).toEqual(PUBLISHED_SEATS[year]);
  });

  it("shows the credit line with a link to the credits page", () => {
    expectCreditLine(year === 1992 ? SOURCE_NOTE_1992 : SOURCE_NOTE);
  });
});

describe.each([
  // gone: each party that won seats last time and did not stand again, with the region it held.
  {
    year: 2010,
    previous: 2005,
    gone: { "Health Concern": "westmidlands", Respect: "london" },
  },
  { year: 2005, previous: 2001, gone: {} },
  { year: 1997, previous: 1992, gone: { "Ulster Popular Unionist Party": "northernireland" } },
])("$year compared with $previous, on another map", ({ year, previous, gone }) => {
  beforeAll(() => openElection(year), 60_000);

  it("has a row for each of last time's winners", () => {
    const listed = totals().map(({ party }) => party);
    expect(listed).toEqual(expect.arrayContaining(Object.keys(PUBLISHED_SEATS[previous])));
    expect(new Set(listed).size).toBe(listed.length);
  });

  it("shows the seat lost by each party that did not stand again, in its region only", () => {
    const lost = () =>
      totals()
        .filter(({ votes }) => votes === 0)
        .map(({ party, seats, seatsChange, shareChange }) => {
          expect(shareChange).toBeLessThan(0);
          return [party, seats, seatsChange];
        })
        .sort();
    const losses = (parties) => parties.sort().map((party) => [party, 0, -1]);
    expect(lost()).toEqual(losses(Object.keys(gone)));
    const regions = [...$("mapsFilterRegion").options].map(({ value }) => value);
    expect(regions).toEqual(expect.arrayContaining(Object.values(gone)));
    for (const region of regions.filter((value) => value !== "all")) {
      choose("mapsFilterRegion", region);
      const here = Object.keys(gone).filter((party) => gone[party] === region);
      expect([region, lost()]).toEqual([region, losses(here)]);
    }
    choose("mapsFilterRegion", "all");
  });

  it("shows the change in each listed party's total", () => {
    expect(requested).toContain(`data/results/uk-general-${previous}.json`);
    expect(changesHidden()).toBe(false);
    expect(shownChanges()).toEqual(changesFrom(PUBLISHED_SEATS[previous]));
    expect(shownChanges().some(([, change]) => change !== 0)).toBe(true);
    const shareChanges = totals().map(({ shareChange }) => shareChange);
    expect(shareChanges.every(Number.isFinite)).toBe(true);
    expect(shareChanges.some((change) => change !== 0)).toBe(true);
  });

  it("shows no seat as a gain and offers no seat-by-seat comparison", () => {
    expect(seatRows()).toHaveLength(shapes().length);
    expect(gains()).toEqual([]);
    expect($("mapsFilterGainsOnly").hidden).toBe(true);
    expect($("mapsChoroplethVoteShareChangeOption").hidden).toBe(true);
  });
});

describe("2001 compared with 1997, on the same map", () => {
  beforeAll(() => openElection(2001), 60_000);

  it("shows the change in each party's total", () => {
    expect(requested).toContain("data/results/uk-general-1997.json");
    expect(changesHidden()).toBe(false);
    expect(shownChanges()).toEqual(changesFrom(PUBLISHED_SEATS[1997]));
  });

  it("marks seat gains that add up to those changes", () => {
    const net = {};
    for (const { to, from } of gains()) {
      net[to] = (net[to] ?? 0) + 1;
      net[from] = (net[from] ?? 0) - 1;
    }
    const parties = new Set([
      ...Object.keys(PUBLISHED_SEATS[1997]),
      ...Object.keys(PUBLISHED_SEATS[2001]),
    ]);
    for (const party of parties) {
      const change = (PUBLISHED_SEATS[2001][party] ?? 0) - (PUBLISHED_SEATS[1997][party] ?? 0);
      expect([party, net[party] ?? 0]).toEqual([party, change]);
    }
  });

  it("offers the gains filter and the vote share change shading", () => {
    expect($("mapsChoroplethVoteShareChangeOption").hidden).toBe(false);
    const button = $("mapsFilterGainsOnly");
    expect(button.hidden).toBe(false);
    const gained = gains().length;
    expect(gained).toBeGreaterThan(0);
    button.click();
    expect(seatRows()).toHaveLength(gained);
    expect(gains()).toHaveLength(gained);
  });
});

describe("1992, the earliest election", () => {
  beforeAll(() => openElection(1992), 60_000);

  it("shows no comparison", () => {
    expect(changesHidden()).toBe(true);
    expect(gains()).toEqual([]);
  });
});

describe("the credit line of the other past entries", () => {
  it.each([
    ["eu-referendum-2016", "2016 EU Referendum", "Chris Hanretty"],
    ["current-parliament", "Current Parliament", "Wikipedia"],
    ["2019-general-changed-boundaries", "2019 Election (changed boundaries)", "Wikipedia"],
    ["2019-general", "2019 Election", "Wikipedia"],
  ])(
    "shows on %s, with the link to the credits page",
    async (id, name, source) => {
      await openPage(id);
      expect($("mapsSubtitle").textContent).toContain(name);
      expectCreditLine(`Sources: ${source}, Ordnance Survey (edited).`);
    },
    60_000,
  );
});

describe("the referendum page", () => {
  beforeAll(() => openPage("eu-referendum-2016"), 60_000);

  it("has no info button, only the credit line with its link", () => {
    // The fragments the page itself asks for, since this file loads its own list.
    const [, list] = readFileSync(resolve(PAGE_DIR, "index.html"), "utf8").match(
      /loadShell\(\[(.*?)\]\)/,
    );
    expect(list.match(/[\w-]+/g)).toEqual(PAGES.electionmaps.fragments);

    const [firstGroup] = all(".maps-toolbar-group");
    expect([...firstGroup.children].map((button) => button.textContent)).toEqual([
      "Reset",
      "Filters",
      "Choropleths",
    ]);
    expect(all("button").filter((button) => /ⓘ|\binfo\b/i.test(button.outerHTML))).toEqual([]);
    expectCreditLine("Sources: Chris Hanretty, Ordnance Survey (edited).");
  });
});

/** The legend is within the map, clear of the credit line and notes below it. */
function expectLegend(title) {
  const legend = $("mapsChoroplethLegend");
  expect(legend.hidden).toBe(false);
  expect(legend.querySelector(".maps-choropleth-legend-title").textContent).toBe(title);
  const map = $("mapsViewport");
  expect(map.contains(legend)).toBe(true);
  for (const id of ["mapsSourceNote", "mapsMapFooter"]) {
    expect(map.closest("section").contains($(id))).toBe(true);
    expect(map.contains($(id))).toBe(false);
  }
  expect($("mapsSourceNote").hidden).toBe(false);
  expect($("mapsCertaintyCard").hidden).toBe(true);
}

function choose(id, value) {
  $(id).value = value;
  $(id).dispatchEvent(new window.Event("change", { bubbles: true }));
}

describe("the shading legend", () => {
  it("shows on the referendum map", async () => {
    await openPage("eu-referendum-2016");
    expectLegend("Leave vote share");
  }, 60_000);

  describe.each([
    ["electionmaps", "2001-general", "labour", "Labour"],
    ["uselectionmaps", "2024-us-senate", "democrat", "Democratic"],
  ])("on %s", (page, id, party, partyName) => {
    beforeAll(() => openPage(id, page), 60_000);

    it("shows, updates and hides with the shading", () => {
      expect($("mapsChoroplethLegend").hidden).toBe(true);
      choose("mapsChoroplethType", "voteShare");
      choose("mapsChoroplethParty", party);
      expectLegend(`${partyName} vote share`);
      expect($("mapsChoroplethVoteShareChangeOption").hidden).toBe(false);
      choose("mapsChoroplethType", "voteShareChange");
      expectLegend(`${partyName} vote share change`);
      choose("mapsChoroplethType", "none");
      expect($("mapsChoroplethLegend").hidden).toBe(true);
      expect($("mapsChoroplethLegend").textContent).toBe("");
      // Each change of shading redraws every seat, which is slow under a full run.
    }, 30_000);

    it("lets the map be dragged and zoomed around it, but not from it", () => {
      choose("mapsChoroplethType", "voteShare");
      const svg = $("mapsViewport").querySelector(".maps-svg");
      const position = () => String(svg.__zoom);
      const mouse = (target, type, clientX) =>
        target.dispatchEvent(
          new window.MouseEvent(type, { bubbles: true, cancelable: true, view: window, clientX }),
        );
      const drag = (target) => {
        mouse(target, "mousedown", 0);
        mouse(window, "mousemove", 40);
        mouse(window, "mouseup", 40);
      };
      const wheel = (target) =>
        target.dispatchEvent(
          new window.WheelEvent("wheel", { bubbles: true, cancelable: true, deltaY: -100 }),
        );
      for (const move of [wheel, drag]) {
        const before = position();
        move($("mapsChoroplethLegend"));
        expect(position()).toBe(before);
        move(svg);
        expect(position()).not.toBe(before);
      }
    }, 30_000);
  });
});
