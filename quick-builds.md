# Quick builds

- 2026-11-07 13:21 · `master` · 3b1adc2f · chore: add a setup script for new worktrees — setup script for fresh worktrees (re-logged: already pushed, so it stays; the planner branch's tools/ copy supersedes it)
- 2026-11-07 13:33 · `master` · dc2fda3d · chore(quick-build): remove the worktree setup script — removed scripts/setup-worktree.sh; superseded by tools/setup-worktree.sh on the planner branch
- 2026-11-15 18:10 · `master` · c96c11e3 · chore(quick-build): exclude data/ from the published Pages site — Exclude the top-level data/ pipeline from the GitHub Pages site via _config.yml; correct the README/CI claim of no build at deploy
- 2026-11-24 09:21 · `master` · 575de799 · fix(quick-build): fetch and parse the newer Deltapoll PDFs — Deltapoll importer: browser User-Agent (site drops 'compatible' bots), wrapped regional header and 'Weighted Sample' label in newer PDFs
- 2026-11-24 09:50 · `master` · b3fcbc4d · fix(quick-build): keep the uncertainty file in step after console model runs — Console model/poll-import exports dropped --output-file so prediction-uncertainty.json is rewritten with the simulation; mismatched uncertaintyIds had hidden the map's uncertainty tickbox
- 2026-11-30 11:42 · `master` · c60f754b · chore(quick-build): remove the called Alaska seat override — Emptied seat_overrides.json (Alaska 2026 Senate now called, override was a no-op); kept the mechanism, moved Alaska to a test fixture
- 2026-12-23 08:50 · `master` · d659c8bb · chore(quick-build): remove poll helpers with no production callers — Removed three poll helpers with no production callers (bulk_add_poll_rows, Techne _party_percentage_from_line, fetch_holyrood_poll_averages); Holyrood tests now exercise collect_holyrood_poll_shares directly
