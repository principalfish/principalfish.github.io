import { simulatedChances } from "./uncertainty.js";

/** Append the simulated chances line below the map result, in the headline area. */
export function renderUncertaintyHeader(container, summary, labelParty) {
  const chances = simulatedChances(summary, labelParty);
  if (!chances) return;
  const span = document.createElement("span");
  span.className = "maps-subtitle-uncertainty";
  span.textContent = chances;
  container.appendChild(span);
}

/**
 * Append the exported reading note in full, nowcast sentence included: it is the one place the
 * page says the odds are "if an election were held today". It sits in the footer below the map;
 * the totals table names it in aria-describedby by its id.
 */
export function renderUncertaintyBasis(container, summary) {
  if (typeof summary?.basis !== "string" || !summary.basis) return;
  const basis = document.createElement("span");
  basis.id = "mapsUncertaintyBasis";
  basis.className = "maps-map-footer-basis";
  basis.textContent = summary.basis;
  container.appendChild(basis);
}

/**
 * Append the note on reading a party's seats beside its 90% range, hidden while the totals table
 * has no range column. The table names it in aria-describedby by its id while it shows.
 */
export function renderUncertaintySeatsNote(container, summary, hidden) {
  if (!summary) return;
  const note = document.createElement("span");
  note.id = "mapsUncertaintySeatsNote";
  note.className = "maps-map-footer-seats";
  note.textContent =
    "Seats shows who leads now. A party close behind in many seats can have a range that " +
    "stretches much higher.";
  note.hidden = hidden;
  container.appendChild(note);
}

/** Append the beta warning after the other notes, whenever a simulation is shown. */
export function renderUncertaintyBeta(container, summary) {
  if (!summary) return;
  const beta = document.createElement("span");
  beta.className = "maps-map-footer-beta";
  beta.textContent = "Beta: this model is new and may change significantly.";
  container.appendChild(beta);
}
