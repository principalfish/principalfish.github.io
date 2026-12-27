# Rethink how the Westminster forecast projects seats and models polling error

The Westminster forecast adds each region's poll swing flat to every seat. That works in ordinary elections and fails in collapses: given the actual votes, it misallocates 110 seats for 2024 and 40 for 1997, against 4 to 22 in each of the other eight elections since 1987. A falling party in fact loses more where it was strong.

This change lets a falling party lose partly in proportion to its strength, more so the bigger its fall, while a rising party still gains flat. Each party gets its own swing-type uncertainty, in place of one shared draw centred on flat swing. Regional swing from poll crossbreaks stays, with a correction for crossbreaks understating how much the English regions differ.

It also repairs the poll average: importer faults (YouGov polls have no national row, BMG's national rows fall short of 100, Opinium polls store the SNP and Plaid Cymru as 0, five Ipsos polls hold the wrong regional columns, and More in Common leaves out Restore Britain), a limit on any one pollster's share of the weight, and a faster average as an election approaches.

On the page, the seat totals lead with the map count and always show each party's 90% range beside it. The "Show with modelled uncertainty" tickbox goes. The forecast stays a nowcast: if an election were held today.

The new model has two pass marks. Over ten past elections given the actual votes, it must misallocate fewer seats than today's rule and be no worse on the eight ordinary ones. On the real 2017, 2019 and 2024 campaign polls, its 90% ranges must hold at least as often as today's. Every stored prediction is then regenerated with the new model.

The Holyrood and US forecasts are separate later issues.

## Plan

_2026-12-27 · 6 of 11 pieces done · now: piece 6 in progress_

- [x] **1/11 Backtest harness and frozen baseline** · 50528748
  Score the real model on past elections, and record how today's version does.
- [x] **2/11 One swing rule in one place, no change in results** · 8efd0a6f
  The swing rule is written out in five places; put it in one, with no change in results.
- [x] **3/11 Falling parties lose in proportion to the size of their fall (pass mark 1)** · 17105af6
  A falling party loses more where it was strong, more so the bigger its fall. Must meet the first pass mark.
- [x] **4/11 A swing-type draw for each party** · a5b434d2
  Replace the one shared swing-type draw with one per party, centred on the evidence.
- [x] **5/11 Undo the flattening of regional crossbreaks** · b7232380
  Correct for polls understating how much the English regions differ.
- [x] **11/11 Give each region its area's swing, not a copy of its figure** · 14b773a8 · added 2026-12-27: runs after piece 5, because both deal with regions looking too alike
  Where a pollster reports only a wide area such as the North, give each region the area's swing from its own starting point.
- [ ] **6/11 A steadier, faster poll average (pass mark 2)** · in progress
  Limit any one pollster's share, and speed the average up near an election. Must meet the second pass mark.
- [ ] **7/11 Fix the Westminster poll importers, with a repair script** · not started
  Fix five pollsters' importers (YouGov, BMG, Opinium, Ipsos, More in Common), and write a script to repair the stored polls, including five Survation ones with missing regions.
- [ ] **8/11 The page: map count with ranges always shown** · not started
  Lead with the map count, always show each party's range, and remove the tickbox.
- [ ] **9/11 LIVE: repair the stored polls and regenerate every prediction** · not started
  Repair the stored polls and regenerate every stored prediction. Runs only on a go-ahead.
- [ ] **10/11 OPTIONAL: shade the map by how sure each seat is** · not started
  A tickbox to shade each seat by how sure its winner is. Only if wanted.
