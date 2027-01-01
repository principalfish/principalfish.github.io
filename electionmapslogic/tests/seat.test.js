import { readFileSync } from "node:fs";
import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { ElectionData, Seat, state, manifest } from "../state.js";

describe("Seat.voteSharePct", () => {
  it("calculates share against the explicit turnout when present", () => {
    const seat = { turnout: 1000, votes: { labour: 400, conservative: 300 } };
    expect(Seat.voteSharePct(seat, "labour")).toBe(40);
  });

  it("falls back to summing votes when turnout is missing", () => {
    const seat = { votes: { labour: 100, conservative: 100 } };
    expect(Seat.voteSharePct(seat, "labour")).toBe(50);
  });

  it("falls back to summing votes when turnout is zero", () => {
    const seat = { turnout: 0, votes: { labour: 100, conservative: 100 } };
    expect(Seat.voteSharePct(seat, "labour")).toBe(50);
  });

  it("returns 0 when total votes are zero", () => {
    expect(Seat.voteSharePct({ votes: {} }, "labour")).toBe(0);
  });

  it("returns 0 for a party with no recorded votes", () => {
    const seat = { votes: { conservative: 100 } };
    expect(Seat.voteSharePct(seat, "labour")).toBe(0);
  });

  it("handles a missing votes object", () => {
    expect(Seat.voteSharePct({}, "labour")).toBe(0);
  });

  it("handles null/undefined seat input", () => {
    expect(Seat.voteSharePct(null, "labour")).toBe(0);
    expect(Seat.voteSharePct(undefined, "labour")).toBe(0);
  });
});

describe("Seat constructor", () => {
  // resolvePartyRef reads aliases from the manifest; supply the fixture the alias test needs.
  beforeEach(() => {
    manifest.init({
      partyKeyAliases: { uup: "uu", reformuk: "reform", liberaldemocrats: "libdems" },
    });
  });
  afterEach(() => {
    manifest.init({ partyKeyAliases: {} });
  });

  it("computes turnout as the sum of votes and applies defaults", () => {
    const seat = new Seat({
      seat: "A",
      region: "london",
      winner: "labour",
      votes: { labour: 600, conservative: 400 },
    });
    expect(seat.turnout).toBe(1000);
    expect(seat.seat).toBe("A");
    expect(seat.region).toBe("london");
  });

  it("drops zero and negative vote entries", () => {
    const seat = new Seat({
      seat: "A",
      region: "r",
      winner: "labour",
      votes: { labour: 100, green: 0, reform: -5 },
    });
    expect(seat.votes).toEqual({ labour: 100 });
    expect(seat.turnout).toBe(100);
  });

  it("falls back to placeholder seat/region/winner when omitted", () => {
    const seat = new Seat({});
    expect(seat.seat).toBe("Unknown seat");
    expect(seat.region).toBe("unknown");
    expect(seat.winner).toBe("others");
  });

  it("folds non-canonical string winner keys onto their canonical alias", () => {
    // resolvePartyRef applies PARTY_KEY_ALIASES to string refs after alnum-normalising.
    expect(new Seat({ winner: "uup", votes: { uu: 1 } }).winner).toBe("uu");
    expect(new Seat({ winner: "Reform UK", votes: { reform: 1 } }).winner).toBe("reform");
    expect(new Seat({ winner: "Liberal Democrats", votes: { libdems: 1 } }).winner).toBe("libdems");
  });
});

describe("Seat.fromRaw", () => {
  it("decodes a compact pf-results-v4 seat with string refs", () => {
    const seat = Seat.fromRaw({
      n: "Glasgow",
      r: "glasgow",
      w: "snp",
      p: [
        ["snp", 600],
        ["labour", 400],
      ],
    });
    expect(seat.seat).toBe("Glasgow");
    expect(seat.region).toBe("glasgow");
    expect(seat.winner).toBe("snp");
    expect(seat.turnout).toBe(1000);
  });

  it("drops non-positive vote pairs and malformed entries", () => {
    const seat = Seat.fromRaw({
      n: "A",
      r: "r",
      w: "labour",
      p: [["labour", 100], ["green", 0], ["bad"]],
    });
    expect(seat.votes).toEqual({ labour: 100 });
  });
});

