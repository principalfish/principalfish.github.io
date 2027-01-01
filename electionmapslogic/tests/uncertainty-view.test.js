import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderUncertaintyBasis, renderUncertaintyHeader } from "../uncertainty-view.js";

function element() {
  return {
    textContent: "",
    children: [],
    appendChild(child) {
      this.children.push(child);
    },
  };
}

const summary = {
  simulations: 10000,
  basis:
    "Nowcast: if an election were held today. 90% ranges and probabilities from 10,000 simulations, conditional on current polls and the model's error assumptions.",
  national: {
    parties: { labour: { s: [200, 300, 400], pl: 0.9, pm: 0.3 } },
    hung: 0.7,
  },
  regions: {},
};

describe("uncertainty lines", () => {
  beforeEach(() => vi.stubGlobal("document", { createElement: element }));

  afterEach(() => vi.unstubAllGlobals());

  it("renders the chances line in the header and the full reading note for the footer", () => {
    const header = element();
    renderUncertaintyHeader(header, summary, () => "Labour");
    expect(header.children.map((child) => child.className)).toEqual(["maps-subtitle-uncertainty"]);
    expect(header.children[0].textContent).toBe(
      "In 10,000 simulations: hung parliament 70% · Labour largest party 90%",
    );
    const footer = element();
    renderUncertaintyBasis(footer, summary);
    // The note carries the nowcast sentence in full; the odds line no longer repeats it.
    expect(footer.children.map((child) => child.className)).toEqual(["maps-map-footer-basis"]);
    expect(footer.children[0].textContent).toBe(summary.basis);
    expect(footer.children[0].id).toBe("mapsUncertaintyBasis");
  });

  it("renders no explanation for elections without uncertainty", () => {
    const header = element();
    renderUncertaintyHeader(header, null, () => "Labour");
    renderUncertaintyBasis(header, null);
    expect(header.children).toEqual([]);
  });

  it("retains the full basis when no outcome odds are available", () => {
    const header = element();
    const noOdds = { basis: summary.basis, national: { parties: {} } };
    renderUncertaintyHeader(header, noOdds, () => "Labour");
    renderUncertaintyBasis(header, noOdds);
    expect(header.children).toHaveLength(1);
    expect(header.children[0].id).toBe("mapsUncertaintyBasis");
    expect(header.children[0].textContent).toBe(summary.basis);
  });

  it("has a footer below the map and a hidden, named seat-range header beside Seats", () => {
    const shell = readFileSync(new URL("../shell.html", import.meta.url), "utf8");
    // The footer follows the map viewport, inside the map stage.
    expect(shell).toMatch(
      /<\/svg>\s*<\/div>\s*<\/div>\s*(<!--[\s\S]*?-->\s*)?<p id="mapsMapFooter" class="maps-map-footer" hidden><\/p>/,
    );
    const header = shell.match(
      /data-sort-key="seats"[^>]*>Seats<\/th>\s*(<th id="mapsVoteTotalsRangeHeader"[^>]*>90% range<\/th>)\s*<th class="comparison-col">±<\/th>/,
    )[1];
    expect(header).toContain('scope="col"');
    // The accessible name says what the range is of, and contains the visible text.
    expect(header).toContain('aria-label="90% range of seats"');
    expect(header).toMatch(/ hidden>/);
    expect(shell).not.toContain('id="mapsUncertaintyBasis"');
  });

  it("has no uncertainty tickbox or map-colour note on either page", () => {
    for (const path of [
      "../shell.html",
      "../../electionmaps/index.html",
      "../../uselectionmaps/index.html",
    ]) {
      const html = readFileSync(new URL(path, import.meta.url), "utf8");
      expect(html).not.toMatch(/ModelledUncertainty|modelled uncertainty|MapColourNote/);
    }
  });
});
