"""Turn Parliament's saved results pages into the 1992 to 2005 election inputs.

Reads the pages ``fetch_historic_results.py`` saved, never the network, and writes
``inputs/westminster/<year>election.json`` in the shape of the later elections' files::

    {seat: {"partyInfo": {party key: {"total": votes, "name": candidate}},
            "seatInfo": {"electorate": null, "majority": votes, "region": key,
                         "current": winner's party key}}}

- **Parties.** The parties in ``NAMED_PARTIES`` keep their votes wherever they stood.
  Everyone else is added up as ``others``, except that an independent or the Speaker who
  won is ``other``.
- **Corrections.** The pages have some votes and parties wrong. ``VOTE_CORRECTIONS``,
  ``PARTY_CORRECTIONS`` and ``MISSING_CANDIDATES`` put right the ones settled in the
  named parties, each with its source: Wikipedia, the BBC's Vote 2001, Richard Kimber's
  1992 results, or House of Commons Library and published national totals.
- **Left as Parliament has them.** Thirty 1992 figures in named parties are probably wrong,
  but correcting them all takes the national totals further from the published ones. Two
  1992 seats have other doubtful small-party votes: Walthamstow lacks a Green, and South
  Antrim's Alliance vote may be 20 too high. In 23 seats only ``others`` is in doubt,
  by up to 500 votes, and by 1,996 in Mid Ulster:

  - 1992: Bradford North, Dartford, Kingston upon Hull North, Leicester East, Mid Ulster,
    Rochdale.
  - 1997: Altrincham and Sale West, Belfast North, East Antrim, Gillingham, Hertford and
    Stortford, Leeds Central, Poplar and Canning Town, Richmond Park, Tatton, Yeovil.
  - 2001: Ealing Southall, Falkirk East, Huddersfield, West Chelmsford.
  - 2005: Bexleyheath and Crayford, Leigh, Sedgefield.
- **Seats** take the names on the 1997 and 2005 maps, through ``SEAT_NAMES``. 1992 has
  the same spelling, and is checked against the page's own list of 651 seats.
- **Regions** come from the map. 1992's do too where the 1997 map has a seat of the same
  name; ``REGIONS_1992`` gives the rest. They don't come from the 1992 map, whose builder
  reads its seat names from ``1992election.json``. Written out by hand, the table is also
  an independent check on that map: the tests compare its regions with the results'.
- **Electorate** is null: the pages don't give it. The importer stores that as unknown,
  and nothing on the site shows an electorate.
- **Majority** is the winner's lead over the next candidate, not over ``others``.

The seats each party won must equal ``SEATS_WON``, or nothing is written.

Usage (from ``data/``):
    python importers/results/westminster/convert_historic_results.py [--pages DIR]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Literal, TypedDict

from importers.results.westminster.fetch_historic_results import (
    DEFAULT_OUT_DIR,
    GENERAL_ELECTIONS,
    Candidate,
    GeneralElection,
    HistoricResultsError,
    PageError,
    SeatPage,
    parse_seat_page,
    read_seat_list,
    seat_page_path,
)

INPUTS_DIR = Path(__file__).resolve().parents[3] / "inputs" / "westminster"
MAP_FILES = {
    1992: "constituencies-1997.json",
    1997: "constituencies-1997.json",
    2001: "constituencies-1997.json",
    2005: "constituencies-2005.json",
}

# The parties shown by name, and every label the pages give them: those that won a seat
# at any of the four elections, the Referendum Party, UKIP, the Greens and Northern
# Ireland's Alliance Party. Matched whole: "Independent Green" and "ProLife Alliance" are
# neither of the last two.
NAMED_PARTIES: dict[str, tuple[str, ...]] = {
    "conservative": ("Conservative", "NI Conservatives"),
    "labour": ("Labour", "Labour Co-op", "Labour Co-Op"),
    "libdems": ("Liberal Democrats",),
    "snp": ("SNP",),
    # Plaid Cymru's published 1992 total, 156,796, counts the joint candidates.
    "plaidcymru": ("Plaid Cymru", "Plaid Cymru-Greens Alliance"),
    "uu": ("UUP",),
    "dup": ("DUP",),
    "sdlp": ("SDLP",),
    "sinnfein": ("Sinn Féin",),
    "ulsterpopularunionist": ("Ulster Popular Unionist",),
    "ukunionist": ("UK Unionist",),
    "healthconcern": ("Health Concern",),
    "respect": ("Respect",),
    "referendum": ("Referendum",),
    "ukip": ("UKIP",),
    "green": ("Greens", "Scottish Greens", "Greens (NI)"),
    "alliance": ("Alliance",),
}
PARTY_KEYS = {label: key for key, labels in NAMED_PARTIES.items() for label in labels}
# A winner under one of these labels is "other"; a loser is part of "others".
NO_PARTY_LABELS = frozenset({"Independent", "Speaker"})

# The published seat totals, as UK Political Info gives them for the whole country
# (http://www.ukpolitical.info/1992.htm, and likewise for the other years) and ARK for
# Northern Ireland (https://www.ark.ac.uk/elections/fw92.htm, fw97, fw01, fw05). "other"
# is Tatton and the Speaker in 1997, the Speaker in 2001, and Blaenau Gwent and the
# Speaker in 2005, whom UK Political Info counts in Labour's 356 that year.
SEATS_WON: dict[int, dict[str, int]] = {
    1992: {
        "conservative": 336,
        "labour": 271,
        "libdems": 20,
        "uu": 9,
        "plaidcymru": 4,
        "sdlp": 4,
        "dup": 3,
        "snp": 3,
        "ulsterpopularunionist": 1,
    },
    1997: {
        "labour": 418,
        "conservative": 165,
        "libdems": 46,
        "uu": 10,
        "snp": 6,
        "plaidcymru": 4,
        "sdlp": 3,
        "dup": 2,
        "sinnfein": 2,
        "other": 2,
        "ukunionist": 1,
    },
    2001: {
        "labour": 412,
        "conservative": 166,
        "libdems": 52,
        "uu": 6,
        "dup": 5,
        "snp": 5,
        "plaidcymru": 4,
        "sinnfein": 4,
        "sdlp": 3,
        "healthconcern": 1,
        "other": 1,
    },
    2005: {
        "labour": 355,
        "conservative": 198,
        "libdems": 62,
        "dup": 9,
        "snp": 6,
        "sinnfein": 5,
        "plaidcymru": 3,
        "sdlp": 3,
        "other": 2,
        "healthconcern": 1,
        "respect": 1,
        "uu": 1,
    },
}

# Errors in the pages, by year and seat (its map name). Beside what Parliament shows, which
# must still be on the page for the correction to be made, stand the right figure or party
# and the source it was read from:
#
# - Wikipedia: the seat's page.
# - BBC: the seat's page in the BBC's Vote 2001, which gives 1997 as well
#   (http://news.bbc.co.uk/hi/english/static/vote2001/results_constituencies/).
# - Kimber: the 1992 results in Richard Kimber's Political Science Resources.
# - Commons Library: the seat's total and the party's share in the House of Commons
#   Library's results, as republished at https://www.politicsresources.net/area/uk/ge97.htm
#   and its sister pages. These don't give the party's votes, but only this figure fits.
# - Published total: the figure that brings the party's national total to the published
#   one, and the seat's to the Commons Library's.
#
# Corrected, a seat's votes add up to the Commons Library's total for it, except in Gower
# in 1992, Hertford and Stortford in 1997, and Portsmouth South, Stoke-on-Trent Central
# and West Chelmsford in 2001.
Source = Literal["Wikipedia", "BBC", "Kimber", "Commons Library", "Published total"]

# Votes: party label -> (Parliament's figure, corrected figure, source).
VOTE_CORRECTIONS: dict[tuple[int, str], dict[str, tuple[int, int, Source]]] = {
    (1992, "Argyll and Bute"): {
        "Labour": (2946, 4946, "Wikipedia"),
    },
    (1992, "Birmingham, Northfield"): {
        "Labour": (24443, 24433, "Wikipedia"),
    },
    (1992, "Chelsea"): {
        "Labour": (4692, 4682, "Wikipedia"),
    },
    (1992, "Colchester North"): {
        "Conservative": (35123, 35213, "Kimber"),
    },
    (1992, "Croydon North West"): {
        "Labour": (19153, 19152, "Wikipedia"),
    },
    (1992, "Dumfries"): {
        "Liberal Democrats": (4749, 5749, "Wikipedia"),
    },
    (1992, "Gower"): {
        "Plaid Cymru": (1639, 1658, "Kimber"),
    },
    (1992, "Greenock and Port Glasgow"): {
        "Conservative": (4779, 4479, "Kimber"),
    },
    (1992, "Hackney South and Shoreditch"): {
        "Conservative": (5533, 10714, "Wikipedia"),
    },
    (1992, "Islwyn"): {
        "Plaid Cymru-Greens Alliance": (1606, 1636, "Kimber"),
    },
    (1992, "Motherwell North"): {
        "Labour": (28752, 27852, "Wikipedia"),
    },
    (1992, "Newham South"): {
        "Liberal Democrats": (4527, 4572, "Kimber"),
    },
    (1992, "Newport West"): {
        "Liberal Democrats": (3907, 4296, "Wikipedia"),
    },
    (1992, "North Warwickshire"): {
        "Conservative": (26124, 26145, "Wikipedia"),
        "Labour": (27577, 27599, "Wikipedia"),
        "Liberal Democrats": (6161, 6167, "Wikipedia"),
    },
    (1992, "Reigate"): {
        "Liberal Democrats": (14566, 14556, "Wikipedia"),
    },
    (1992, "South West Cambridgeshire"): {
        "Liberal Democrats": (19263, 19265, "Kimber"),
    },
    (1992, "Spelthorne"): {
        "Liberal Democrats": (9702, 9202, "Kimber"),
    },
    (1992, "Warley East"): {
        "Conservative": (12907, 12097, "Wikipedia"),
    },
    (1992, "York"): {
        "Conservative": (23183, 25183, "Wikipedia"),
    },
    (1997, "Aberdeen North"): {
        "Labour": (18839, 18389, "BBC"),
    },
    (1997, "Ashford"): {
        "Labour": (17554, 17544, "BBC"),
    },
    (1997, "Bassetlaw"): {
        "Conservative": (11838, 11950, "BBC"),
        "Liberal Democrats": (4950, 4915, "BBC"),
    },
    (1997, "Berwick-upon-Tweed"): {
        "Conservative": (10058, 10056, "BBC"),
    },
    (1997, "Blackburn"): {
        "Conservative": (11696, 11690, "Wikipedia"),
    },
    (1997, "Blaenau Gwent"): {
        "Plaid Cymru": (5, 2072, "Wikipedia"),
    },
    (1997, "Bromsgrove"): {
        "Labour": (19725, 19775, "BBC"),
    },
    (1997, "Cleethorpes"): {
        "Referendum": (894, 1787, "BBC"),
    },
    (1997, "Colchester"): {
        "Conservative": (16335, 16305, "BBC"),
    },
    (1997, "Dundee West"): {
        "Conservative": (5015, 5105, "BBC"),
    },
    (1997, "Ealing, Acton and Shepherd's Bush"): {
        "Conservative": (12405, 12402, "BBC"),
    },
    (1997, "East Devon"): {
        "Liberal Democrats": (15308, 15303, "BBC"),
    },
    (1997, "East Londonderry"): {
        "DUP": (9767, 9764, "BBC"),
    },
    (1997, "Edinburgh Pentlands"): {
        "SNP": (6882, 5952, "Wikipedia"),
    },
    (1997, "Ellesmere Port and Neston"): {
        "Conservative": (15274, 15275, "BBC"),
    },
    (1997, "Enfield North"): {
        "Labour": (24138, 24148, "BBC"),
    },
    (1997, "Exeter"): {
        "Labour": (29938, 29398, "Wikipedia"),
    },
    (1997, "Glasgow Cathcart"): {
        "SNP": (6913, 6193, "BBC"),
    },
    (1997, "Hamilton North and Bellshill"): {
        "Liberal Democrats": (1719, 1924, "BBC"),
    },
    (1997, "Hammersmith and Fulham"): {
        "Liberal Democrats": (4727, 4728, "BBC"),
    },
    (1997, "Harrow East"): {
        "Labour": (29962, 29923, "BBC"),
    },
    (1997, "Henley"): {
        "Labour": (12700, 11700, "Wikipedia"),
    },
    (1997, "Hertford and Stortford"): {
        "Liberal Democrats": (9689, 9679, "Wikipedia"),
    },
    (1997, "Linlithgow"): {
        "Conservative": (7396, 4964, "Wikipedia"),
        "Liberal Democrats": (3796, 2331, "BBC"),
    },
    (1997, "Llanelli"): {
        "Labour": (28851, 23851, "BBC"),
    },
    (1997, "North Southwark and Bermondsey"): {
        "Referendum": (545, 543, "BBC"),
    },
    (1997, "North West Leicestershire"): {
        "Referendum": (2008, 2088, "BBC"),
    },
    (1997, "Northampton North"): {
        "UKIP": (474, 464, "BBC"),
    },
    (1997, "Redcar"): {
        "Labour": (32972, 32975, "BBC"),
    },
    (1997, "Shipley"): {
        "Conservative": (19996, 19966, "BBC"),
    },
    (1997, "South West Devon"): {
        "Conservative": (22695, 22659, "BBC"),
    },
    (1997, "Southport"): {
        "Liberal Democrats": (24356, 24346, "BBC"),
    },
    (1997, "St. Ives"): {
        "UKIP": (1926, 567, "Wikipedia"),
    },
    (1997, "Stockton South"): {
        "Referendum": (400, 1400, "Wikipedia"),
    },
    (1997, "The Wrekin"): {
        "Labour": (21242, 21243, "Wikipedia"),
    },
    (1997, "Upminster"): {
        "Labour": (19095, 19085, "BBC"),
    },
    (1997, "Vauxhall"): {
        "Conservative": (5952, 5942, "BBC"),
        "Greens": (862, 864, "BBC"),
    },
    (1997, "Watford"): {
        "Labour": (25109, 25019, "BBC"),
    },
    (1997, "West Chelmsford"): {
        "Labour": (15463, 15436, "BBC"),
    },
    (1997, "West Renfrewshire"): {
        "Labour": (19525, 18525, "BBC"),
    },
    (1997, "Westbury"): {
        "Liberal Democrats": (16969, 16949, "BBC"),
    },
    (2001, "Clwyd West"): {
        "Plaid Cymru": (4452, 4453, "Wikipedia"),
    },
    (2001, "Gordon"): {
        "Liberal Democrats": (17928, 15928, "Wikipedia"),
    },
    (2001, "Portsmouth South"): {
        "Conservative": (11397, 11396, "Wikipedia"),
    },
    (2001, "Rossendale and Darwen"): {
        "Conservative": (15028, 15281, "Wikipedia"),
    },
    (2001, "Skipton and Ripon"): {
        "Labour": (8542, 8543, "Wikipedia"),
    },
    (2001, "Stoke-on-Trent Central"): {
        "Conservative": (5235, 5325, "Wikipedia"),
    },
    (2001, "Wealden"): {
        "UKIP": (1538, 1539, "BBC"),
    },
    (2001, "West Chelmsford"): {
        "UKIP": (693, 785, "BBC"),
    },
    (2001, "Woodspring"): {
        "Conservative": (21927, 21297, "Wikipedia"),
    },
    (2005, "Blaby"): {
        "Labour": (14164, 14614, "Wikipedia"),
    },
    (2005, "Croydon North"): {
        "Liberal Democrats": (7590, 7560, "Commons Library"),
    },
    (2005, "Kingston upon Hull East"): {
        "Conservative": (4038, 4138, "Wikipedia"),
    },
    (2005, "Reigate"): {
        "Labour": (8986, 8896, "Wikipedia"),
    },
    (2005, "Upper Bann"): {
        "UUP": (11281, 11381, "Published total"),
    },
    (2005, "Vale of York"): {
        "Conservative": (26205, 26025, "Wikipedia"),
    },
    (2005, "Wirral South"): {
        "Conservative": (13167, 13168, "Wikipedia"),
    },
}
# Parties: candidate -> (Parliament's label, corrected label, source).
PARTY_CORRECTIONS: dict[tuple[int, str], dict[str, tuple[str, str, Source]]] = {
    (1992, "Kingston upon Thames"): {
        "Amer, Adrian": ("Liberal Democrats", "Liberal", "Wikipedia"),
    },
    (1997, "Croydon South"): {
        "Harker, AG": ("UK Independent", "UKIP", "BBC"),
    },
    # The BBC and Wikipedia call this candidate Haynes, with the same 638 votes. The
    # page's name is kept.
    (1997, "Exeter"): {
        "Stuart, John": ("Independent", "UKIP", "BBC"),
    },
    (1997, "Halifax"): {
        "Whittaker, Constance": ("Independent", "UKIP", "BBC"),
    },
    (1997, "Northavon"): {
        "Parfitt, John": ("UKIP", "Referendum", "BBC"),
    },
    (1997, "South Thanet"): {
        "Crook, C": ("Independent", "UKIP", "BBC"),
    },
    (1997, "Wansdyke"): {
        "Hunt, TS": ("Independent", "UKIP", "BBC"),
    },
    (2005, "Redditch"): {
        "Ison, John": ("Labour", "UKIP", "Wikipedia"),
    },
}
# Candidates the pages leave out, and their source. Their party must still be missing from
# the page.
MISSING_CANDIDATES: dict[tuple[int, str], tuple[Candidate, Source]] = {
    (1992, "Hackney South and Shoreditch"): (
        Candidate(name="Wintle, George", party="Liberal Democrats", votes=5533),
        "Wikipedia",
    ),
    (1997, "Birmingham, Yardley"): (
        Candidate(name="Livingston, Duncan", party="Referendum", votes=646),
        "Wikipedia",
    ),
    (1997, "Epping Forest"): (
        Candidate(name="Berry, Jason", party="Referendum", votes=2208),
        "BBC",
    ),
    (1997, "Keighley"): (
        Candidate(name="Carpenter, Colin", party="Referendum", votes=1470),
        "Wikipedia",
    ),
    (1997, "Leeds West"): (
        Candidate(name="Finley, Bill", party="Referendum", votes=1210),
        "Wikipedia",
    ),
}

# Seats the pages spell differently from the maps: page name -> map name.
SEAT_NAMES = {
    "Ashton-under-Lyne": "Ashton under Lyne",
    "Birmingham Edgbaston": "Birmingham, Edgbaston",
    "Birmingham Erdington": "Birmingham, Erdington",
    "Birmingham Hall Green": "Birmingham, Hall Green",
    "Birmingham Hodge Hill": "Birmingham, Hodge Hill",
    "Birmingham Ladywood": "Birmingham, Ladywood",
    "Birmingham Northfield": "Birmingham, Northfield",
    "Birmingham Perry Barr": "Birmingham, Perry Barr",
    "Birmingham Selly Oak": "Birmingham, Selly Oak",
    "Birmingham Small Heath": "Birmingham, Small Heath",
    "Birmingham Sparkbrook": "Birmingham, Sparkbrook",
    "Birmingham Sparkbrook and Small Heath": "Birmingham, Sparkbrook and Small Heath",
    "Birmingham Yardley": "Birmingham, Yardley",
    "Brighton Kemptown": "Brighton, Kemptown",
    "Brighton Pavilion": "Brighton, Pavilion",
    "Bury St Edmunds": "Bury St. Edmunds",
    "Central Newcastle upon Tyne": "Newcastle upon Tyne Central",
    "Central Stoke-on-Trent": "Stoke-on-Trent Central",
    "Ealing Acton": "Ealing, Acton",
    "Ealing Southall": "Ealing, Southall",
    "East Kingston upon Hull": "Kingston upon Hull East",
    "East Newcastle upon Tyne": "Newcastle upon Tyne East",
    "East Newcastle upon Tyne and Wallsend": "Newcastle upon Tyne East and Wallsend",
    "Enfield Southgate": "Enfield, Southgate",
    "Holborn and St Pancras": "Holborn and St. Pancras",
    "Lewisham Deptford": "Lewisham, Deptford",
    "Liverpool Broadgreen": "Liverpool, Broadgreen",
    "Liverpool Garston": "Liverpool, Garston",
    "Liverpool Mossley Hill": "Liverpool, Mossley Hill",
    "Liverpool Riverside": "Liverpool, Riverside",
    "Liverpool Walton": "Liverpool, Walton",
    "Liverpool Wavertree": "Liverpool, Wavertree",
    "Liverpool West Derby": "Liverpool, West Derby",
    "Manchester Blackley": "Manchester, Blackley",
    "Manchester Gorton": "Manchester, Gorton",
    "Manchester Withington": "Manchester, Withington",
    "Manchester Wythenshawe": "Manchester, Wythenshawe",
    "North East Wolverhampton": "Wolverhampton North East",
    "North Kingston upon Hull": "Kingston upon Hull North",
    "North Newcastle upon Tyne": "Newcastle upon Tyne North",
    "North Stoke-on-Trent": "Stoke-on-Trent North",
    "Plymouth Devonport": "Plymouth, Devonport",
    "Plymouth Drake": "Plymouth, Drake",
    "Plymouth Sutton": "Plymouth, Sutton",
    "Regent's Park and Kensington North": "Regent's Park and North Kensington",
    "Sheffield Attercliffe": "Sheffield, Attercliffe",
    "Sheffield Brightside": "Sheffield, Brightside",
    "Sheffield Hallam": "Sheffield, Hallam",
    "Sheffield Heeley": "Sheffield, Heeley",
    "Sheffield Hillsborough": "Sheffield, Hillsborough",
    "South East Wolverhampton": "Wolverhampton South East",
    "South Middlesbrough and East Cleveland": "Middlesbrough South and East Cleveland",
    "South Stoke-on-Trent": "Stoke-on-Trent South",
    "South West Milton Keynes": "Milton Keynes South West",
    "South West Wolverhampton": "Wolverhampton South West",
    "Southampton Itchen": "Southampton, Itchen",
    "Southampton Test": "Southampton, Test",
    "St Albans": "St. Albans",
    "St Helens North": "St. Helens North",
    "St Helens South": "St. Helens South",
    "St Ives": "St. Ives",
    "Truro and St Austell": "Truro and St. Austell",
    "West Kingston upon Hull": "Kingston upon Hull West",
    "West Kingston upon Hull and Hessle": "Kingston upon Hull West and Hessle",
    "Weston-super-Mare": "Weston-Super-Mare",
    "Ynys Môn": "Ynys Mon",
}

# The region of each 1992 seat whose name isn't on the 1997 map.
REGIONS_1992: dict[str, tuple[str, ...]] = {
    "eastmidlands": (
        "East Lindsey",
        "Gainsborough and Horncastle",
        "Grantham",
        "Holland with Boston",
        "Stamford and Spalding",
    ),
    "eastofengland": (
        "Central Suffolk",
        "Chelmsford",
        "Colchester North",
        "North Bedfordshire",
        "North Hertfordshire",
        "Rochford",
        "South Colchester and Maldon",
        "South West Cambridgeshire",
        "Southend East",
        "West Hertfordshire",
    ),
    "london": (
        "Bethnal Green and Stepney",
        "Bexleyheath",
        "Bow and Poplar",
        "Chelsea",
        "Chingford",
        "Chislehurst",
        "City of London and Westminster South",
        "Croydon North East",
        "Croydon North West",
        "Dulwich",
        "Ealing, Acton",
        "Erith and Crayford",
        "Finchley",
        "Fulham",
        "Greenwich",
        "Hammersmith",
        "Hendon North",
        "Hendon South",
        "Kensington",
        "Kingston upon Thames",
        "Leyton",
        "Newham North East",
        "Newham North West",
        "Newham South",
        "Norwood",
        "Peckham",
        "Ravensbourne",
        "Richmond and Barnes",
        "Southwark and Bermondsey",
        "Surbiton",
        "Wanstead and Woodford",
        "Westminster North",
        "Woolwich",
    ),
    "northeastengland": (
        "Gateshead East",
        "Houghton and Washington",
        "Langbaurgh",
        "Newcastle upon Tyne East",
        "Wallsend",
    ),
    "northwestengland": (
        "Altrincham and Sale",
        "Blackpool North",
        "Davyhulme",
        "Knowsley North",
        "Lancaster",
        "Littleborough and Saddleworth",
        "Liverpool, Broadgreen",
        "Liverpool, Mossley Hill",
        "Manchester, Wythenshawe",
        "Oldham Central and Royton",
        "Oldham West",
        "Salford East",
        "Stretford",
        "Wyre",
    ),
    "scotland": (
        "Caithness and Sutherland",
        "Clackmannan",
        "East Angus",
        "Edinburgh East",
        "Edinburgh Leith",
        "Glasgow Central",
        "Glasgow Garscadden",
        "Glasgow Hillhead",
        "Glasgow Provan",
        "Greenock and Port Glasgow",
        "Hamilton",
        "Inverness, Nairn and Lochaber",
        "Kincardine and Deeside",
        "Monklands East",
        "Monklands West",
        "Motherwell North",
        "Motherwell South",
        "Perth and Kinross",
        "Renfrew West and Inverclyde",
        "Ross, Cromarty and Skye",
    ),
    "southeastengland": (
        "Arundel",
        "Chertsey and Walton",
        "East Berkshire",
        "Esher",
        "Faversham",
        "Maidstone",
        "Mid Kent",
        "New Forest",
        "North West Surrey",
        "Romsey and Waterside",
        "Shoreham",
        "Windsor and Maidenhead",
        "Worthing",
    ),
    "southwestengland": (
        "Cirencester and Tewkesbury",
        "Honiton",
        "Plymouth, Drake",
        "South Hams",
        "Swindon",
        "Tiverton",
        "Truro",
        "West Gloucestershire",
    ),
    "wales": (
        "Brecon and Radnor",
        "Carmarthen",
        "Ceredigion and Pembroke North",
        "Clwyd North West",
        "Clwyd South West",
        "Montgomery",
        "Pembrokeshire",
    ),
    "westmidlands": (
        "Birmingham, Small Heath",
        "Birmingham, Sparkbrook",
        "Cannock and Burntwood",
        "Coventry South East",
        "Coventry South West",
        "Dudley East",
        "Dudley West",
        "Halesowen and Stourbridge",
        "Mid Staffordshire",
        "South East Staffordshire",
        "South Worcestershire",
        "Warley East",
        "Warley West",
    ),
    "yorkshireandthehumber": (
        "Barnsley East",
        "Beverley",
        "Boothferry",
        "Bridlington",
        "Brigg and Cleethorpes",
        "Glanford and Scunthorpe",
        "Harrogate",
        "Kingston upon Hull West",
        "Morley and Leeds South",
        "Scarborough",
        "York",
    ),
}


class PartyVotes(TypedDict):
    """One party's votes in a seat, and its candidate's name."""

    total: int
    name: str


class SeatInfo(TypedDict):
    """What is known of a seat besides its votes."""

    electorate: None
    majority: int
    region: str
    current: str


class SeatResult(TypedDict):
    """One seat's entry in an election input file."""

    partyInfo: dict[str, PartyVotes]
    seatInfo: SeatInfo


