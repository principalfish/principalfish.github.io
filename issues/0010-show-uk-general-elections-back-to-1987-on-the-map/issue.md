# Show UK general elections back to 1992 on the map

The Westminster list starts at 2010. Add the general elections of 1992, 1997, 2001 and 2005, each working like the existing ones: a map coloured by winner, votes for every seat, and party totals that match the published results.

These elections used older constituencies, so the site needs three new maps: one for 1992, one shared by 1997 and 2001, and one for 2005. Each should be about the same file size as the maps already there. The shapes come from the Office for National Statistics, parlconst.org and the Boundary Commission for Scotland, and the results from Parliament's results site, which is built from Resul Umit's dataset, with about 90 wrong vote figures corrected. All are credited on the site.

Party totals show the change since the election before, and 2010 gains this too, against 2005. Single seats show changes and gains only for 2001, which uses the same map as 1997.

The Referendum Party, and any small party that won a seat, get their own name and colour, as do UKIP, the Greens and Alliance, which the site already names from 2010. Other small parties stay under "Others", and independents and the Speaker under "Other".

1997, 2001 and 2005 are built first, then 1992. Not included: 1987, which needs the SDP–Liberal Alliance adding as a party, and any change to the forecast.

## Plan

_2026-12-30 · 7 of 7 pieces done, review fixes in · PR #99 merged_

- [x] **1/7 Build the 1997 and 2005 maps** · done
  Join the official shapes for Great Britain with Northern Ireland, at the size of the current maps.
- [x] **2/7 Read Parliament's results into election inputs** · done
  Collect the 1992, 1997, 2001 and 2005 results from Parliament's pages and check seat totals against a published source.
- [x] **3/7 Import and export the new maps and elections** · done
  Teach the importers and the export about the older maps, elections and parties.
- [x] **4/7 Compare party totals across a boundary change** · done
  Show party-total changes when the constituencies changed, without false seat gains.
- [x] **5/7 Put 1997, 2001 and 2005 on the site** · done
  Import the data, export the pages and credit the sources.
- [x] **6/7 Build the 1992 map** · done
  Join the older shapes, trim them to the coast and rebuild the three seats around Milton Keynes.
- [x] **7/7 Put 1992 on the site** · done
  Import and export 1992, which also gives 1997 an election to compare with. Add credits for the 2010 to 2024 elections.
- [x] **Review fixes (round 1)** · 7569385c
- [x] **Shorter credits page** · bf231084
