# Show real majorities in US races where candidates share a party

Some US House and Senate races show the wrong majority. Candidates of the same party are added together when results are imported, so the site compares party totals instead of the top two candidates.

Example: in the 2026 Idaho Senate race the map shows a majority of 113,427. It should be 163,561, because the votes of two independents were combined. In the 2018 California Senate race, between two Democrats, it shows 0 instead of 925,480.

This affects 73 races from 2018 to 2026. 36 show a wrong figure, and 37 contests between two candidates of one party show 0. The majority and second-place filters are wrong for the same races. No winner is wrong.

The fix keeps each candidate separate in those races. The seat popup will list every candidate with their own share, and the majority will be the gap between the top two. These popups will no longer show the change since the last election.

The New York Times files for 2020, 2022 and 2024 are no longer available to us, so candidate votes for those years come from the Clerk of the House's official statistics, and from Alaska's own count for its 2022 ranked-choice final round. The map's source line will say so.

Work starts after the fix for #100 merges, since both change the same files.

## Plan

_2027-01-01 · 0 of 5 pieces done · now: waiting for #100 to be built and merged_

- [ ] **1/5 Converter keeps the candidates** · not started
  Each candidate stays separate in the races where adding them together changes the top two.
- [ ] **2/5 Importer and export carry them** · not started
  The database holds one row per candidate in those races, and the results files list them.
- [ ] **3/5 Candidate votes in the input files** · not started
  All 73 races get their candidates' votes, from official figures for 2020, 2022 and 2024.
- [ ] **4/5 Popup note** · not started
  "Same-party contest: votes combined" becomes "Same-party contest".
- [ ] **5/5 Re-import and re-export** · not started
  The corrected results reach the database and the site's files, with a test that checks all 73 races.
