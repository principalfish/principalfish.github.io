import { readFileSync } from "node:fs";
import { beforeEach, describe, expect, it } from "vitest";
import {
  AMSPredict,
  decodeForecastSwings,
  FPTPPredict,
  SenatePredict,
} from "../features/predict.js";
import { ElectionData, manifest, Seat, state } from "../state.js";
import { base64urlDecode, base64urlEncode } from "../utils.js";

const readJson = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
// The shipped settings, so the thresholds and columns are the ones the pages use.
const { parliamentFeatures } = readJson("../../electionmaps/data/map-modes-shell.json");
// Each prediction comes from the forecast's own functions, which
// data/tests/test_forecast_swings.py runs again.
const fixture = readJson("fixtures/forecast-swings.json");

const winnersOf = (seats) => Object.fromEntries(seats.map((seat) => [seat.seat, seat.winner]));
const decodeLink = (link) => JSON.parse(base64urlDecode(link));
const encodeLink = (payload) => base64urlEncode(JSON.stringify(payload));

/** Sets the page up on a case's baseline, and returns what the tests need from it. */
function openPage(parliament) {
  const { parties, regions, baseline, prediction, oldLink } = fixture[parliament];
  manifest.init({ parties, mapModes: { 1: { regions } }, elections: [], parliamentFeatures });
  state.comparisonElectionData = new ElectionData(baseline);
  state.currentRegionLabelsByKey = manifest.buildRegionLabelLookup(1);
  const Model = parliament === "holyrood" ? AMSPredict : FPTPPredict;
  const newModel = () => new Model(2030, parliamentFeatures[parliament].predict);
  const forecast = new ElectionData(prediction).baseSeats;
  const swings = decodeForecastSwings(prediction.swings);
  return {
    newModel,
    forecast,
    swings,
    oldLink,
    load(withSwings = swings) {
      const model = newModel();
      model.setAggregateExpanded(true);
      model.loadSimulationShares(forecast, withSwings);
      return model;
    },
    reopen(link) {
      const model = newModel();
      model.deserialize(link);
      return model;
    },
  };
}

/** Every share the grid shows, by ballot. */
function gridOf(model) {
  const { activeTab } = model;
  const grid = model.ballots.map((ballot) => {
    if (model.tabs) model.setActiveTab(ballot.key);
    return model
      .regions()
      .flatMap(({ regionKey }) =>
        model
          .parties(regionKey)
          .map((party) => [regionKey, party, model.getShare(regionKey, party)]),
      );
  });
  if (activeTab) model.setActiveTab(activeTab);
  return grid;
}

const swingsOf = (model) => model.ballots.map((ballot) => model.buildSwings(ballot));

