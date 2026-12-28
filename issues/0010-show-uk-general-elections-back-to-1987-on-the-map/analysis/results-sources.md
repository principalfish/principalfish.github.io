# Results sources (checked 2026-12-28)

- **The GitHub repository named in issue 95 is gone.** `ukparliament/uk-general-elections`
  returns 404, including the commit the earlier script pinned. No local copy was found.
- **Harvard Dataverse** (https://doi.org/10.7910/DVN/S83HOA), the dataset behind it.
  Parliament's site links it to CC0. The download is refused to scripts here; it needs a
  person with a browser.
- **Parliament's results site** (https://api.parliament.uk/uk-general-elections) still works,
  with one page per seat: candidates, parties, votes, turnout. Open Parliament Licence. Its
  1987 page lists 650 seats. It has Liberal and SDP separately in 1987. It says a revised
  dataset was hoped for by September 2026. About 3,265 pages for all five elections.
- **Commit `44dd8336`** still has 1997 and 2001 votes for all 659 seats, with small parties
  grouped, and without the real 2005 results outside Scotland.
- Commons Library CBP-8647 refuses scripts too.

## Second look, after Harvard went down (2026-12-28)

Phil: "looks like harards data is down til jan 4 - can you find other sources?"

| Source | 1992, 1997, 2001, 2005 seats | Small parties named | Verdict |
|-|-|-|-|
| Parliament's results pages | 651, 659, 659, 646, no repeats | Yes, every candidate | Best now. The same dataset as Harvard. `robots.txt` allows all. Open Parliament Licence. 2,615 seat pages. |
| Harvard Dataverse | expected complete, not seen | Yes, by its description | Phil reports it is down until 4 January 2027. CC0 confirmed from its DataCite record, which now says it covers 1832 to 2024. |
| [Electoral Calculus](https://www.electoralcalculus.co.uk/flatfile.html), one text file per election | 651, 659, 659, 646 | No: the rest in two columns | Good as an independent check of the main parties. No reuse terms found, so don't publish from it. |
| [Pippa Norris 1992 to 2005](https://www.pippanorris.com/data) | 628, no Northern Ireland | Referendum Party only | No use: the 2005 columns look empty (first row checked), and 1992 is on the 1997 seats. |
| Commons Library CBP-8647 | not seen | not seen | Refuses scripts; opens in a browser. |
| Internet Archive | not seen | not seen | Offline when tried. |
| Parliament's Datasette | from 2010 only | n/a | Offline for maintenance, and starts too late. |

Awkward seats checked on Parliament's pages, all right: Tatton 1997 (Martin Bell, Independent),
North Down 1992 and 1997, Wyre Forest 2001 and 2005 ("Health Concern"), Bethnal Green and Bow
2005 (Respect), Blaenau Gwent 2005, South Staffordshire 2005, both Speaker seats in Glasgow.
Buckingham and North East Milton Keynes 1992 are there. The Referendum Party is "Referendum".
The pages give turnout but no electorate.
