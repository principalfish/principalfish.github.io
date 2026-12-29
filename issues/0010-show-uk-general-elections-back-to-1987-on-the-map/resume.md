# Resume point: read this first

## Where we are
All 7 pieces and the credits page round committed and pushed (e06a0636, 42f2a4ef, 17bdc977,
c4b72f99, 49deec6f, 082cf173, e51b66c7, f1eaa82e). State: review. The builder's tree is clean. The
live database holds the 1992 to 2005 maps and elections and the credit notes, so until the PR
merges, don't run a full export, a Westminster results export or a by-election save from a checkout
without this branch.

## The pending decision (exact)
Self review 01 of the whole branch (at f1eaa82e) is back; Phil picks which findings to fix. Numbered as shown to Phil:
1. medium, docs: `electionmaps/credits.html:112` and `geometry/constituency_sources.py:20` say the 1983 seats were still in use in 1992 except around Milton Keynes; other small changes are left out.
2. low, docs: `data/README.md:22` omits Westminster's `geometry/` and fetch-and-convert scripts.
3. low, defect: `geometry/build_constituency_topojson.py:633` writes over the committed map before `check_built_map` runs.
4. low, test: `geometry/build_constituency_topojson.py:745-756`, the choices in `main()` have no test.
5. low, defect: `fetch_historic_results.py:237` doesn't catch the ValueError of a negative chunk size.
6. low, cleanup: `convert_historic_results.py:541`, say in the docstring why `REGIONS_1992` stays (an independent check); don't point `MAP_FILES` at the 1992 map, which reads its names from the results.
7. low, cleanup, design: `data/export/legacy.py:169`, the "2019 (changed boundaries)" credit comes from a row no importer creates.
Recommended: fix 1 to 6, leave 7. Dropped by the verifier: the four inputs written in place (`convert_historic_results.py:924`), the `.part` file (`build_constituency_topojson.py:136`).
Checks: correctness, security and verifier on claude-opus-5-6; coverage, docs and common-mistakes on claude-sonnet-5-6. Security was clean.

## Next step
Write `reviews/01-2026-12-29.md`, its index line and the `findings.md` section, then hand the chosen fixes to the builder.

## Before the merge
Phil reads the licence pages a script can't open, if still wanted.

## After the merge
Fix the two older display faults separately: the lumped Others row counted as runner-up in a
seat's majority, and no change row for a party that lost all its seats and did not stand.

## Don't
- Add shape files or fetched pages to the repo, or write to the live database.
- Fetch from api.parliament.uk again; the saved folder is complete.
