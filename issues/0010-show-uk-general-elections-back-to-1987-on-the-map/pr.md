# feat: Show UK general elections back to 1992 on the map

Adds the general elections of 1992, 1997, 2001 and 2005 to the Westminster map, which used to start at 2010. Each works like the existing ones: a map coloured by winner, votes for every seat and party totals. The seat totals match the published results.

## On the site

- **Three new maps**, because the constituencies were different: 651 seats for 1992, 659 for 1997 and 2001, and 646 for 2005. Each file is about the size of the existing maps.
- **Changes since the last election.** Party totals now compare across a boundary change, so 1997 compares with 1992, 2005 with 2001, and 2010 with 2005. Single seats show changes and gains only where both elections use the same map, so among the new ones only in 2001. 1992 shows no changes.
- **More named parties:** the Referendum Party, UKIP, the Greens, Alliance and any party that won a seat. Other small parties are added together as "Others".
- **Credits.** Every Westminster election from 1992 on has a one-line credit under the map, with a link to a new page, `electionmaps/credits.html`, that lists each map's sources and licences.
- **EU referendum:** it now sits in date order, between the 2015 and 2017 elections. Its ⓘ button is gone, as the credits page has the same links.
- **Shading legend:** it now sits inside the map on both the UK and US pages, so it no longer covers the credit line.

## Where the data comes from

- **Boundaries:** the Office for National Statistics, parlconst.org and the Boundary Commission for Scotland. A new script checks each download against a known hash before building the maps from it. The downloads are not in the repo.
- **Results:** Parliament's election results pages. 94 errors were corrected from other sources: 81 vote figures, 8 candidates' parties and 5 missing candidates.

The 1992 map leaves out small boundary changes made between 1983 and 1992, except around Milton Keynes. The corrections, and the figures still in doubt, are listed in `data/importers/results/westminster/convert_historic_results.py`.

## Before and after merging

- The new maps, elections and credits are already in the live database. **Until this is merged,** don't run a full export or a Westminster results export, or save a by-election in the console, from a checkout without this branch.
- #98 also changes `electionmaps/data/map-modes.json`. Whichever of the two merges second needs to merge `master` first and export again.

## Review

Each piece was reviewed as it was built, then the whole branch once more. That last review found no bugs in what the site shows. Its six chosen fixes are in, along with the legend and ⓘ changes, which came from trying the pages in a browser.

One finding was left alone: the credit for "2019 (changed boundaries)" is stored on a database row that no script creates, so a database built from scratch would not have it.

Worth a look by hand: the 1992 map around Milton Keynes and on the Scottish coast, the party changes shown for 2010, and the credits page.

## Not included

- 1987, which needs the SDP–Liberal Alliance added as a party.
- Any change to the forecast.
- Two display faults, to be fixed separately:
  - A seat's majority is wrong where the combined "Others" have more votes than the real runner-up. This affects 22 seats already on the site and 12 of the new ones.
  - A party that did not stand again is missing from the list of changes.

Closes #95
