# Election-map manifest reference

Both maps pages use this contract: the [UK manifest](map-modes.json) and the
[US manifest](../../uselectionmaps/data/map-modes.json). Edit their hand-authored
[UK shell](map-modes-shell.json) or
[US shell](../../uselectionmaps/data/map-modes-shell.json), then regenerate the
manifests with the [exporter](../../data/export/export_elections.py). See the
[export runbook](../../data/docs/export.md).

The shells supply page branding, parliament features, map options, party aliases,
and the preferred default election. The exporter assembles election entries,
file paths, party metadata, and region metadata, and transforms the shell inputs
described below. Generated manifests have eight top-level keys:
`defaultElection`, `elections`, `misc`, `parliamentFeatures`, `mapModes`,
`partyKeyAliases`, `files`, and `parties`.

The shared [engine](../../electionmapslogic/app.js) loads the page's
`data/map-modes.json` once during `initPage()`. `initState()` calls
`manifest.init()`, whose private hydration builds runtime lookups and fills
missing optional configuration. These lookups are not serialized JSON fields.

## Files and metadata

Paths in `files` are relative to the page's data directory: `maps/...` on the UK
page resolves under `/electionmaps/data/`, and on the US page under
`/uselectionmaps/data/`.

| Field | Description |
|-|-|
| `files.elections.mapsById` | Map ID (a JSON object key) → TopoJSON path, e.g. `"2": "maps/map-2.topo.json"`. Each map identifies a boundary set. |
| `files.elections.electionsById` | Election ID → results path, e.g. `"current-prediction": "results/prediction-simulation.json"`. |
| `files.meta` | Parliament key → prediction metadata path. The engine reads `latest_poll_snippet` for the "Latest poll used" note below the map (saved predictions) and below the poll-tracker chart. |
| `parties` | Array of party records: numeric `id`, canonical string `key`, display `name`, and hex `colour`. Numeric IDs in result files resolve through this list. |
| `partyKeyAliases` | Alias → canonical party key. String party references are lowercased and stripped of non-alphanumerics for alias lookup; for example, `"reformuk": "reform"`. |
| `mapModes[mapId].regions` | Array of region records with numeric `id` and display `name`, normally generated from the database. Used to resolve region IDs and label filters. |

Hydration derives `manifest.partiesById` (a Map from numeric ID to party record),
`manifest.partiesByKey` (an object from key to record), `manifest.regionsById`
(a Map from numeric ID to normalized region key), and
`manifest.regionsByMapId` (an object from map ID to region records).
`manifest.resolveElectionFiles()` looks up an election's `mapId`, `id`, and
optional `comparisonElectionId` in `files.elections`.

## Page branding: `misc`

| Field | Description |
|-|-|
| `title` | Page brand, currently `"UK Election Maps"` or `"US Elections"`; defaults to `"Election Maps"`. The H1 shows `<brand> · <parliament label>`, and the browser title shows `<election or view> \| <parliament label> \| <brand> \| Principal Fish`. |
| `parliamentTabs` | Ordered array of `{ "parliament": "westminster", "label": "Westminster" }` records. Keys match `elections[].parliament`; labels also supply parliament display names. Without a matching tab label, the engine capitalizes the key's first letter. |

Feature modules are activated from the union of the `features` arrays for
parliaments listed in `parliamentTabs`, limited to modules registered by the page.
Individual parliament configuration then controls the navigation offered for that
parliament. Keep each page's static `<title>` and `<h1>` in `index.html` aligned
with its brand: they are placeholders shown before the manifest loads.

## Election entries: `elections`

The ordered election array supplies the left-hand navigation, with hidden entries
omitted. Core fields are `id`, `name`, `type`, `mapId`, and `parliament`.