describe("Seat.isList", () => {
  it("matches regional list seat names", () => {
    expect(Seat.isList({ seat: "Glasgow List 1" })).toBe(true);
    expect(Seat.isList({ seat: "Highlands and Islands List 7" })).toBe(true);
  });

  it("rejects constituency seat names and missing input", () => {
    expect(Seat.isList({ seat: "Glasgow Pollok" })).toBe(false);
    expect(Seat.isList({ seat: "Listowel" })).toBe(false);
    expect(Seat.isList({})).toBe(false);
  });
});

describe("Seat.isList (configurable per-map pattern)", () => {
  afterEach(() => {
    state.mapConfig = null;
  });

  it('uses the default "<region> List <n>" convention when no pattern is configured', () => {
    state.mapConfig = null;
    expect(Seat.isList({ seat: "Glasgow List 1" })).toBe(true);
    expect(Seat.isList({ seat: "Glasgow Pollok" })).toBe(false);
  });

  it("honours a per-map listSeatPattern override", () => {
    state.mapConfig = { listSeatPattern: "^Region:" };
    expect(Seat.isList({ seat: "Region: North 1" })).toBe(true);
    // The default "List N" convention no longer matches once a chamber overrides the pattern.
    expect(Seat.isList({ seat: "Glasgow List 1" })).toBe(false);
  });

  it("falls back to the default when the configured pattern is malformed", () => {
    state.mapConfig = { listSeatPattern: "[" };
    expect(Seat.isList({ seat: "Glasgow List 1" })).toBe(true);
  });
});

describe("Seat.majorityStats", () => {
  it("returns the winning margin as a percentage of turnout and raw votes", () => {
    const seat = new Seat({
      seat: "A",
      region: "r",
      winner: "labour",
      votes: { labour: 600, conservative: 400 },
    });
    const { pct, raw } = seat.majorityStats();
    expect(raw).toBe(200);
    expect(pct).toBe(20);
  });

  it("returns zeroes when fewer than two parties have votes", () => {
    const seat = new Seat({ seat: "A", region: "r", winner: "labour", votes: { labour: 500 } });
    expect(seat.majorityStats()).toEqual({ pct: 0, raw: 0 });
  });
});

describe("Seat.gainFromParty", () => {
  const seat = new Seat({
    seat: "A",
    region: "r",
    winner: "labour",
    votes: { labour: 600, conservative: 400 },
  });

  it("returns the previous winner when the seat changed hands", () => {
    expect(seat.gainFromParty("conservative")).toBe("conservative");
  });

  it("returns null when the seat held or there is no comparison", () => {
    expect(seat.gainFromParty("labour")).toBe(null);
    expect(seat.gainFromParty(null)).toBe(null);
  });
});

describe("Seat.isByElectionSeat", () => {
  const seat = new Seat({
    seat: "A",
    region: "r",
    winner: "labour",
    votes: { labour: 600, conservative: 400 },
  });

  it("returns true when the seat is in the by-election set", () => {
    expect(Seat.isByElectionSeat(seat, new Set(["A", "B"]))).toBe(true);
  });

  it("returns false when the seat is not in the set or the election has no by-elections", () => {
    expect(Seat.isByElectionSeat(seat, new Set(["B"]))).toBe(false);
    expect(Seat.isByElectionSeat(seat, null)).toBe(false);
  });
});

