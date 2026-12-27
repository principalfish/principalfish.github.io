# Rethink how the Westminster forecast projects seats and models polling error

The Westminster forecast adds each region's poll swing flat to every seat. That works in ordinary elections and fails in collapses: given the actual votes, it misallocates 110 seats for 2024 and 40 for 1997, against 4 to 22 in each of the other eight elections since 1987. A falling party in fact loses more where it was strong.

This change lets a falling party lose partly in proportion to its strength, more so the bigger its fall, while a rising party still gains flat. Each party gets its own swing-type uncertainty, in place of one shared draw centred on flat swing. Regional swing from poll crossbreaks stays, with a correction for crossbreaks understating how much the English regions differ.

It also repairs the poll average: importer faults (YouGov polls have no national row, BMG's national rows fall short of 100, Opinium polls store the SNP and Plaid Cymru as 0, five Ipsos polls hold the wrong regional columns, and More in Common leaves out Restore Britain), a limit on any one pollster's share of the weight, and a faster average as an election approaches.

On the page, the seat totals lead with the map count and always show each party's 90% range beside it. The "Show with modelled uncertainty" tickbox goes. The forecast stays a nowcast: if an election were held today.

The new model has two pass marks. Over ten past elections given the actual votes, it must misallocate fewer seats than today's rule and be no worse on the eight ordinary ones. On the real 2017, 2019 and 2024 campaign polls, its 90% ranges must hold at least as often as today's. Every stored prediction is then regenerated with the new model.

The Holyrood and US forecasts are separate later issues.

## Plan

_2026-12-27 · 0 of 10 pieces done · now: piece 1 in progress_

- [ ] **1/10 Backtest harness and frozen baseline** · in progress
  Score the real model on past elections, and record how today's version does.
- [ ] **2/10 One swing rule in one place, no change in results** · not started
  The swing rule is written out in five places; put it in one, with no change in results.
- [ ] **3/10 Falling parties lose in proportion to the size of their fall (pass mark 1)** · not started
  A falling party loses more where it was strong, more so the bigger its fall. Must meet the first pass mark.
- [ ] **4/10 A swing-type draw for each party** · not started
  Replace the one shared swing-type draw with one per party, centred on the evidence.
- [ ] **5/10 Undo the flattening of regional crossbreaks** · not started
  Correct for polls understating how much the English regions differ.
- [ ] **6/10 A steadier, faster poll average (pass mark 2)** · not started
  Limit any one pollster's share, and speed the average up near an election. Must meet the second pass mark.
- [ ] **7/10 Fix the Westminster poll importers, with a repair script** · not started
  Fix five pollsters' importers (YouGov, BMG, Opinium, Ipsos, More in Common), and write a script to repair the stored polls.
- [ ] **8/10 The page: map count with ranges always shown** · not started
  Lead with the map count, always show each party's range, and remove the tickbox.
- [ ] **9/10 LIVE: repair the stored polls and regenerate every prediction** · not started
  Repair the stored polls and regenerate every stored prediction. Runs only on a go-ahead.
- [ ] **10/10 OPTIONAL: shade the map by how sure each seat is** · not started
  A tickbox to shade each seat by how sure its winner is. Only if wanted.