| Field | Description |
|-|-|
| `id` | Unique string ID, also used by file mappings, defaults, comparisons, and prediction anchors/baselines. |
| `name` | Election display name. |
| `type` | Election/model category recorded by the exporter; see current values below. Display behavior uses explicit flags and map/parliament configuration. |
| `mapId` | Numeric ID matching `files.elections.mapsById` and `mapModes`. |
| `parliament` | Parliament key. Current UK keys are `westminster` and `holyrood`; current US keys are `us_house`, `us_presidential`, and `us_senate`. These are configured examples, not a fixed schema enum. |
| `comparisonElectionId` | Optional ID of the comparison results. Enables aggregate deltas and, where supported, per-seat comparisons. The exporter chains each election to the previous one of the same type on the same map; US House chains across maps (seats compared by district key), and US Senate compares with the Senate election six years earlier (the same class: 2026 against 2020, 2024 against 2018) when that election is in the list, otherwise it has none. The front end's totals table then compares the Senate's seat and vote changes over matching states only (states up in both elections; off-cycle specials are left out of the changes), while every other election, the US House included, compares against the whole comparison election. A UK general election with no earlier one on its own map compares with the latest earlier one on another map, whatever the list order, and carries `comparisonTotalsOnly`; `2019-general-changed-boundaries` is never picked that way and has no comparison itself. |
| `comparisonTotalsOnly` | Optional; `true` only beside a `comparisonElectionId` on another map, and set by the exporter. The vote-totals table shows party changes, but no seat shows a change or gain, even where a seat name is on both maps: the popup and seat list have none, and the Gains filter and vote-share-change shading are hidden. A region filter compares with that region's seats in the earlier election; any other filter hides the change columns. |
| `sourceNote` | Optional source credit for the results (e.g. NYT/AP), shown under the map. Derived from the election's DB `source_note` and recomputed on every export, so it is dropped when the note is cleared. Current Parliament has no database row and takes the note of the general election it is built from; the EU referendum has none either, and its note is typed in the generated UK manifest, where every export keeps it. Holyrood's forecast takes its parliament's `forecastSourceNote`. Followed by a "Full credits" link when the parliament sets `creditsUrl`. |
| `byElectionSeats` | Optional array of seat names; marks by-election seats, changes the Gains filter's label to “By-elections”, and tags those seats with a BY-ELECTION marker in the seat popup and seat list. |
| `model` | Optional boolean. Marks a prediction election for presentation, prediction metadata, and countdown eligibility. Raw vote counts are suppressed, while vote shares can still be displayed. |
| `referendum` | Optional truthy flag or configuration object. Enables referendum presentation and hides per-seat comparison controls. The object configures the referendum choropleth (below). |
| `multiMember` | Optional boolean for chamber-composition snapshots such as Current Senate. Tallies individual members; hides vote count/share columns and vote/comparison-based map controls. A member with `c: false` (and no party or name) is an uncalled race: it is tallied as uncalled, never for a party or `others`, matches no party filter, and the state is coloured by its called members only: one called plus one uncalled member gives the called member's party (solid, with `w` and no state `c`), while two uncalled members give a neutral state (`c: false`, no `w`). Current Senate's source file is derived from the 2026 Senate results (`importers/results/us/nyt/cli.py current-senate`; see the README's Current Senate snapshot). |
| `upcomingElections` | Optional boolean enabling the next-election-year filter, populated from member data. Current Senate uses it alongside `multiMember`. |

Current category values are:

| Page | `type` values |
|-|-|
| UK | `uk_general`, `holyrood_general`, `model_uns`, `holyrood_uns`, `eu_referendum` |
| US | `us_house`, `us_house_model`, `us_presidential`, `us_presidential_model`, `us_senate`, `us_senate_model` |

The US House and Senate model types (`us_house_model`, `us_senate_model`) are valid but
currently not exported (`EXPORT_US_CHAMBER_FORECASTS` in `data/export/export_elections.py`);
the presidential forecast is. Election order is not set by the shell: the export keeps the
previous manifest's order, except that Westminster's dated elections (the EU referendum
among them) and the `us_house` and `us_senate` result elections are listed newest first
(Senate: `current-senate` directly after the newest) and forecasts lead.

A type label alone does not enable a prediction engine or referendum UI. For
example, the UK forecast carries `"type": "model_uns"` and `"model": true`;
the EU referendum carries this configuration:

```json
{
  "referendum": {
    "highParty": "leave",
    "lowParty": "remain",
    "threshold": 50,
    "metricLabel": "Leave vote share"
  }
}
```

`highParty` and `lowParty` select party shares/colours at the choropleth's ends;
`threshold` anchors its midpoint and `metricLabel` labels the measure. The values
above are also the runtime defaults when the object omits them. Vote-share
visibility additionally depends on the vote-total view: a combined AMS `all`
view has no single share column. Predict mode suppresses raw counts as well.

### Default selection: `defaultElection`

`defaultElection` is an election ID. Its parliament supplies the fallback when
`?parliament=` is absent or names a parliament with no elections on this page.
Within the selected parliament, the engine chooses:

1. An explicitly requested matching `?election=` ID, including a hidden entry.
2. The prediction anchor, if it exists and is visible.
3. The visible `defaultElection`, if it belongs to that parliament.
4. The first visible election in manifest order.
5. The first election, if every entry is hidden.

Thus `defaultElection` is a fallback, rather than an unconditional landing
election. `hiddenElectionIds` removes entries from navigation and automatic
selection while keeping them available to explicit URLs and prediction loading.

## Parliament configuration: `parliamentFeatures`

This object is keyed by parliament. Current enabled features are:

| Parliament | `features` |
|-|-|
| `westminster`, `holyrood` | `predict`, `pollTracker`, `postcode` |
| `us_house`, `us_presidential`, `us_senate` | `predict` |

Configuration under `predict` does not itself enable that feature.

| Field | Description |
|-|-|
| `features` | Array of module names. `predict` and `pollTracker` enable their navigation links; `postcode` activates map-specific postcode lookup. |
| `hiddenElectionIds` | Optional array of election IDs to omit from navigation and automatic selection. No parliament currently sets it. |
| `predictAnchorElectionId` | Current election/forecast anchor, also preferred during automatic selection. “Use current forecast” is available when this entry has `model: true`. |
| `predictBaselineElectionId` | Election whose result files supply the prediction baseline. |
| `nextElectionYear` | Target year used by Predict labels and model construction. For Senate it also selects the export's live special elections. |
| `nextElectionDate` | Optional countdown start-of-election date or timestamp; omitted or `null` disables the countdown. |
| `nextElectionLabel` | Election name displayed in the countdown. |
| `polltrackerDataPath` | Poll-tracker data path relative to the page's data directory. Currently configured for Westminster and Holyrood. Where the file has list vote shares (`lv`, Holyrood's), the tracker's Votes chart has a Constituency / List switch. |
| `polltrackerDefaultParties` | Array of numeric party IDs checked initially in the poll tracker. |
| `uncertaintyDataPath` | Optional path, relative to the page's data directory, of the current model run's uncertainty summary (`pf-uncertainty-v1`, below). Currently configured for Westminster (`results/prediction-uncertainty.json`) and Holyrood (`results/holyrood-prediction-uncertainty.json`). The current model run is the latest-dated one (by the date in its name, e.g. `UNS 2026-10-12`, then by database id; runs whose name has no date are never chosen), so re-running an older date does not replace it. Westminster's export (for Holyrood, the model run) writes that file only when the current run has full regional detail, and removes a stale one otherwise, so a missing file means "no uncertainty data": display falls back to the point projection. |
| `creditsUrl` | Optional URL of the parliament's credits page, relative to the page or from the site root. Adds a "Full credits" link after an election's `sourceNote`; an election without a note shows no link. |
| `forecastSourceNote` | Optional credit line for Holyrood's forecast, which has no database row to hold one. A full export, `--sections holyrood` or `--content forecast` copies it to that entry's `sourceNote`, and drops the `sourceNote` if this is removed. Read for Holyrood only. |
| `seatTrendsAvailable` | Optional flag enabling a seat-popup trends chart; currently configured for US presidential maps. |
| `seatTrendsDataPath` | Trends JSON path used by that chart, relative to the page's data directory. |
| `predict` | Nested prediction-model and input-grid configuration, described below. |