class ConversionError(HistoricResultsError):
    """Raised when the pages don't convert to a complete, consistent result."""


def candidate_name(name: str) -> str:
    """Return a page's "Surname, First names" as "First names Surname"."""
    surname, _, first_names = name.partition(", ")
    return f"{first_names} {surname}".strip()


def correct_page(page: SeatPage, year: int, seat: str) -> SeatPage:
    """Return ``page`` with the known errors for that year and seat put right.

    Args:
        page: The seat's page as Parliament has it.
        year: The election's year.
        seat: The seat's map name.

    Raises:
        ConversionError: if the page doesn't show an error that is to be corrected, or
            a correction would change who won.
    """
    candidates = list(page.candidates)
    for label, (shown, votes, _) in VOTE_CORRECTIONS.get((year, seat), {}).items():
        found = [c for c in candidates if (c.party, c.votes) == (label, shown)]
        if len(found) != 1:
            raise ConversionError(f"{year} {seat}: page doesn't show {label} {shown}")
        candidates[candidates.index(found[0])] = replace(found[0], votes=votes)
    for name, (shown_label, label, _) in PARTY_CORRECTIONS.get(
        (year, seat), {}
    ).items():
        named = [c for c in candidates if (c.name, c.party) == (name, shown_label)]
        if len(named) != 1:
            raise ConversionError(
                f"{year} {seat}: page doesn't show {name} as {shown_label}"
            )
        candidates[candidates.index(named[0])] = replace(named[0], party=label)
    if (year, seat) in MISSING_CANDIDATES:
        missing, _ = MISSING_CANDIDATES[year, seat]
        if missing.party in {candidate.party for candidate in candidates}:
            raise ConversionError(f"{year} {seat}: page now has a {missing.party}")
        candidates.append(missing)
    if _leader(candidates).name != _leader(page.candidates).name:
        raise ConversionError(f"{year} {seat}: a correction would change the winner")
    return replace(page, candidates=tuple(candidates))


