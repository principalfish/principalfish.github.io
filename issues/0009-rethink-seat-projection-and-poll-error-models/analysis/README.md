# Analysis files

The scratch scripts and research notes behind [overview.md](../overview.md) and
[direction.md](../direction.md). They are a record of how the figures were produced, not
maintained code: no tests, terse style, and several print their tables on import.

## Running them

Run from this folder with the data venv's interpreter, from a checkout of the repository:

    <repo>/data/election_data/bin/python bt7.py

Every script opens the elections database read-only (SQLite `mode=ro`) at the path written
in `ukdata.py` and the scripts that connect directly. None writes to it.

## Data they need (not stored here)

| Data | Used by | How to rebuild |
|-|-|-|
| `oldsite/` | `e2e.py`, `e2e2.py`, `e2e_cov.py`, `hl1.py` | `./fetch_oldsite.sh` (reads the repository's own history) |
| `historical-transitions-v1.json` | `bt4.py` and everything built on it | `git show 44dd8336:data/models/westminster/historical-transitions-v1.json > historical-transitions-v1.json` |
| `hist2/pairs.json` | `bt6.py`, `bt7.py`, `bt8.py`, `bt9.py`, `hl1.py` | `hist2/scripts/build.py`, which downloads Electoral Calculus's flat files for 1983 to 2005; `checks.py` and the `norris_*` and `wiki_*` scripts are the cross-checks |
| `polls2024/polls2024.json` | `e2e3.py` | `polls2024/scripts/01_index.py`, `02_crossbreaks.py`, `03_build.py`, in that order; they fetch the pollsters' published tables |

The rebuild scripts for the last two were written by research subagents and have not been
re-run from a clean folder.

## Scripts

| Script | What it does |
|-|-|
| `ukdata.py` | Read-only loaders shared by the Westminster scripts |
| `bt1.py` to `bt9.py` | Backtests given the actual votes: groupings, rules, ten pairs, size-of-fall rule, nations against regions |
| `cov1.py`, `lam1.py` | Range coverage and swing-type estimates |
| `inc1.py`, `tac1.py`, `tac2.py` | Incumbency and tactical-voting terms that were tested and rejected |
| `xb1.py` to `xb3.py`, `att1.py` to `att3.py` | Poll crossbreaks and how far they flatten regional differences |
| `he1.py`, `now1.py`, `mrp1.py` | Rebuilding the published projections; the MRP benchmark |
| `e2e.py`, `e2e2.py`, `e2e3.py`, `e2e_cov.py`, `exp1.py` | End to end from real campaign polls, and expected error |
| `hl1.py` | Central seat count against the simulated average on past elections |
| `hr1.py` | Holyrood: the rule on three election pairs (held for the Holyrood issue) |
| `us1.py` to `us4.py` | US scoring and backtests (held for the US issue) |

## Notes

| File | What it is |
|-|-|
| `notes/research-uk.md` | Web research on UK seat models and polling error, with sources |
| `notes/research-us.md` | Web research on US forecast models, with sources |
| `notes/old-records-digest.md` | Digest of the earlier issues' records |
| `notes/commit-44dd8336-digest.md` | Digest of the unmerged work in commit `44dd8336` |
| `notes/us-model-map.md` | Map of the US model code |