The countdown appears in Predict mode or on an election with `model: true`, never
in the poll tracker, and hides when its date passes. A bare ISO date such as
`"2031-05-01"` means UTC midnight. A timestamp such as
`"2026-11-03T00:00:00-05:00"` selects a precise instant. The displayed date is
formatted in UTC: midnight at a positive offset, such as `+01:00`, displays the
previous day, so use a bare date when that is unsuitable. The text is
`12d 3h 4m 5s · <label> · 3 November 2026`.

### Uncertainty summary: `pf-uncertainty-v1`

The export writes this file for Westminster. The Holyrood model run writes its own,
`results/holyrood-prediction-uncertainty.json`. There a party's seats are constituency and
list together (the Overall tab) and its vote shares are the constituency ballot's; only
constituencies have `u` rows. Each ballot's own ranges stand beside `parties`:
`constituency_seats` and `list_seats` (the Constituency and List tabs) and, in a region,
`list_vote` (with `list_seats`, the region's list popup). The site shows no range in those
places if the run did not store them.

The file at `uncertaintyDataPath` describes the run exported as the model
election (for Westminster, `current-prediction`): the latest-dated model run. Vote shares are percentage
points to 1 dp; probabilities are fractions from 0 to 1 to 3 dp (the site shows whole percentages, with "<1%" and ">99%" at the extremes); seats are
integers, except the mean seats `mean` (2 dp). Each block's whole seats `m` are its
parties' `mean` rounded by largest remainder (floor each mean, then one more
seat to each of the largest fractional parts until the block's seat total is
reached; equal fractions go to the larger mean, then by party name), so they
add up to the block's seat total: 650 nationally for Westminster, 129 for
Holyrood, and the region's seat count in a region. On the model election the site shows the seat ranges `s` (lowest and highest), `pm`,
`pl` and `hung`; its seat numbers are always the map count from the result file, so `mean`
and `m` are not shown, and neither is `v`. Parties and regions are keyed by numeric ID strings, as in `parties`
and `mapModes[mapId].regions`.