describe("the real runner-up, where Others is several candidates (m and ru)", () => {
  const useManifest = (page) =>
    manifest.init(
      JSON.parse(
        readFileSync(new URL(`../../${page}/data/map-modes.json`, import.meta.url), "utf8"),
      ),
    );
  beforeEach(() => useManifest("electionmaps"));
  afterEach(() => manifest.init({ parties: [], partyKeyAliases: {} }));

  // 2024 results. Party ids: 1 Labour, 2 Reform, 4 Conservative, 5 Lib Dem, 6 Green, 15 Others.
  const sloughVotes = {
    n: "Slough",
    r: 13,
    w: 1,
    p: [
      [1, 14666, "Tan Dhesi"],
      [15, 13468, "Other"],
      [4, 7457, "Moni Kaur Nanda"],
      [2, 3352, "Robin Jackson"],
      [5, 2060, "Chelsea Whyte"],
      [6, 1873, "Julian Edmonds"],
    ],
  };
  const slough = { ...sloughVotes, m: 3647, ru: 15 };
  const lutonNorth = {
    n: "Luton North",
    r: 19,
    w: 1,
    p: [
      [1, 14677, "Sarah Owen"],
      [15, 8405, "Other"],
      [4, 7167, "Jilleane Brown"],
      [2, 4666, "James Fletcher"],
      [6, 1940, "Ejel Khan"],
      [5, 1890, "Sean Prendergast"],
    ],
    m: 7510,
    ru: 4,
  };
  const SLOUGH_TURNOUT = 42876;
  // The seat as the page holds it: parsed, then cloned into the working copy.
  const load = (raw) => new ElectionData({ seats: [raw] }).currentSeats[0];
  const passes = (seat, filter) =>
    Seat.matchesPrimaryFilters(
      seat,
      null,
      {
        party: "all",
        region: "all",
        secondParty: "all",
        majorityMin: 0,
        majorityMax: 100,
        gainsOnly: false,
        upcoming: "all",
        ...filter,
      },
      null,
    );

  it("Slough's majority is 3,647, not its lead of 1,198 over all the Others", () => {
    const { pct, raw } = Seat.fromRaw(slough).majorityStats();
    expect(raw).toBe(3647);
    expect(pct).toBeCloseTo((3647 / SLOUGH_TURNOUT) * 100, 6);
  });

  it("the majority and the runner-up's party survive the clone into the working copy", () => {
    expect(load(slough).runnerUp).toEqual({ party: "others", majority: 3647 });
    expect(load(lutonNorth).runnerUp).toEqual({ party: "conservative", majority: 7510 });
    expect(load(slough).majorityStats().raw).toBe(3647);
  });

  it("the second-place filter finds the real runner-up's party", () => {
    expect(passes(load(lutonNorth), { secondParty: "conservative" })).toBe(true);
    expect(passes(load(lutonNorth), { secondParty: "others" })).toBe(false);
    expect(passes(load(slough), { secondParty: "others" })).toBe(true);
    expect(passes(load(slough), { secondParty: "conservative" })).toBe(false);
  });

  it("the majority filter uses the real share", () => {
    // 8.51%, against 2.79% over all the Others.
    expect(passes(load(slough), { majorityMin: 8 })).toBe(true);
    expect(passes(load(slough), { majorityMax: 5 })).toBe(false);
  });

  it("notes the runner-up's party, or their votes when they are one of the Others", () => {
    expect(load(lutonNorth).statusNotes().runnerUpNote).toBe(
      "Others is several candidates. Runner-up: Conservative",
    );
    expect(load(slough).statusNotes().runnerUpNote).toBe(
      "Others is several candidates. Runner-up had 11,019 votes",
    );
  });

  it("one key without the other is ignored", () => {
    expect(load({ ...sloughVotes, m: 3647 }).runnerUp).toBeNull();
    expect(load({ ...sloughVotes, ru: 4 }).runnerUp).toBeNull();
  });

  it("a UK seat without the keys keeps the figures its votes give", () => {
    const seat = load(sloughVotes);
    expect(seat.runnerUp).toBeNull();
    expect(seat.majorityStats().raw).toBe(1198);
    expect(seat.majorityStats().pct).toBeCloseTo((1198 / SLOUGH_TURNOUT) * 100, 6);
    expect(passes(seat, { secondParty: "others" })).toBe(true);
    expect(seat.statusNotes().runnerUpNote).toBe("");
  });

  it("a US seat without the keys keeps the figures its votes give", () => {
    useManifest("uselectionmaps");
    const partyId = (key) => manifest.parties.find((party) => party.key === key).id;
    const seat = load({
      n: "Utah",
      r: "mountain",
      w: partyId("republican"),
      p: [
        [partyId("republican"), 500],
        [15, 300],
        [partyId("democrat"), 200],
      ],
    });
    expect(seat.runnerUp).toBeNull();
    expect(seat.majorityStats()).toEqual({ pct: 20, raw: 200 });
    expect(passes(seat, { secondParty: "others" })).toBe(true);
    expect(passes(seat, { secondParty: "democrat" })).toBe(false);
    expect(seat.statusNotes().runnerUpNote).toBe("");
  });
});
