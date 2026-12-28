// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// jsdom replaces the global URL, which node:fs rejects, so the path comes from __dirname.
const read = (name) => readFileSync(resolve(__dirname, "..", name), "utf8");
const SCRIPT = read("script.js");
const BODY = read("index.html").match(/<body[^>]*>([\s\S]*?)<script/)[1];

const CLUES = [
  "Netflix, Inc. is founded as a DVD-by-mail rental service.",
  "The Basilica of St. Castor in Koblenz (Rhineland-Pfalz) is constructed.",
  "Lepidus, with some 21,000 troops, manages to escape to Sardinia.",
];

const shown = () =>
  [...document.querySelectorAll(".fact-item:not(.hidden)")].map((el) => el.textContent.trim());

async function startGame() {
  const challenges = [{ y: 1997, e: "AD", t: "year", f: CLUES }];
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => challenges })),
  );
  document.body.innerHTML = BODY;
  // A classic script has no exports, so hand back the function the test calls.
  const game = new Function(`${SCRIPT}\nreturn { showHint };`)();
  await vi.waitFor(() => expect(shown()).toHaveLength(1));
  return game;
}

describe("clues", () => {
  let game;
  beforeEach(async () => {
    localStorage.clear();
    game = await startGame();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows a clue in full when it has an abbreviation in it", () => {
    expect(shown()).toEqual([CLUES[0]]);
  });

  it("reveals the next clue in full on a hint", () => {
    game.showHint();
    expect(shown()).toEqual(CLUES.slice(0, 2));
  });
});