def _leader(candidates: Sequence[Candidate]) -> Candidate:
    return max(candidates, key=lambda candidate: candidate.votes)


def convert_seat(page: SeatPage, region: str) -> SeatResult:
    """Return one seat's results by party key, most votes first.

    Raises:
        ConversionError: on a tie for first place, or a winner whose party isn't named.
    """
    ranked = sorted(page.candidates, key=lambda candidate: -candidate.votes)
    winner = ranked[0]
    runner_up_votes = ranked[1].votes if len(ranked) > 1 else 0
    if winner.votes == runner_up_votes:
        raise ConversionError(f"{page.name}: a tie for first place")
    parties: dict[str, PartyVotes] = {}
    for candidate in ranked:
        key = _party_key(candidate, has_won=candidate is winner)
        if key in parties:
            parties[key]["total"] += candidate.votes
        else:
            name = "Others" if key == "others" else candidate_name(candidate.name)
            parties[key] = {"total": candidate.votes, "name": name}
    current = _party_key(winner, has_won=True)
    if current == "others":
        raise ConversionError(f"{page.name}: won by {winner.party}, not a named party")
    return {
        "partyInfo": parties,
        "seatInfo": {
            "electorate": None,
            "majority": winner.votes - runner_up_votes,
            "region": region,
            "current": current,
        },
    }


