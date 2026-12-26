# Todo

Ideas and follow-ups not yet planned. When one is picked up, it goes through
`/planner build` (or `/quick-build` if small) and comes off this list.

## Pre-2010 historical Westminster maps

Added 2026-11-08. Nothing planned or started. Its own issue when picked up.

Add published historical Westminster maps before 2010 to the site: 1997, 2001,
2005, and maybe 1983–92.

What it needs:

- New TopoJSON boundaries for 1997. Source and licence not researched yet.
- For 2005, either a hybrid map (England, Wales and NI on 1997 boundaries plus
  Scotland on 2005, 646 seats) or notional results only, on the 2010 map.
- A database import of the maps, seats and elections, which the export then
  publishes.
- `map-modes-shell.json` entries, and colours for defunct parties.
- A bundle rebuild and a check of both pages.
- 1983–92 adds one more boundary set covering three elections.

Reusable work: per-seat 1997/2001/2005-notional results were fetched and audited
into `data/models/westminster/historical-transitions-v1.json`. That fixture was
removed from master in `39610fb9`, but it is still in master's history: read it
with `git show 44dd8336:data/models/westminster/historical-transitions-v1.json`.

## Hover text on the maps

Moved 2026-12-26 from the old `TODO.txt`. Nothing planned or started.

Show text when the pointer is over a seat on the map. Hover is currently
disabled: `electionmapslogic/dom.js` sets the `mouseenter` handler to null. The
engine is shared, so this affects both the UK and US map pages.
