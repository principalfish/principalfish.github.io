"""Sources for the Westminster maps used before 2010.

``build_constituency_topojson.py`` reads these tables to build two maps:

* 1997: 659 seats, used by the 1997 and 2001 elections.
* 2005: 646 seats, used by the 2005 election only. Scotland went from 72 seats to 59;
  the rest of the map is the 1997 one.

Great Britain comes from the Office for National Statistics, whose December 2001 and
December 2005 files share one zip. They cover the "extent of the realm", which runs to
the low water mark, so estuaries and tidal flats belong to the seats beside them.
Northern Ireland, which kept its 18 seats throughout, is in neither file and comes from
parlconst.org's 1997 map. That one is a reconstruction, not an official file.

Licences and the credits they ask for:

* ONS: Open Government Licence v3.0. "Source: Office for National Statistics licensed
  under the Open Government Licence v.3.0" and "Contains OS data © Crown copyright and
  database right [year]".
* parlconst.org: CC BY 4.0, crediting parlconst.org as the source. Its own base is
  Ordnance Survey and Ordnance Survey of Northern Ireland data.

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

ALLOWED_HOSTS = frozenset({"www.arcgis.com", "umap.openstreetmap.fr"})


@dataclass(frozen=True)
class Download:
    """One raw file: where it comes from, what to call it and what it must contain."""

    filename: str
    url: str
    sha256: str


@dataclass(frozen=True)
class MapRecipe:
    """What one map is built from."""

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
DOWNLOADS = (ONS_GB, PARLCONST_NI_1997)

# parlconst.org's shortened names, and the names the later Westminster maps use.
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

# ONS names that differ between the two files for a seat that didn't change, and the
# spelling to use: the one in the 2001 file and on the 2010 map.
GB_NAME_CORRECTIONS: Mapping[str, str] = MappingProxyType(
    {"South Holland and the Deepings": "South Holland and The Deepings"}
)

# The rest of these tables make a map look like the 2010 one (``650map.json``). They hold
# places and shifts in degrees, not one map's shapes, so they serve every map. All are
# longitude first.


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