def _party_key(candidate: Candidate, *, has_won: bool) -> str:
    if has_won and candidate.party in NO_PARTY_LABELS:
        return "other"
    return PARTY_KEYS.get(candidate.party, "others")


def seat_regions(year: int, inputs_dir: Path = INPUTS_DIR) -> dict[str, str]:
    """Return the region of every seat name an election may use, from its map.

    For 1992 these are the 1997 map's seats and those in ``REGIONS_1992``.
    """
    topology = json.loads((inputs_dir / MAP_FILES[year]).read_text(encoding="utf-8"))
    regions: dict[str, str] = {
        geometry["properties"]["name"]: geometry["properties"]["region"]
        for geometry in topology["objects"]["map"]["geometries"]
    }
    if year == 1992:
        for region, names in REGIONS_1992.items():
            regions |= dict.fromkeys(names, region)
    return regions


def convert_election(
    election: GeneralElection, pages_dir: Path, regions: Mapping[str, str]
) -> dict[str, SeatResult]:
    """Return an election's results by seat, in name order.

    Raises:
        FileNotFoundError: if a page hasn't been saved.
        PageError: if a page can't be read, naming its file.
        ConversionError: if a seat's name isn't in ``regions``, or a seat in ``regions``
            has no result. 1992 may leave out seats that are new on the 1997 map. Also
            on whatever :func:`correct_page` and :func:`convert_seat` refuse.
    """
    results: dict[str, SeatResult] = {}
    for seat in read_seat_list(election, pages_dir):
        name = SEAT_NAMES.get(seat.name, seat.name)
        if name not in regions:
            raise ConversionError(f"{election.year}: no seat on the map called {name}")
        if name in results:
            raise ConversionError(f"{election.year}: two results for {name}")
        path = seat_page_path(pages_dir, election, seat.id)
        try:
            page = parse_seat_page(path.read_bytes())
        except PageError as err:
            raise PageError(f"{path}: {err}") from err
        page = correct_page(page, election.year, name)
        results[name] = convert_seat(page, regions[name])
    needed = set(regions)
    if election.year == 1992:
        needed = {name for names in REGIONS_1992.values() for name in names}
    missing = sorted(needed - results.keys())
    if missing:
        raise ConversionError(f"{election.year}: no result for {', '.join(missing)}")
    return dict(sorted(results.items()))


