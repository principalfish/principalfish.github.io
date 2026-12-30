"""Sources for the Westminster maps used before 2010.

``build_constituency_topojson.py`` reads these tables to build three maps:

* 1992: 651 seats, used by the 1992 election only.
* 1997: 659 seats, used by the 1997 and 2001 elections.
* 2005: 646 seats, used by the 2005 election only. Scotland went from 72 seats to 59;
  the rest of the map is the 1997 one.

On the 1997 and 2005 maps, Great Britain comes from the Office for National Statistics,
whose December 2001 and December 2005 files share one zip. They cover the "extent of the
realm", which runs to the low water mark, so estuaries and tidal flats belong to the seats
beside them. Northern Ireland, with the same 18 seats on both, is in neither file and is
from parlconst.org's 1997 map. That one is a reconstruction, not an official file.

The 1992 map is older than any ONS file. England, Wales and Northern Ireland come from
parlconst.org's 1983 maps. Scotland comes from the Boundary Commission for Scotland's
file of its third review. The 1992 map uses the seats of 1983. Small boundary changes made
before 1992 are not shown, except around Milton Keynes: Milton Keynes and Buckingham had
become three seats, and two of those are taken from the ONS 2001 file, as they kept their
boundaries in 1997. Great Britain's coast is the ONS 2001 one.

Licences and the credits they ask for:

* ONS: Open Government Licence v3.0. "Source: Office for National Statistics licensed
  under the Open Government Licence v.3.0" and "Contains OS data © Crown copyright and
  database right [year]". Its terms: https://www.ons.gov.uk/methodology/geography/licences.
* parlconst.org: CC BY 4.0, crediting parlconst.org as the source. Its own base is
  Ordnance Survey and Ordnance Survey of Northern Ireland data.
* Boundary Commission for Scotland: a royalty-free, perpetual licence to use the
  intellectual property in its "Historical Electoral Data". "© Boundary Commission for
  Scotland, Local Government Boundary Commission for Scotland. Contains Ordnance Survey
  data © Crown copyright and database rights 2013". The terms are linked from
  https://www.bcomm-scotland.independent.gov.uk/boundary-maps/boundary-maps-data-files/.

Each download is pinned by its SHA-256. If a publisher changes a file, look at what
changed before updating the hash: the seat counts and names below were checked against
the pinned version.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from urllib.parse import urlparse

from shapely.geometry import Point, Polygon, box

ALLOWED_HOSTS = frozenset(
    {
        "www.arcgis.com",
        "umap.openstreetmap.fr",
        "www.bcomm-scotland.independent.gov.uk",
    }
)


@dataclass(frozen=True)
class Download:
    """One raw file: where it comes from, what to call it and what it must contain."""

    filename: str
    url: str
    sha256: str


@dataclass(frozen=True)
class MapRecipe:
    """What one map from 1997 on is built from."""

    year: int
    gb_shapefile: str
    gb_name_field: str
    gb_seats: int

    @property
    def seats(self) -> int:
        """Seats on the whole map, Northern Ireland included."""
        return self.gb_seats + len(NI_SEAT_NAMES)

    @property
    def filename(self) -> str:
        """The name of the built file."""
        return f"constituencies-{self.year}.json"


ONS_GB = Download(
    "ons-westminster-2001-2005.zip",
    "https://www.arcgis.com/sharing/rest/content/items/"
    "96a1a87c2ed04eef928242c0817d8e0a/data",
    "258111b14b4dcece652cad49f82c3460d28b0c3182be7e8edbe7129d07e19482",
)
PARLCONST_NI_1997 = Download(
    "parlconst-1997-northern-ireland.json",
    "https://umap.openstreetmap.fr/en/datalayer/919580/"
    "e0482a2c-76f0-40a5-8ce8-a4648d50e7d5/",
    "7806fd43c01950936fcb6440ad75b7d15753e6c29f0dfecda35c3561e22421f5",
)
PARLCONST_ENGLAND_SOUTH_1983 = Download(
    "parlconst-1983-england-south.json",
    "https://umap.openstreetmap.fr/en/datalayer/956674/"
    "bc233995-6f57-473c-9c6e-effcf5f0d410/",
    "e8bc674c2306c1a49c308599a68bd4c91e1b8081b769408fb9a59dadcfb6675c",
)
PARLCONST_ENGLAND_MIDLANDS_1983 = Download(
    "parlconst-1983-england-midlands.json",
    "https://umap.openstreetmap.fr/en/datalayer/958242/"
    "a83ff298-41dd-42c4-bfad-9b09d2c80c43/",
    "2db0d5ccd418e685737d80ad6e86e7e80f4abd68019bd6b6cc8ce2211f433329",
)
PARLCONST_ENGLAND_NORTH_1983 = Download(
    "parlconst-1983-england-north.json",
    "https://umap.openstreetmap.fr/en/datalayer/967565/"
    "26fbf30f-4d83-410b-a6f3-14aec6c7ac76/",
    "378d72016fa898cddff54a6ff2bcad1d4fdb1abc3d02df6d3bed33b166a60b93",
)
PARLCONST_WALES_1983 = Download(
    "parlconst-1983-wales.json",
    "https://umap.openstreetmap.fr/en/datalayer/885986/"
    "c692b265-d6ec-452a-ab86-5a6d5b5584bf/",
    "183e4fb8e8f527ed5001b73f6df71e69f20db8f0ed2fef450167e9154bd64b0a",
)
PARLCONST_NI_1983 = Download(
    "parlconst-1983-northern-ireland.json",
    "https://umap.openstreetmap.fr/en/datalayer/919573/"
    "4aff4073-b646-4a29-86ed-61d699e4e4ec/",
    "23f10cbe0100e56557bac191ba97392ab6b29b59553785539f7c7229138f8b56",
)
SCOTLAND_1983 = Download(
    "bcs-westminster-3rd-review.zip",
    "https://www.bcomm-scotland.independent.gov.uk/wp-content/uploads/sites/2/2025/09/"
    "UK_Parliament_3rd_constituencies_1758732213-1.zip",
    "7a8fffdf358a288e1453cec2b1f72609d04d5d788ee6f735ff3a05ec2505f992",
)
# The 1983 maps of England and Wales, each with the seats it holds.
PARLCONST_ENGLAND_WALES_1983: Mapping[Download, int] = MappingProxyType(
    {
        PARLCONST_ENGLAND_SOUTH_1983: 260,
        PARLCONST_ENGLAND_MIDLANDS_1983: 100,
        PARLCONST_ENGLAND_NORTH_1983: 163,
        PARLCONST_WALES_1983: 38,
    }
)
DOWNLOADS = (
    ONS_GB,
    PARLCONST_NI_1997,
    *PARLCONST_ENGLAND_WALES_1983,
    PARLCONST_NI_1983,
    SCOTLAND_1983,
)

# parlconst.org's shortened names, and the names the later Westminster maps use. Its 1983
# map has all of these seats but West Tyrone.
NI_SEAT_NAMES: Mapping[str, str] = MappingProxyType(
    {
        "Antrim E": "East Antrim",
        "Antrim N": "North Antrim",
        "Antrim S": "South Antrim",
        "Belfast E": "Belfast East",
        "Belfast N": "Belfast North",
        "Belfast S": "Belfast South",
        "Belfast W": "Belfast West",
        "Down N": "North Down",
        "Down S": "South Down",
        "Fermanagh & S Tyrone": "Fermanagh and South Tyrone",
        "Foyle": "Foyle",
        "Lagan Valley": "Lagan Valley",
        "Londonderry E": "East Londonderry",
        "Newry & Armagh": "Newry and Armagh",
        "Strangford": "Strangford",
        "Tyrone W": "West Tyrone",
        "Ulster Mid": "Mid Ulster",
        "Upper Bann": "Upper Bann",
    }
)

# Names in the 1983 files of England, Wales and Scotland that differ from those in the 1992
# results (``1992election.json``): shortened, misspelt or in another order. A name that is
# in neither this table nor the results stops the build.
GB_SEAT_NAMES_1983: Mapping[str, str] = MappingProxyType(
    {
        "Altrincham & Sale": "Altrincham and Sale",
        "Alyn & Deeside": "Alyn and Deeside",
        "Angus East": "East Angus",
        "Ashton-under-Lyne": "Ashton under Lyne",
        "Barnsley E": "Barnsley East",
        "Barnsley W & Penistone": "Barnsley West and Penistone",
        "Barrow & Furness": "Barrow and Furness",
        "Batley & Spen": "Batley and Spen",
        "Bedfordshire Mid": "Mid Bedfordshire",
        "Bedfordshire N": "North Bedfordshire",
        "Bedfordshire SW": "South West Bedfordshire",
        "Berkshire E": "East Berkshire",
        "Bethnal Green & Stepney": "Bethnal Green and Stepney",
        "Bexhill & Battle": "Bexhill and Battle",
        "Birkendhead": "Birkenhead",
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
        "Birmingham Yardley": "Birmingham, Yardley",
        "Blackpool N": "Blackpool North",
        "Blackpool S": "Blackpool South",
        "Bolton NE": "Bolton North East",
        "Bolton SE": "Bolton South East",
        "Bolton W": "Bolton West",
        "Bournemouth E": "Bournemouth East",
        "Bournemouth W": "Bournemouth West",
        "Bow & Poplar": "Bow and Poplar",
        "Bradford N": "Bradford North",
        "Bradford S": "Bradford South",
        "Bradford W": "Bradford West",
        "Brecon & Radnor": "Brecon and Radnor",
        "Brent E": "Brent East",
        "Brent N": "Brent North",
        "Brent S": "Brent South",
        "Brentford & Isleworth": "Brentford and Isleworth",
        "Brentwood & Ongar": "Brentwood and Ongar",
        "Brigg & Cleethorpes": "Brigg and Cleethorpes",
        "Brighton Kemptown": "Brighton, Kemptown",
        "Brighton Pavilion": "Brighton, Pavilion",
        "Bristol E": "Bristol East",
        "Bristol NW": "Bristol North West",
        "Bristol S": "Bristol South",
        "Bristol W": "Bristol West",
        "Bury N": "Bury North",
        "Bury S": "Bury South",
        "Bury St Edmunds": "Bury St. Edmunds",
        "Cambridgeshire NE": "North East Cambridgeshire",
        "Cambridgeshire SE": "South East Cambridgeshire",
        "Cambridgeshire SW": "South West Cambridgeshire",
        "Cannock & Burntwood": "Cannock and Burntwood",
        "Cardiff N": "Cardiff North",
        "Cardiff S & Penarth": "Cardiff South and Penarth",
        "Cardiff W": "Cardiff West",
        "Carshalton & Wallington": "Carshalton and Wallington",
        "Ceredigion & Pembroke N": "Ceredigion and Pembroke North",
        "Chertsey & Walton": "Chertsey and Walton",
        "Chesham & Amersham": "Chesham and Amersham",
        "Cirencester & Tewkesbury": "Cirencester and Tewkesbury",
        "City of London & Westminster S": "City of London and Westminster South",
        "Clwyd NW": "Clwyd North West",
        "Clwyd SW": "Clwyd South West",
        "Colchester N": "Colchester North",
        "Colchester S & Maldon": "South Colchester and Maldon",
        "Cornwall N": "North Cornwall",
        "Cornwall SE": "South East Cornwall",
        "Coventry NE": "Coventry North East",
        "Coventry NW": "Coventry North West",
        "Coventry SE": "Coventry South East",
        "Coventry SW": "Coventry South West",
        "Crewe & Nantwich": "Crewe and Nantwich",
        "Croydon NE": "Croydon North East",
        "Croydon NW": "Croydon North West",
        "Croydon S": "Croydon South",
        "Denton & Reddish": "Denton and Reddish",
        "Derby N": "Derby North",
        "Derby S": "Derby South",
        "Derbyshire NE": "North East Derbyshire",
        "Derbyshire S": "South Derbyshire",
        "Derbyshire W": "West Derbyshire",
        "Devon N": "North Devon",
        "Devon W & Torridge": "Torridge and West Devon",
        "Doncaster N": "Doncaster North",
        "Dorset N": "North Dorset",
        "Dorset S": "South Dorset",
        "Dorset W": "West Dorset",
        "Dudley E": "Dudley East",
        "Dudley W": "Dudley West",
        "Durham N": "North Durham",
        "Durham NW": "North West Durham",
        "Ealing Acton": "Ealing, Acton",
        "Ealing N": "Ealing North",
        "Ealing Southall": "Ealing, Southall",
        "Ellesmere Port & Neston": "Ellesmere Port and Neston",
        "Enfield N": "Enfield North",
        "Enfield Southgate": "Enfield, Southgate",
        "Epsom & Ewell": "Epsom and Ewell",
        "Erith & Crayford": "Erith and Crayford",
        "Feltham & Heston": "Feltham and Heston",
        "Folkestone & Hythe": "Folkestone and Hythe",
        "Gainsborough & Horncastle": "Gainsborough and Horncastle",
        "Gateshead E": "Gateshead East",
        "Glanford & Scunthorpe": "Glanford and Scunthorpe",
        "Gllingham": "Gillingham",
        "Gloucestershire W": "West Gloucestershire",
        "Hackney N & Stoke Newington": "Hackney North and Stoke Newington",
        "Hackney S & Shoreditch": "Hackney South and Shoreditch",
        "Halesowen & Stourbridge": "Halesowen and Stourbridge",
        "Hampshire E": "East Hampshire",
        "Hampshire NW": "North West Hampshire",
        "Hampstead & Highgate": "Hampstead and Highgate",
        "Harrow E": "Harrow East",
        "Harrow W": "Harrow West",
        "Hastings & Rye": "Hastings and Rye",
        "Hayes & Harlington": "Hayes and Harlington",
        "Hendon N": "Hendon North",
        "Hendon S": "Hendon South",
        "Hertford & Stortford": "Hertford and Stortford",
        "Hertfordshire N": "North Hertfordshire",
        "Hertfordshire SW": "South West Hertfordshire",
        "Hertfordshire W": "West Hertfordshire",
        "Heywood & Middleton": "Heywood and Middleton",
        "Holborn & St Pancras": "Holborn and St. Pancras",
        "Hornsey & Wood Green": "Hornsey and Wood Green",
        "Houghton & Washington": "Houghton and Washington",
        "Hull E": "Kingston upon Hull East",
        "Hull N": "Kingston upon Hull North",
        "Hull W": "Kingston upon Hull West",
        "Ilford N": "Ilford North",
        "Ilford S": "Ilford South",
        "Islington N": "Islington North",
        "Islington S & Finsbury": "Islington South and Finsbury",
        "Kent Mid": "Mid Kent",
        "Kingston-upon-Thames": "Kingston upon Thames",
        "Knowsley N": "Knowsley North",
        "Knowsley S": "Knowsley South",
        "Lancashire W": "West Lancashire",
        "Leeds E": "Leeds East",
        "Leeds NE": "Leeds North East",
        "Leeds NW": "Leeds North West",
        "Leeds S & Morley": "Morley and Leeds South",
        "Leeds W": "Leeds West",
        "Leicester E": "Leicester East",
        "Leicester S": "Leicester South",
        "Leicester W": "Leicester West",
        "Leicestershire NW": "North West Leicestershire",
        "Lewisham Deptford": "Lewisham, Deptford",
        "Lewisham E": "Lewisham East",
        "Lewisham W": "Lewisham West",
        "Lindsey E": "East Lindsey",
        "Littleborough & Saddleworth": "Littleborough and Saddleworth",
        "Liverpool Broadgreen": "Liverpool, Broadgreen",
        "Liverpool Garston": "Liverpool, Garston",
        "Liverpool Mossley Hill": "Liverpool, Mossley Hill",
        "Liverpool Riverside": "Liverpool, Riverside",
        "Liverpool Walton": "Liverpool, Walton",
        "Liverpool West Derby": "Liverpool, West Derby",
        "Luton N": "Luton North",
        "Luton S": "Luton South",
        "Manchester Blackley": "Manchester, Blackley",
        "Manchester Gorton": "Manchester, Gorton",
        "Manchester Withington": "Manchester, Withington",
        "Manchester Wythenshawe": "Manchester, Wythenshawe",
        "Merthyr Tydfil & Rhymney": "Merthyr Tydfil and Rhymney",
        "Mitcham & Morden": "Mitcham and Morden",
        "Morecambe & Lunesdale": "Morecambe and Lunesdale",
        "Newcastle-upon-Tyne Central": "Newcastle upon Tyne Central",
        "Newcastle-upon-Tyne E": "Newcastle upon Tyne East",
        "Newcastle-upon-Tyne N": "Newcastle upon Tyne North",
        "Newham NE": "Newham North East",
        "Newham NW": "Newham North West",
        "Newham S": "Newham South",
        "Newport E": "Newport East",
        "Newport W": "Newport West",
        "Norfolk Mid": "Mid Norfolk",
        "Norfolk N": "North Norfolk",
        "Norfolk NW": "North West Norfolk",
        "Norfolk S": "South Norfolk",
        "Norfolk SW": "South West Norfolk",
        "Northampton N": "Northampton North",
        "Northampton S": "Northampton South",
        "Norwich N": "Norwich North",
        "Norwich S": "Norwich South",
        "Nottingham E": "Nottingham East",
        "Nottingham N": "Nottingham North",
        "Nottingham S": "Nottingham South",
        "Old Bexley & Sidcup": "Old Bexley and Sidcup",
        "Oldham Central & Royton": "Oldham Central and Royton",
        "Oldham W": "Oldham West",
        "Oxford E": "Oxford East",
        "Oxford W & Abingdon": "Oxford West and Abingdon",
        "Pembroke": "Pembrokeshire",
        "Penrith & The Border": "Penrith and The Border",
        "Plymouth Devonport": "Plymouth, Devonport",
        "Plymouth Drake": "Plymouth, Drake",
        "Plymouth Sutton": "Plymouth, Sutton",
        "Pontefract & Castleford": "Pontefract and Castleford",
        "Portsmouth N": "Portsmouth North",
        "Portsmouth S": "Portsmouth South",
        "Reading E": "Reading East",
        "Reading W": "Reading West",
        "Ribble S": "South Ribble",
        "Richmond": "Richmond (Yorks)",
        "Richmond & Barnes": "Richmond and Barnes",
        "Romsey & Waterside": "Romsey and Waterside",
        "Rossendale & Darwen": "Rossendale and Darwen",
        "Rugby & Kenilworth": "Rugby and Kenilworth",
        "Rutland & Melton": "Rutland and Melton",
        "Salford E": "Salford East",
        "Sheffield Attercliffe": "Sheffield, Attercliffe",
        "Sheffield Brightside": "Sheffield, Brightside",
        "Sheffield Hallam": "Sheffield, Hallam",
        "Sheffield Heeley": "Sheffield, Heeley",
        "Sheffield Hillborough": "Sheffield, Hillsborough",
        "Shrewsbury & Atcham": "Shrewsbury and Atcham",
        "Shropshire N": "North Shropshire",
        "Skipton & Ripon": "Skipton and Ripon",
        "Somerton & Frome": "Somerton and Frome",
        "Southampton Itchen": "Southampton, Itchen",
        "Southampton Test": "Southampton, Test",
        "Southend E": "Southend East",
        "Southend W": "Southend West",
        "Southwark & Bermondsey": "Southwark and Bermondsey",
        "St Albans": "St. Albans",
        "St Helens N": "St. Helens North",
        "St Helens S": "St. Helens South",
        "St Ives": "St. Ives",
        "Staffordshire Mid": "Mid Staffordshire",
        "Staffordshire S": "South Staffordshire",
        "Staffordshire SE": "South East Staffordshire",
        "Stalybridge & Hyde": "Stalybridge and Hyde",
        "Stamford & Spalding": "Stamford and Spalding",
        "Stockton N": "Stockton North",
        "Stockton S": "Stockton South",
        "Stoke-on-Trent N": "Stoke-on-Trent North",
        "Stoke-on-Trent S": "Stoke-on-Trent South",
        "Suffolk Central": "Central Suffolk",
        "Suffolk S": "South Suffolk",
        "Sunderland N": "Sunderland North",
        "Sunderland S": "Sunderland South",
        "Surrey E": "East Surrey",
        "Surrey NW": "North West Surrey",
        "Surrey SW": "South West Surrey",
        "Sussex Mid": "Mid Sussex",
        "Sutton & Cheam": "Sutton and Cheam",
        "Swansea E": "Swansea East",
        "Swansea W": "Swansea West",
        "Thanet N": "North Thanet",
        "Thanet S": "South Thanet",
        "Tonbridge & Malling": "Tonbridge and Malling",
        "Walsall N": "Walsall North",
        "Walsall S": "Walsall South",
        "Wanstead & Woodford": "Wanstead and Woodford",
        "Warley E": "Warley East",
        "Warley W": "Warley West",
        "Warrington N": "Warrington North",
        "Warrington S": "Warrington South",
        "Warwick & Leamington": "Warwick and Leamington",
        "Warwickshire N": "North Warwickshire",
        "West Bromwich E": "West Bromwich East",
        "West Bromwich W": "West Bromwich West",
        "Westminster N": "Westminster North",
        "Westmorland & Lonsdale": "Westmorland and Lonsdale",
        "Weston-super-Mare": "Weston-Super-Mare",
        "Wiltshire N": "North Wiltshire",
        "Windsor & Maidenhead": "Windsor and Maidenhead",
        "Wirral S": "Wirral South",
        "Wirral W": "Wirral West",
        "Wolverhampton SE": "Wolverhampton South East",
        "Wolverhampton SW": "Wolverhampton South West",
        "Wolverhmapton NE": "Wolverhampton North East",
        "Worcestershire Mid": "Mid Worcestershire",
        "Worcestershire S": "South Worcestershire",
    }
)

# ONS names that differ between the two files for a seat that didn't change, and the
# spelling to use: the one in the 2001 file and on the 2010 map.
GB_NAME_CORRECTIONS: Mapping[str, str] = MappingProxyType(
    {"South Holland and the Deepings": "South Holland and The Deepings"}
)


# Before 1992 two seats of 1983 became three. Buckingham is one of them both times: it lost
# some wards to Milton Keynes South West.
OLD_MILTON_KEYNES = "Milton Keynes"
BUCKINGHAM = "Buckingham"
NORTH_EAST_MILTON_KEYNES = "North East Milton Keynes"
MILTON_KEYNES_SOUTH_WEST = "Milton Keynes South West"

SCOTLAND_1983_SHAPEFILE = "UK_Parliament_3rd_constituencies.shp"
SCOTLAND_1983_SEATS = 72
FILENAME_1992 = "constituencies-1992.json"

# The tables from here to ``STRAIGHT_CUTS`` make a map look like the 2010 one
# (``650map.json``). They hold places and shifts in degrees, not one map's shapes, so they
# serve every map. All are longitude first.


@dataclass(frozen=True)
class IslandShift:
    """Islands to draw away from where they are: those between two latitudes."""

    name: str
    south: float
    north: float
    shift: tuple[float, float]


@dataclass(frozen=True)
class Water:
    """A stretch of water the 2010 map leaves empty.

    It is what the 2010 seats don't cover inside ``window``, and ``inside`` picks it out
    from any other gap there.
    """

    name: str
    window: Polygon
    inside: Point


@dataclass(frozen=True)
class StraightCut:
    """A line to end one seat at. What lies to the left, going from start to end, goes."""

    seat: str
    start: tuple[float, float]
    end: tuple[float, float]


# The 2010 map draws Orkney and Shetland off Aberdeenshire, closer together than they are.
# Each shift is the distance between the centres of that group's main islands on the 2010
# map and in the ONS file; islands of one group agree to about 0.02 degrees.
SHIFTED_SEAT = "Orkney and Shetland"
ISLAND_SHIFTS = (
    IslandShift("Orkney", 58.6, 59.45, (3.10, -1.825)),
    IslandShift("Shetland", 59.7, 61.0, (1.955, -2.205)),
)
# Islands the 2010 map leaves out, and which can't be kept here. Fair Isle lies between
# the two groups and would land on Orkney if it moved with Shetland. North Rona, far north
# of Lewis, would make the map taller, and so draw the whole of the UK smaller.
OMITTED_ISLANDS: Mapping[str, Polygon] = MappingProxyType(
    {
        "Fair Isle": box(-1.75, 59.47, -1.5, 59.6),
        "North Rona": box(-5.95, 59.05, -5.7, 59.2),
    }
)

# parlconst.org draws seats across both loughs. Strangford Lough's window ends at its
# mouth, between Ballyquintin Point and Killard Point.
WATERS = (
    Water("Lough Neagh", box(-6.7, 54.4, -6.15, 54.8), Point(-6.41, 54.61)),
    Water(
        "Strangford Lough",
        Polygon(
            [
                (-5.73, 54.6),
                (-5.5, 54.6),
                (-5.496, 54.331),
                (-5.52, 54.31),
                (-5.55, 54.31),
                (-5.73, 54.36),
            ]
        ),
        Point(-5.6, 54.47),
    ),
)

# Bristol's boundary, and so the ONS outline, runs 30 km down the Severn to the Holms. The
# cut is the 2010 map's coast: from the mouth of the Avon to where Northavon begins.
STRAIGHT_CUTS = (
    StraightCut("Bristol North West", (-2.7208, 51.5021), (-2.7018, 51.5232)),
)

# 1992 has steps of its own, so it isn't one of these.
RECIPES: Mapping[int, MapRecipe] = MappingProxyType(
    {
        1997: MapRecipe(1997, "PCON_DEC_2001_GB_BFE.shp", "PCON01NM", 641),
        2005: MapRecipe(2005, "PCON_DEC_2005_GB_BFE.shp", "PCON05NM", 628),
    }
)


def check_url(url: str) -> str:
    """Return ``url`` if it is https on a known host, otherwise raise ``ValueError``."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"refusing to fetch {url!r}: not https on a known host")
    return url
