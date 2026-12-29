# UK election maps

UK election-maps page shell — thin `index.html` (header + shell mount; loads fragments `postcode`/`referendum-info`/`polltracker`), the `electionmaps.js` entry (bundled to `electionmaps.min.js`), and `data/` = UK exported maps/results + `map-modes(-shell).json`. `credits.html` gives the sources, licences and changes for the 1997, 2001 and 2005 elections; the map links to it through `creditsUrl` in the shell.

- [Manifest reference](data/map-modes.md)
- [Shared engine, manifest contract and results schema](../electionmapslogic/README.md)
- [Static export runbook](../data/docs/export.md)