describe.each(["westminster", "holyrood"])("the current forecast on %s's page", (parliament) => {
  let page;
  beforeEach(() => {
    page = openPage(parliament);
  });
  const edited = parliament === "holyrood" ? "glasgow" : "london";

  it("gives the forecast's winner and votes in every seat", () => {
    const projected = page.load().project();

    expect(winnersOf(projected)).toEqual(winnersOf(page.forecast));
    const bySeat = new Map(projected.map((seat) => [seat.seat, seat]));
    page.forecast.forEach(({ seat, votes }) => {
      const page = bySeat.get(seat).votes;
      new Set([...Object.keys(votes), ...Object.keys(page)]).forEach((party) => {
        // The forecast rounds each party to a whole vote.
        expect(Math.abs((page[party] || 0) - (votes[party] || 0))).toBeLessThanOrEqual(0.5 + 1e-6);
      });
    });
  });

  it("gives some seats wrongly when it works the swings back from the shares", () => {
    const winners = winnersOf(page.load(null).project());
    const wrong = page.forecast.filter(({ seat, winner }) => winners[seat] !== winner);

    // Not only seats that the forecast calls "others" and the page "other".
    expect(wrong.filter(({ winner }) => winner !== "others").length).toBeGreaterThan(0);
    if (parliament === "holyrood") expect(wrong.some((seat) => Seat.isList(seat))).toBe(true);
  });

  it("shows the forecast's final shares in the grid", () => {
    expect(gridOf(page.load())).toEqual(gridOf(page.load(null)));
  });

  it("works from the shares alone when the file has no swings", () => {
    const model = page.load(decodeForecastSwings(undefined));

    expect(model.ballots.every((ballot) => ballot.forecast === null)).toBe(true);
    const link = model.serialize();
    expect(link).toBe(page.oldLink.payload);
    expect(decodeLink(link)).not.toHaveProperty("f");
    expect(winnersOf(model.project())).toEqual(page.oldLink.winners);
  });

  it("opens a link shared before links held swings with the seats it gave", () => {
    expect(winnersOf(page.reopen(page.oldLink.payload).project())).toEqual(page.oldLink.winners);
  });

  it("changes one party's swing in one region when one cell is edited", () => {
    const model = page.load();
    const before = swingsOf(model);
    const seatsBefore = model.project();
    model.setShare(edited, "labour", 60);

    const [ballot] = model.ballots;
    const expected = before.map((swings) => new Map(swings));
    const typed = 60 - ballot.baseline.get(edited).get("labour");
    expected[0].set(edited, new Map(before[0].get(edited)).set("labour", typed));
    expect(swingsOf(model)).toEqual(expected);
    expect(before[0].get(edited).get("others")).not.toBe(0);

    const seats = model.project();
    const elsewhere = (list) => list.filter((seat) => seat.region !== edited);
    expect(elsewhere(seats)).toEqual(elsewhere(seatsBefore));
    expect(winnersOf(seats)).not.toEqual(winnersOf(seatsBefore));
  });

  it("gives a party no swing in a region whose cell is emptied", () => {
    const model = page.load();
    model.clearShare(edited, "reform");

    expect(model.getShare(edited, "reform")).toBe(model.getBaseline(edited, "reform"));
    const [swings] = swingsOf(model);
    expect(swings.get(edited).get("reform")).toBe(0);
    expect(swings.get(edited).get("labour")).toBe(
      page.swings.get("constituency").get(edited).get("labour"),
    );
    expect(swingsOf(page.reopen(model.serialize()))[0].get(edited).get("reform")).toBe(0);
  });

  it("gives a party no swing in any member region when its aggregate cell is emptied", () => {
    const model = page.load();
    const before = swingsOf(model);
    const { key, isMember } = model.aggregateConfig;
    model.setAggregateExpanded(false);
    model.clearShare(key, "reform");

    const expected = before.map((swings) => new Map(swings));
    const members = [...before[0].keys()].filter((region) => isMember(region));
    expect(members.length).toBeGreaterThan(1);
    members.forEach((region) => {
      expect(before[0].get(region).get("reform")).not.toBe(0);
      expected[0].set(region, new Map(before[0].get(region)).set("reform", 0));
    });
    expect(swingsOf(model)).toEqual(expected);

    const reopened = page.reopen(model.serialize());
    members.forEach((region) => {
      expect(swingsOf(reopened)[0].get(region).get("reform")).toBe(0);
    });
    expect(winnersOf(reopened.project())).toEqual(winnersOf(model.project()));
  });

  it("keeps a seat's baseline votes and winner when its swings take every party to 0", () => {
    const swings = new Map(page.swings);
    const wipedOut = [...swings.get("constituency").get(edited).keys()].map((p) => [p, -100]);
    swings.set("constituency", new Map(swings.get("constituency")).set(edited, new Map(wipedOut)));
    const model = page.load(swings);
    const inRegion = (seat) => seat.region === edited && !Seat.isList(seat);
    const baseline = model.baseSeats.filter(inRegion);
    const projected = new Map(model.project().map((seat) => [seat.seat, seat]));

    expect(baseline.length).toBeGreaterThan(0);
    baseline.forEach(({ seat, votes, winner }) => {
      const kept = projected.get(seat);
      expect(kept.winner).toBe(winner);
      // Westminster's forecast counts "other" as part of "others".
      const { other = 0, others = 0, ...named } = votes;
      const counted = { ...named, others: others + other };
      expect(Object.keys(kept.votes).sort()).toEqual(Object.keys(counted).sort());
      Object.entries(counted).forEach(([party, count]) => {
        expect(kept.votes[party]).toBeCloseTo(count, 6);
      });
    });
  });

  it("reopens a shared link to the same seats and grid", () => {
    const model = page.load();
    const link = model.serialize();
    const reopened = page.reopen(link);

    expect(winnersOf(reopened.project())).toEqual(winnersOf(page.forecast));
    expect(gridOf(reopened)).toEqual(gridOf(model));
    expect(decodeLink(link).r).toEqual([]);
    // No longer than a link that held every share.
    expect(link.length).toBeLessThan(page.oldLink.payload.length);
  });

  it("reopens a link to an edited forecast to the same seats and grid", () => {
    const model = page.load();
    model.setShare(edited, "labour", 41);
    model.clearShare(edited, "reform");
    const link = model.serialize();
    const reopened = page.reopen(link);

    expect(decodeLink(link).r).toHaveLength(2);
    expect(winnersOf(reopened.project())).toEqual(winnersOf(model.project()));
    expect(gridOf(reopened)).toEqual(gridOf(model));
    expect(reopened.serialize()).toBe(link);
  });

  it("moves only the edited party's swings when an aggregate edit takes regions to 100", () => {
    const model = page.load();
    const { key } = model.aggregateConfig;
    // Fill one region up to 100, so that the aggregate edit takes it past.
    model.setShare(
      edited,
      "reform",
      model.getShare(edited, "reform") + model.getOtherShare(edited),
    );
    const before = swingsOf(model);
    const [ballot] = model.ballots;
    // Labour gains a point on its share in each member region, and a region that passes 100 is
    // scaled back to it.
    const labourSwings = new Map(
      [...before[0]].map(([region, row]) => {
        if (!model.aggregateConfig.isMember(region)) return [region, row.get("labour")];
        const baselineOf = (party) => ballot.exactBaseline.get(region).get(party) ?? 0;
        const shareOf = (party) => baselineOf(party) + ballot.swing(region, party);
        const total = model.parties(region).reduce((sum, party) => sum + shareOf(party), 1);
        const share = (shareOf("labour") + 1) * Math.min(1, 100 / total);
        return [region, share - baselineOf("labour")];
      }),
    );
    model.setAggregateExpanded(false);
    model.setShare(key, "labour", model.getShare(key, "labour") + 1);

    expect(model.validate()).toEqual([]);
    const [swings] = swingsOf(model);
    const isFitted = ({ share, forecast }, region, party) =>
      forecast && share !== ballot.forecast.shares.get(region).get(party);
    expect(
      [...ballot.input].some(([region, cells]) =>
        [...cells].some(([party, cell]) => isFitted(cell, region, party)),
      ),
    ).toBe(true);
    swings.forEach((row, region) => {
      expect(row.get("labour")).toBeCloseTo(labourSwings.get(region), 9);
      row.forEach((swing, party) => {
        const isEdited = party === "labour" || (party === "reform" && region === edited);
        if (!isEdited) expect(swing).toBe(before[0].get(region).get(party));
      });
    });

    const reopened = page.reopen(model.serialize());
    expect(reopened.validate()).toEqual([]);
    expect(winnersOf(reopened.project())).toEqual(winnersOf(model.project()));
    expect(gridOf(reopened)).toEqual(gridOf(model));
  });

  it("forgets the forecast on reset, and when shares alone are loaded", () => {
    const model = page.load();
    model.reset();
    expect(model.serialize()).toBe("");
    expect(winnersOf(model.project())).toEqual(winnersOf(model.baseSeats));

    const reloaded = page.load();
    reloaded.loadSimulationShares(page.forecast);
    expect(winnersOf(reloaded.project())).toEqual(page.oldLink.winners);
  });

  it("ignores a link's swings when they are malformed", () => {
    const { f, ...rest } = decodeLink(page.load().serialize());
    const [first, ...others] = f;
    const row = first.p.map(() => 0);
    const broken = [
      7,
      [],
      [null, ...others],
      [{ ...first, p: ["__proto__", ...first.p.slice(1)] }, ...others],
      [{ ...first, r: null }, ...others],
      [{ ...first, r: row.slice(1) }, ...others],
      [{ ...first, r: { [edited]: "x" } }, ...others],
      [{ ...first, r: { [edited]: [...row.slice(1), "1"] } }, ...others],
      [{ ...first, r: { [edited]: [...row.slice(1), 1e9] } }, ...others],
    ];
    broken.forEach((bad) => {
      const model = page.reopen(encodeLink({ ...rest, f: bad }));
      expect(model.ballots.every((ballot) => ballot.forecast === null)).toBe(true);
      expect(winnersOf(model.project())).toEqual(winnersOf(model.baseSeats));
    });
    // A mark for a scaled share means nothing without a forecast.
    const entry = parliament === "holyrood" ? ["c", edited] : [edited];
    const marked = page.reopen(encodeLink({ ...rest, r: [[...entry, "labour", 50, 2]] }));
    expect(marked.ballots[0].input.size).toBe(0);
  });
});