def seats_won(results: Mapping[str, SeatResult]) -> dict[str, int]:
    """Return how many seats each party key won."""
    return dict(Counter(seat["seatInfo"]["current"] for seat in results.values()))


def convert_all(pages_dir: Path) -> dict[int, dict[str, SeatResult]]:
    """Return every election's results by year.

    Raises:
        FileNotFoundError: if a page hasn't been saved.
        PageError: if a page can't be read.
        ConversionError: if an election can't be converted, or the seats won aren't the
            published ones.
    """
    converted: dict[int, dict[str, SeatResult]] = {}
    for election in GENERAL_ELECTIONS:
        year = election.year
        converted[year] = convert_election(election, pages_dir, seat_regions(year))
        won = seats_won(converted[year])
        if won != SEATS_WON[year]:
            raise ConversionError(
                f"{year}: seats won are {won}, but the published totals are "
                f"{SEATS_WON[year]}"
            )
    return converted


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: write all four inputs, or say what is wrong and return 1."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--pages",
        type=Path,
        default=DEFAULT_OUT_DIR,
        metavar="DIR",
        help=f"Where the fetcher saved the pages (default: {DEFAULT_OUT_DIR})",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=INPUTS_DIR,
        metavar="DIR",
        help="Where to write the inputs (default: inputs/westminster)",
    )
    args = parser.parse_args(argv)

    try:
        converted = convert_all(args.pages)
    except HistoricResultsError as err:
        print(f"Nothing written: {err}", file=sys.stderr)
        return 1
    for year, results in converted.items():
        path = args.out_dir / f"{year}election.json"
        path.write_text(json.dumps(results) + "\n", encoding="utf-8")
        print(f"Wrote {len(results)} seats to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