| Field | Description |
|-|-|
| `schema` | `"pf-uncertainty-v1"`. |
| `as_of_date`, `election_name` | The model run, e.g. `"2026-10-12"`, `"UNS 2026-10-12"`. |
| `simulations`, `interval` | Simulation count and interval level (`0.9`: ranges run from the 5th to the 95th percentile). |
| `basis` | One-line reading guide to show with the figures, e.g. "Nowcast: if an election were held today. 90% ranges and probabilities from 10,000 simulations, conditional on current polls and the model's error assumptions." |
| `national.parties[id]` | `v: [lo, hi]` vote-share range; `s: [lo, median, hi]` seats; `mean` mean seats over the simulations; `m` whole seats (above); `pm` P(majority); `pl` P(largest party, ties split); `hist: {start, counts}` seat histogram, `counts[i]` simulations with `start + i` seats (counts sum to `simulations`). |
| `national.hung` | P(no party reaches a majority). |
| `national.constituency_seats[id]`, `national.list_seats[id]` | Holyrood only, when stored: `[lo, median, hi]` seats of that kind, for every party. The two ranges do not add up to `s`. |
| `regions[id].parties[id]` | `v`, `s`, `mean` and `m` as nationally, plus `pm` (more than half the region's seats) and `pl` when the run stored them. Parties whose range stays below 0.5 points and that never win a seat there are omitted (their mean there is 0, so `m` still adds up). |
| `regions[id].hung` | P(no party holds more than half the region's seats), when stored. |
| `regions[id].constituency_seats[id]`, `.list_seats[id]`, `.list_vote[id]` | Holyrood only, when stored: the first two as nationally, and the `[lo, hi]` list vote-share range. Every party is here, including those omitted from the region's `parties`. |

The model election's result file (`pf-results-v4`) carries the matching
per-seat ranges: a seat may have `u: [[partyId, lo, hi, win], ...]`, one row
per `p` party in `p` order, with the share range in points and the win
probability as a fraction. A `p` party with no row never won the seat in any
simulation and its range stays below 0.5 points, so none was stored; a seat
without `u` has no stored ranges at all.

When every seat on the map carries its winner's `win`, the map of the model election
offers a "Shade by certainty" box, unticked on each page load. List seats are not on the
map, so they count neither here nor in the legend. Ticked, each seat's
winner colour is mixed with white in four steps by that chance (0.9 or more is
the full colour, then 0.75, 0.6 and below), with a legend. Filters, zoom and the
selected seat are kept. A choropleth hides the box and is not shaded.

### Forecast swings: `swings`

A forecast's result file may have a top-level `swings`: the swing of every party in every
region, on each ballot, that the forecast used. "Use current forecast" on the prediction page
gives exactly the forecast's seats with it. The final shares are not enough, because clamping
at 0 and scaling to 100% have moved them.

```json
"swings": { "constituency": { "68": { "8": -2.25, "15": 0.4 } }, "list": { "68": { "8": -1.5 } } }
```

It goes ballot → region ID → party ID → percentage points, unrounded. `list` is Holyrood's
only: with no list polls it repeats the constituency swings. "Others" (`15`) is included, and
a region's swings need not add up to 0. If the file does not name party `7`
("Other"), the page counts its votes as Others, as the Westminster model does.

Holyrood's model run always writes it. Westminster's export takes it from the run's stored
regional detail and leaves it out when there is none. Without it, or if it names an unknown
region, the page works the swings back from the final shares, which can give a few seats
wrongly. It is used only where `predict` has a `swingRule`.

The grid shows the forecast's final shares either way. Changing a cell replaces that party's
swing in that region alone. A shared link carries the swings too (`f` in its payload, to six
decimals), with only the changed cells beside them; links made before that hold shares and
open as they always did.

### Nested `predict` options

| Field | Description |
|-|-|
| `model` | Engine selector: `fptp` for first-past-the-post seats that follow their region's swing, `ams` for constituency swing plus D'Hondt list allocation (each party keeps the numbered list seats it already held, so only gains show as changes), or `senate` for seats-up projections and full-chamber composition. |
| `title` | Input-grid heading; defaults to `"User Input"`. |
| `swingRule` | Optional, `fptp` and `ams`. How a party's fall in a region is shared out between its seats. Up to `proportionalFallStart` (the fraction of its regional baseline share it loses) every seat loses the same points; from `proportionalFallFull` every seat loses the same fraction of its share; between the two, a straight-line mix. Omitted or `null` means uniform swing: every seat moves by the same points, whatever the fall. On `ams` it applies to both ballots, each against its own regional baseline; the list ballot is counted by region, so falls there come out uniform. Westminster and Holyrood set it to match their forecasts: its two values must equal `proportional_fall_start` and `proportional_fall_full` in the parliament's `data/models/<parliament>/uncertainty_config.json` (a test checks this). |
| `modelledPartyKeys` | Canonical party keys whose baseline shares and swings the engine models. A loaded forecast with [`swings`](#forecast-swings-swings) moves every party it names. |
| `aggregate` | Optional synthetic aggregate row: `key`, display `label`, and `excludeRegions` (normalized region keys). Westminster's England row excludes Scotland, Wales, and Northern Ireland; US models use a national row. Omitted or `null` means no aggregate row. |
| `gridSections` | Ordered grid layout. Each section has `id` and ordered `columnKeys`. `containsAggregate` includes the aggregate and its expandable member rows; `extraRegionKeys` and `regionKeys` append explicit region rows in order. `blankRegionHeader` hides the “Region” heading. |
| `virtualColumns` | Virtual column key → region-to-party mapping. Westminster's `nat` maps `scotland` to `snp` and `wales` to `plaidcymru`; regions without a mapping have a blank cell. |
| `virtualColumnMeta` | Virtual column key → optional `title` tooltip and `swatchClass` CSS class. |
| `regionLabelOverrides` | Normalized region key → shorter label for the prediction grid only. |
| `tabs` | Ordered `{ "key": "constituency", "label": "Constituency" }` records. AMS uses `constituency`/`list` input tabs; Senate uses `seatsup`/`chamber` output tabs. The first tab is initially active; on AMS a shared link reopens the tab it was shared from. |
| `chamberElectionId` | Senate-only election ID for the full-chamber snapshot, currently `current-senate`. Carried-over members are merged with projected seats-up winners. It also decides where the left bar puts the Predict and Poll tracker links: after this election when it directly follows the predict anchor in the list, otherwise right after the anchor. |

## Map configuration: `mapModes`

Keyed by map ID strings, such as `"2"` or `"23"`. Most options are optional;
the current shells show which each map uses.

| Field | Description |
|-|-|
| `name` | Descriptive map name, e.g. `westminster-2024` or `us-senate-2024`. |
| `regions` | Region records described above, normally generated during export. |
| `voteTotalsViews` | Ordered `{ "id": "all", "label": "Overall" }` records defining vote-total tabs. Hydration supplies `[{ "id": "all", "label": "All" }]` when missing or empty. Holyrood configures `all`, `constituency`, and `list`. |
| `hiddenVoteTotalsParties` | Optional party-key array to omit from the vote totals table, e.g. `alba` on Holyrood's 2026 map. |
| `listSeatPattern` | Optional case-insensitive regex string identifying AMS list seats. Holyrood uses `"\\bList\\s+\\d+$"` in JSON; this is also the runtime fallback, including for invalid patterns. |
| `postcode` | Optional postcode lookup configuration, described below. A map without it has no postcode search. |
| `projection` | `albersUsa` selects D3's US projection; otherwise the renderer uses Mercator. |
| `tally` | `electoralVotes` weights presidential winner totals by electoral votes and labels the tally column “EV”; otherwise winners are tallied as seats (or members for a composition snapshot). |
| `neutralFill` | Fill colour for topology areas with no active result, used for uncontested Senate states (falls back to the `others` party colour). Also the fill and list swatch of an uncalled seat with no leading party (no votes, or a tied lead), where it falls back to light grey `#d1d5db`. |
| `hideMajority` | Suppresses the subtitle's majority summary for single-winner elections; multi-member chamber summaries are handled separately. |
| `senateClassNextElection` | Generated class → next-election-year object. Sets each chamber member's next-up year from their class for cycle filtering and popups. Each year is the first on the class's cycle that is no earlier than the export year or `parliamentFeatures.us_senate.nextElectionYear`, whichever is later, so a class that has just voted rolls on to its next term. |
| `senateSpecialElections` | Array of `{ seat, class, year, baselineElectionId }` records for live off-cycle races. Overrides the named member's cycle and provides the baseline for Senate prediction. |
| `senateBaselineOverrides` | Array of `{ seat, class, baselineElectionId }` records for seats of the regular class that swing from a different election than the rest of the class. Applies only while `class` is the class being contested (a state's seats of other classes are untouched). Senate Predict replaces the named seats of its baseline with their rows from that election; the member of that class up next also shows that election's year as the year last contested. Does not change any member's next-up year. |

`postcode` has `endpoint` (the URL prefix to which the encoded postcode is
appended) and `resultProperty` (the constituency field under the response's
`result`). Optional `seatRenames` maps API names to the map's seat names;
`boundaryWarning: true` enables the page's boundary-warning control. Lookup also
requires the page's `postcode` feature module. The US maps retain
`postcodeSupported: false`, but the current engine does not read this field;
availability is determined by the feature and `postcode` configuration.

An additional supported option, absent from current map configurations, is
`seatComparison: false`. It hides per-seat vote-share-change and Gains controls
outside Predict mode; aggregate vote-total deltas still depend on comparison
data. Referendums and elections with `comparisonTotalsOnly` suppress per-seat
comparisons regardless of this option.

### Shell inputs transformed during export

These are configuration inputs, rather than keys to add to a generated manifest:

| Shell field | Exported result |
|-|-|
| `mapModes[mapId].regionNameOverride` | Database region name → display name overrides for generated `regions`. The override object is removed. Existing explicit shell `regions` are retained for compatibility. |
| `mapModes[mapId].senateClassCycle` | Durable `{ "base": { "1": 2018, "2": 2020, "3": 2022 }, "period": 6 }` cycle becomes `senateClassNextElection`, resolved as above. The cycle input is removed. |
| `mapModes[mapId].senateSpecialElections` | Only valid records for `parliamentFeatures.us_senate.nextElectionYear` survive. A target year earlier than the export year produces no live specials. Each record needs integer `class`/`year` and non-blank `seat`/`baselineElectionId`. |
| `mapModes[mapId].senateBaselineOverrides` | Valid records pass through, with no year test: each needs a non-blank string `seat` and `baselineElectionId` and an integer `class` of 1 to 3, and a later record for an already-named (seat, class) is dropped. Malformed records are dropped; extra fields are kept. A non-list value yields an empty list. |

The generated Senate manifest currently has next-up years `1: 2030`, `2: 2032`,
and `3: 2028`. No specials are live (the 2026 Florida and Ohio specials were held),
and Florida and Ohio are overridden to `2026-us-senate`: their Class 3 seats were
filled at those specials, so 2028 swings from that result while the rest of Class 3
swings from `2022-us-senate`. Regeneration resolves this time-dependent
configuration afresh; edit the shell's durable inputs rather than the generated
years.
