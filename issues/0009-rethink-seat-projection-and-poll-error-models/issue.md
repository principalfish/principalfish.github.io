# Rethink how the Westminster forecast projects seats and models polling error

The Westminster forecast adds each region's poll swing flat to every seat. That works in ordinary elections and fails in collapses: given the actual votes, it misallocates 110 seats for 2024 and 40 for 1997, against 4 to 22 in each of the other eight elections since 1987. A falling party in fact loses more where it was strong.

This change lets a falling party lose partly in proportion to its strength, more so the bigger its fall, while a rising party still gains flat. Each party gets its own swing-type uncertainty, in place of one shared draw centred on flat swing. Regional swing from poll crossbreaks stays, with a correction for crossbreaks understating how much the English regions differ.

It also repairs the poll average: importer faults (YouGov polls have no national row, BMG's national rows fall short of 100, Opinium polls store the SNP and Plaid Cymru as 0, five Ipsos polls hold the wrong regional columns, and More in Common leaves out Restore Britain), a limit on any one pollster's share of the weight, and a faster average as an election approaches.

On the page, the seat totals lead with the map count and always show each party's 90% range beside it. The "Show with modelled uncertainty" tickbox goes. The forecast stays a nowcast: if an election were held today.

The new model has two pass marks. Over ten past elections given the actual votes, it must misallocate fewer seats than today's rule and be no worse on the eight ordinary ones. On the real 2017, 2019 and 2024 campaign polls, its 90% ranges must hold at least as often as today's. Every stored prediction is then regenerated with the new model.

The Holyrood and US forecasts are separate later issues.

## Plan

_2026-12-28 · all 16 pieces done and reviewed · next: the PR text, then a look in a browser_

- [x] **1/13 Backtest harness and frozen baseline** · 50528748
  Score the real model on past elections, and record how today's version does.
- [x] **2/13 One swing rule in one place, no change in results** · 8efd0a6f
  The swing rule is written out in five places; put it in one, with no change in results.
- [x] **3/13 Falling parties lose in proportion to the size of their fall (pass mark 1)** · 17105af6
  A falling party loses more where it was strong, more so the bigger its fall. Must meet the first pass mark.
- [x] **4/13 A swing-type draw for each party** · a5b434d2
  Replace the one shared swing-type draw with one per party, centred on the evidence.
- [x] **5/13 Undo the flattening of regional crossbreaks** · b7232380
  Correct for polls understating how much the English regions differ.
- [x] **11/13 Give each region its area's swing, not a copy of its figure** · 14b773a8 · added 2026-12-27: runs after piece 5, because both deal with regions looking too alike
  Where a pollster reports only a wide area such as the North, give each region the area's swing from its own starting point.
- [x] **6/13 A steadier, faster poll average (pass mark 2)** · 34dde4dd
  Limit any one pollster's share, and speed the average up near an election. Must meet the second pass mark.
- [x] **7/13 Fix the Westminster poll importers, with a repair script** · eaf5392a
  Fix five pollsters' importers (YouGov, BMG, Opinium, Ipsos, More in Common, Survation), and write a script to repair the stored polls.
- [x] **8/13 The page: map count with ranges always shown** · 8832609c, 52eb9dee
  Lead with the map count, always show each party's range, and remove the tickbox.
- [x] **12/13 Rerun the model over a date range from the console** · dac1ddd6 · added 2026-12-27: runs after piece 8; so a rerun does not need the terminal
  A console page with start and end dates, a preview, and a clear warning before anything is overwritten.
- [x] **13/13 Repair two Find Out Now polls and list four polls for removal** · fb72d41e · added 2026-12-27: runs after piece 12; found when checking which wrong polls were left
  Add Restore Britain to two Find Out Now polls, and remove four stored polls that are not standard voting-intention polls. Dry run only.
- [x] **Review fixes (round 1)** · 8f40ffc3, 3a93cc6c
- [x] **9/13 LIVE: repair the stored polls and regenerate every prediction** · 02fa219b
  Repair the stored polls and regenerate every stored prediction. Runs only on a go-ahead.
- [x] **14/14 The poll tracker shows Seats, Votes or Chances, one at a time** · 1628d5b5 · added 2026-12-28 by Phil
- [x] **10/14 Shade the map by how sure each seat is** · bb192df2
  A tickbox to shade each seat by how sure its winner is. Only if wanted.
- [x] **15/15 The Westminster "make your own prediction" page follows the forecast's seat rule** · 76053efc
- [x] **Tracker choices, footer notes and numpy 2.6 types** · fdc0d864, 0ec62902
- [x] **16/16 Fix five faults on the "make your own prediction" page** · 966f4dd6 · added 2026-12-28 by Phil
  The forecast button keeps exact shares, and the England row, the regions button and the over-100 warning now work as they look.
