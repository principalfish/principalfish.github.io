# UK election maps

UK election-maps page shell — thin `index.html` (header + shell mount; loads fragments `postcode`/`polltracker`), the `electionmaps.js` entry (bundled to `electionmaps.min.js`), and `data/` = UK exported maps/results + `map-modes(-shell).json`. `credits.html` gives the sources and licences for the UK general elections since 1992, the 2016 EU referendum and the Scottish Parliament elections since 2011; the map links to it through `creditsUrl` in the shell.

- [Manifest reference](data/map-modes.md)
- [Shared engine, manifest contract and results schema](../electionmapslogic/README.md)
- [Static export runbook](../data/docs/export.md)
