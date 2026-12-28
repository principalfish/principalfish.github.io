# Findings: show-uk-general-elections-back-to-1987-on-the-map

## piece 1 · 2026-12-28 · Build the 1997 and 2005 maps

| Phase | Check | Severity | Kind | Verdict | Outcome | Where | Finding |
|-|-|-|-|-|-|-|-|
| round | coverage | medium | test | verified | fixed | `data/tests/test_build_constituency_topojson.py:77` | NI seat names compared only as sets, so swapped names passed |
| round | correctness | low | defect | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:149` | "South Holland and The Deepings" spelled differently on the 2005 map |
| round | correctness | low | docs | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:56` | Comments said islands over a minimum size are always drawn; a 2.1 km² one is not |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:321` | No test ran `build_map` past the hash refusal |
| round | coverage | low | test | verified | fixed | `data/importers/results/westminster/geometry/build_constituency_topojson.py:101` | Reuse of an already-downloaded file untested |
| round | coverage | - | test | dropped | - | `data/importers/results/westminster/geometry/build_constituency_topojson.py:345` | `main` untested — dropped: thin argument handling around tested functions |
| round | coverage | - | test | dropped | - | `data/tests/test_build_constituency_topojson.py:264` | Islands test skips in CI — dropped: follows the existing US House test pattern |
| round | security | - | defect | dropped | - | `data/importers/results/westminster/geometry/build_constituency_topojson.py:108` | No size cap, and only the final redirect checked — dropped: not raised as a finding; fixed https URLs and hash check |
| round | other | low | test | noticed | open | `.github/workflows/ci.yml` | The Python CI job installs neither mapshaper nor GDAL, so tests needing them skip |
| re-check | coverage | low | test | verified | open | `data/tests/test_build_constituency_topojson.py:430` | Swapping two entries of `NI_SEAT_NAMES` passes every test until the maps are rebuilt |
| re-check | coverage | low | test | verified | open | `data/importers/results/westminster/geometry/build_constituency_topojson.py:335` | Removing the NI file's hash check from `build_map` fails no test |
| re-check | coverage | low | test | verified | open | `data/importers/results/westminster/geometry/build_constituency_topojson.py:346` | Removing the `check_built_map` call from `build_map` fails no test |
| re-check | coverage | - | test | dropped | - | `.github/workflows/ci.yml:38` | End-to-end test skips in CI — dropped: outside this change, skip is deliberate |
