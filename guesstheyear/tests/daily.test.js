// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// jsdom replaces the global URL, which node:fs rejects, so the path comes from __dirname.
const read = (name) => readFileSync(resolve(__dirname, "..", name), "utf8");
const SCRIPT = read("script.js");
const BODY = read("index.html").match(/<body[^>]*>([\s\S]*?)<script/)[1];

const CHALLENGES = [
  { y: 1737, e: "AD", t: "year", f: ["The first day's clue."] },
  { y: 1801, e: "BC", t: "century", f: ["The second day's clue."] },
  { y: 606, e: "AD", t: "year", f: ["The third day's clue."] },
];

const clue = () => document.querySelector(".fact-item")?.textContent.trim();

async function startGame(date) {
  vi.setSystemTime(date);
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => CHALLENGES })),
  );
  document.body.innerHTML = BODY;
  // A classic script has no exports, so hand back the functions the tests call.
  const names = "getDailyChallengeIndex, handleGuess, formatHistoryDate";
  const game = new Function(`${SCRIPT}\nreturn { ${names} };`)();
  await vi.waitFor(() => expect(clue()).toBeTruthy());
  return game;
}

function guess(game, year, era) {
  document.getElementById("guessYear").value = year;
  document.getElementById("guessEra").value = era;
  game.handleGuess();
  return document.querySelector("#feedback-list .feedback-item").textContent;
}

describe("daily game", () => {
  beforeEach(() => {
    localStorage.clear();
    // A zone with clock changes, wherever the tests run.
    vi.stubEnv("TZ", "Europe/London");
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("plays the puzzles in order, one a day", async () => {
    await startGame(new Date(2026, 11, 28, 0, 1));
    expect(clue()).toBe("The first day's clue.");
    await startGame(new Date(2026, 11, 29, 23, 59));
    expect(clue()).toBe("The second day's clue.");
  });

  it("moves on by one every day of the year, and starts again at the end", async () => {
    const { getDailyChallengeIndex } = await startGame(new Date(2026, 11, 28));
    const indexes = Array.from({ length: 366 }, (_, day) =>
      getDailyChallengeIndex(new Date(2026, 11, 28 + day), 365),
    );
    expect(indexes).toEqual([...Array(365).keys(), 0]);
  });

  it("still finds a puzzle when the clock is before the first day", async () => {
    const { getDailyChallengeIndex } = await startGame(new Date(2026, 11, 28));
    expect(getDailyChallengeIndex(new Date(2026, 11, 27), 3)).toBe(2);
    expect(getDailyChallengeIndex(new Date(2026, 11, 25), 3)).toBe(0);
  });

  it.each([
    ["1801", true],
    ["1900", true],
    ["1800", false],
    ["1901", false],
  ])("takes %s BC for the 19th century BC: %s", async (year, isRight) => {
    const game = await startGame(new Date(2026, 11, 29));
    expect(guess(game, year, "BC").includes("Correct")).toBe(isRight);
  });

  it("names the century the answer is in", async () => {
    const { formatHistoryDate } = await startGame(new Date(2026, 11, 29));
    expect(formatHistoryDate(1801, "BC", "century")).toBe("19th Century BC");
  });
});