describe("list seats under the current forecast", () => {
  it("changes a region's list seats only where a party gains", () => {
    const page = openPage("holyrood");
    const held = winnersOf(state.comparisonElectionData.currentSeats.filter(Seat.isList));
    const seats = page.load().project().filter(Seat.isList);
    const count = (winners, party) => winners.filter((winner) => winner === party).length;
    let gains = 0;

    for (const region of new Set(seats.map((seat) => seat.region))) {
      const inRegion = seats.filter((seat) => seat.region === region);
      const after = inRegion.map((seat) => seat.winner);
      const before = inRegion.map((seat) => held[seat.seat]);
      for (const party of new Set(after)) {
        const changed = inRegion.filter((s) => s.winner === party && held[s.seat] !== party);
        expect(changed).toHaveLength(Math.max(0, count(after, party) - count(before, party)));
        gains += changed.length;
      }
    }
    expect(gains).toBeGreaterThan(0);
  });
});

describe("decodeForecastSwings", () => {
  beforeEach(() => {
    openPage("westminster");
  });

  it("reads region and party ids", () => {
    expect(decodeForecastSwings({ constituency: { 17: { 1: -2.5, 15: 1 } } })).toEqual(
      new Map([
        [
          "constituency",
          new Map([
            [
              "london",
              new Map([
                ["labour", -2.5],
                ["others", 1],
              ]),
            ],
          ]),
        ],
      ]),
    );
  });

  it.each([
    ["nothing", undefined],
    ["an unknown region", { constituency: { 999: { 1: 1 } } }],
    ["a swing that is not a number", { constituency: { 17: { 1: null } } }],
  ])("gives null for %s", (_name, raw) => {
    expect(decodeForecastSwings(raw)).toBeNull();
  });

  it("is not used unless every ballot has swings", () => {
    const page = openPage("holyrood");
    const swings = new Map([["constituency", page.swings.get("constituency")]]);

    expect(page.load(swings).serialize()).toBe(page.oldLink.payload);
  });
});

describe("pages without the forecast's rule for large falls (US)", () => {
  it.each([FPTPPredict, SenatePredict])("ignore swings in a file or a link", (Model) => {
    const page = openPage("westminster");
    const { swingRule: _rule, ...config } = parliamentFeatures.westminster.predict;
    const newModel = () => new Model(2028, config);
    const model = newModel();
    model.loadSimulationShares(page.forecast, page.swings);
    const plain = newModel();
    plain.loadSimulationShares(page.forecast);
    expect(model.serialize()).toBe(plain.serialize());

    const linked = newModel();
    linked.deserialize(page.load().serialize());
    expect(linked.ballots[0].forecast).toBeNull();
    expect(winnersOf(linked.project())).toEqual(winnersOf(linked.baseSeats));
  });
});
