# feat: rethink how the Westminster forecast projects seats and models polling error

The Westminster forecast adds each region's poll swing flat to every seat. That works in ordinary elections and fails in collapses: given the actual votes, it misallocates 110 seats for 2024 and 40 for 1997, against 4 to 22 in each of the other eight elections since 1987. A falling party in fact loses more where it was strong.

This change lets a falling party lose partly in proportion to its strength, more so the bigger its fall, while a rising party still gains flat. Each party gets its own swing-type uncertainty, in place of one shared draw centred on flat swing. Regional swing from poll crossbreaks stays, with a correction for crossbreaks understating how much the English regions differ.

It also repairs the poll average: importer faults (YouGov polls have no national row, BMG's national rows fall short of 100, Opinium polls store the SNP and Plaid Cymru as 0, five Ipsos polls hold the wrong regional columns, and More in Common leaves out Restore Britain), a limit on any one pollster's share of the weight, and a faster average as an election approaches.

On the page, the seat totals lead with the map count and always show each party's 90% range beside it. The "Show with modelled uncertainty" tickbox goes. The forecast stays a nowcast: if an election were held today.

The new model has two pass marks. Over ten past elections given the actual votes, it must misallocate fewer seats than today's rule and be no worse on the eight ordinary ones. On the real 2017, 2019 and 2024 campaign polls, its 90% ranges must hold at least as often as today's. Every stored prediction is then regenerated with the new model.

The Holyrood and US forecasts are separate later issues.

Progress: the plan checklist on #92.

Closes #92
