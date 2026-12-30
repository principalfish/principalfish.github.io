"""Build the Westminster maps used before 2010 from the published boundary files.

Writes three maps into ``inputs/westminster``. See ``constituency_sources.py`` for where
the shapes come from and what they may be used for.

* ``constituencies-1992.json``: 651 seats, the 1992 election.
* ``constituencies-1997.json``: 659 seats, the 1997 and 2001 elections.
* ``constituencies-2005.json``: 646 seats, the 2005 election.

For each map this script:
    1. checks every raw download against its recorded SHA-256,
    2. converts the Great Britain shapefile to WGS84 GeoJSON via ``ogr2ogr``,
    3. gives each seat its full name and joins on Northern Ireland,
    4. repairs invalid outlines,
    5. gives the map the look of the 2010 one (``650map.json``): Orkney and Shetland off
       Aberdeenshire, Lough Neagh and Strangford Lough left as water, and Bristol North
       West ending at the coast,
    6. gives each seat the region that covers most of it on the 2010 map,
    7. drops islands under ``MIN_ISLAND_AREA``, simplifies and writes TopoJSON (object
       name "map", properties ``name`` and ``region``) via ``mapshaper``.

The 1992 map joins more sources, so between steps 4 and 6 it also:
    * replaces Milton Keynes and Buckingham with the three seats of 1992,
    * fits Great Britain to the outline the 1997 map has, once that has the look of the
      2010 one: the sea is trimmed off, and gaps are given to the seats beside them,
    * checks that the seats are those of the 1992 results.

Needs ``ogr2ogr`` (GDAL) and ``mapshaper`` on the PATH. The committed files were built
with GDAL 3.12.2 and mapshaper 0.7.101; another version may simplify slightly differently.

Usage (from ``data/``):
    # download what is missing into DIR (about 210 MB), then build all maps
    python importers/results/westminster/geometry/build_constituency_topojson.py \
        --fetch DIR
    # build one map from files already in DIR, without the network
    python importers/results/westminster/geometry/build_constituency_topojson.py \
        --raw DIR --year 2005
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from shapely import clip_by_rect, set_precision
from shapely.affinity import translate
from shapely.geometry import Polygon, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely.validation import make_valid

from importers.results.westminster.geometry import constituency_sources as sources
from importers.results.westminster.import_topojson import decode_topojson

Feature = dict[str, Any]

INPUTS_DIR = Path(__file__).resolve().parents[4] / "inputs" / "westminster"
REGION_MAP = INPUTS_DIR / "650map.json"
RESULTS_1992 = INPUTS_DIR / "1992election.json"

# The sources hold thousands of rocks and skerries. An island smaller than this is left
# out. A larger one gets a shape of its own however hard the coast is simplified, but one
# lying close inshore can still be swallowed when the coast around it is straightened.
# That can change its seat: Carna in Loch Sunart (2.1 square km), which the 2005 file
# puts in Inverness, Nairn, Badenoch and Strathspey, is drawn as part of the Ross, Skye
# and Lochaber mainland around it.
MIN_ISLAND_AREA = "0.5km2"
# How coarse a seat's outline may be, in metres: 8% of the seat's width, within limits. One
# setting for the whole map would leave city seats as four-sided boxes while spending most
# of the points on the coast. The numbers were chosen so that a map is about as big as
# those the site already serves (170 to 210 KB).
SIMPLIFY_INTERVAL = "Math.min(1500, Math.max(300, Math.sqrt(this.area) * 0.08))"
# Steps across the map's width and height. The map is 9 degrees tall, so one step is about
# 50 m north to south, much the same as on the 2010 map (60 m).
QUANTIZATION = 20000
# Cutting one shape out of another where their outlines run close together can leave
# scraps. One smaller than this, in square degrees (about 0.7 square km), is dropped.
MIN_SCRAP = 1e-4
# When seats are fitted to another map's outline, gaps smaller than this are left for
# mapshaper to close. In square degrees: about 700 square metres.
MIN_GAP = 1e-7
# Corners of the 1992 seats are rounded to this, in degrees: about 0.1 m. Without it the
# borders of different sources run so close together that mapshaper takes some for one
# another, and gave the whole of Buckingham to Daventry.
CORNER_GRID = 1e-6
# How far round a gap to look for the seats beside it, in degrees: about 1 m.
GAP_MARGIN = 1e-5
# How far a seat's drawn area may be from its real one, as a share of it. Simplifying and
# dropping rocks change one by 10% at most.
MAX_AREA_CHANGE = 0.25
# Below this share of a seat's covered area, its region is worth a look by eye.
CLEAR_REGION_SHARE = 0.9


def verify_download(path: Path, download: sources.Download) -> Path:
    """Return ``path`` if its SHA-256 is the recorded one.

    Raises:
        FileNotFoundError: if the file isn't there.
        ValueError: if its contents differ from the version that was checked.
    """
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found: --fetch downloads it")
    with path.open("rb") as handle:
        actual = hashlib.file_digest(handle, "sha256").hexdigest()
    if actual != download.sha256:
        raise ValueError(
            f"{path.name}: SHA-256 is {actual}, expected {download.sha256}. The "
            "published file may have changed; look at the difference before using it"
        )
    return path


def fetch(download: sources.Download, dest_dir: Path) -> Path:
    """Download one raw file into ``dest_dir`` unless it is there, and verify it.

    The file gets its final name only once its hash is right, so an interrupted or
    altered download is never mistaken for a good one.
    """
    path = dest_dir / download.filename
    if not path.exists():
        sources.check_url(download.url)
        dest_dir.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(
            download.url, headers={"User-Agent": "election-maps-build"}
        )
        part = path.with_name(path.name + ".part")
        with urllib.request.urlopen(request, timeout=120) as response:
            # A redirect must stay on a known host over https.
            sources.check_url(response.geturl())
            part.write_bytes(response.read())
        verify_download(part, download)
        part.replace(path)
    return verify_download(path, download)


def repair(geometry: BaseGeometry) -> BaseGeometry:
    """Return ``geometry`` as valid polygons, without the stray lines repair can leave."""
    valid = make_valid(geometry)
    if valid.geom_type in ("Polygon", "MultiPolygon"):
        return valid
    return unary_union(
        [
            part
            for part in getattr(valid, "geoms", [])
            if part.geom_type in ("Polygon", "MultiPolygon")
        ]
    )


def _seat(name: str, geometry: Mapping[str, Any] | None) -> Feature:
    repaired = repair(shape(geometry)) if geometry else None
    if repaired is None or repaired.is_empty:
        raise ValueError(f"{name}: no shape")
    return {
        "type": "Feature",
        "properties": {"name": name},
        "geometry": mapping(repaired),
    }


def gb_seats(geojson: Mapping[str, Any], name_field: str) -> list[Feature]:
    """Return the Great Britain seats under their ONS names, spelled alike on each map.

    The 2001 file writes "&" in Scottish names where the 2005 file and the site's other
    maps write "and", so "&" is spelled out. ``GB_NAME_CORRECTIONS`` holds the rest.
    """
    seats: list[Feature] = []
    for feature in geojson["features"]:
        name = str(feature["properties"][name_field]).replace(" & ", " and ")
        name = sources.GB_NAME_CORRECTIONS.get(name, name)
        seats.append(_seat(name, feature["geometry"]))
    return seats


def ni_seats(geojson: Mapping[str, Any]) -> list[Feature]:
    """Return the Northern Ireland seats, their shortened names written out in full.

    Raises:
        ValueError: if a name isn't in ``NI_SEAT_NAMES``.
    """
    seats: list[Feature] = []
    for feature in geojson["features"]:
        short = feature["properties"].get("Name")
        if short not in sources.NI_SEAT_NAMES:
            raise ValueError(f"unknown Northern Ireland seat name: {short!r}")
        seats.append(_seat(sources.NI_SEAT_NAMES[short], feature["geometry"]))
    return seats


def seats_1983(
    geojson: Mapping[str, Any], results: Collection[str], expected: int
) -> list[Feature]:
    """Return seats of England, Wales or Scotland under their names in the 1992 results.

    Raises:
        ValueError: on a missing or extra seat, or a name that isn't in the results once
            ``GB_SEAT_NAMES_1983`` has been applied.
    """
    seats: list[Feature] = []
    for feature in geojson["features"]:
        raw_name = feature["properties"].get("Name")
        name = sources.GB_SEAT_NAMES_1983.get(raw_name, raw_name)
        if name not in results and name != sources.OLD_MILTON_KEYNES:
            raise ValueError(f"unknown 1983 seat name: {raw_name!r}")
        seats.append(_seat(name, feature["geometry"]))
    if len(seats) != expected:
        raise ValueError(f"expected {expected} seats of 1983, found {len(seats)}")
    return seats


def join_seats(
    gb: Sequence[Feature], ni: Sequence[Feature], expected_gb: int
) -> list[Feature]:
    """Join the two sources into one set of seats, in name order.

    Each source is counted by itself, so a seat missing from one can't be hidden by an
    extra one in the other.

    Raises:
        ValueError: on a missing or extra seat in either source, or a repeated name.
    """
    for label, seats, expected in (
        ("Great Britain", gb, expected_gb),
        ("Northern Ireland", ni, len(sources.NI_SEAT_NAMES)),
    ):
        if len(seats) != expected:
            raise ValueError(f"{label}: expected {expected} seats, found {len(seats)}")
    joined = sorted([*gb, *ni], key=lambda seat: str(seat["properties"]["name"]))
    counts = Counter(seat["properties"]["name"] for seat in joined)
    repeated = [name for name, count in counts.items() if count > 1]
    if repeated:
        raise ValueError(f"duplicate seat names: {repeated}")
    return joined


def load_region_shapes(path: Path = REGION_MAP) -> list[tuple[str, BaseGeometry]]:
    """Return the region and shape of every seat on the 2010 map."""
    topology = json.loads(path.read_text(encoding="utf-8"))
    return [
        (feature["properties"]["region"], repair(shape(feature["geometry"])))
        for feature in decode_topojson(topology, "map")
    ]


def _parts(geometry: BaseGeometry) -> list[BaseGeometry]:
    return list(getattr(geometry, "geoms", [geometry]))


def _without_scraps(geometry: BaseGeometry) -> list[BaseGeometry]:
    return [part for part in _parts(geometry) if part.area >= MIN_SCRAP]


def _reshape(seat: Feature, geometry: BaseGeometry) -> Feature:
    """Return ``seat`` with a new shape."""
    name = seat["properties"]["name"]
    return {**seat, "geometry": _seat(name, mapping(geometry))["geometry"]}


def shift_islands(seats: Sequence[Feature]) -> list[Feature]:
    """Draw Orkney and Shetland where ``ISLAND_SHIFTS`` puts them, leaving some isles out.

    Raises:
        ValueError: if the seat is missing, or has a part in none of the groups.
    """
    if sources.SHIFTED_SEAT not in {seat["properties"]["name"] for seat in seats}:
        raise ValueError(f"no seat called {sources.SHIFTED_SEAT}")
    result: list[Feature] = []
    for seat in seats:
        geometry = shape(seat["geometry"])
        parts = [
            part
            for part in _parts(geometry)
            if not any(area.contains(part) for area in sources.OMITTED_ISLANDS.values())
        ]
        changed = len(parts) < len(_parts(geometry))
        if seat["properties"]["name"] == sources.SHIFTED_SEAT:
            parts = [_shift_island(part) for part in parts]
            changed = True
        result.append(_reshape(seat, unary_union(parts)) if changed else seat)
    return result


def _shift_island(island: BaseGeometry) -> BaseGeometry:
    latitude = island.centroid.y
    for group in sources.ISLAND_SHIFTS:
        if group.south <= latitude < group.north:
            return translate(island, *group.shift)
    raise ValueError(
        f"{sources.SHIFTED_SEAT}: an island at latitude {latitude:.2f} is in no group"
    )


def water_shapes(region_shapes: Sequence[tuple[str, BaseGeometry]]) -> BaseGeometry:
    """Return the ``WATERS`` as the 2010 map's seats leave them.

    Raises:
        ValueError: if the 2010 map has land where a water should be.
    """
    land = unary_union([region_shape for _, region_shape in region_shapes])
    found: list[BaseGeometry] = []
    for water in sources.WATERS:
        gaps = _parts(water.window.difference(land))
        inside = [gap for gap in gaps if gap.contains(water.inside)]
        if not inside:
            raise ValueError(f"{water.name}: not water on the 2010 map")
        found += inside
    return unary_union(found)


def cut_water(seats: Sequence[Feature], water: BaseGeometry) -> list[Feature]:
    """Take ``water`` out of every seat it touches, along with any scraps of shore."""
    result: list[Feature] = []
    for seat in seats:
        geometry = shape(seat["geometry"])
        if not geometry.intersects(water):
            result.append(seat)
            continue
        kept: list[BaseGeometry] = []
        for part in _parts(geometry):
            if part.intersects(water):
                kept += _without_scraps(part.difference(water))
            else:
                kept.append(part)
        result.append(_reshape(seat, unary_union(kept)))
    return result


def cut_straight(seats: Sequence[Feature]) -> list[Feature]:
    """End each seat in ``STRAIGHT_CUTS`` at its line, leaving every other seat alone.

    Raises:
        ValueError: if a seat to cut is missing.
    """
    cuts = {cut.seat: cut for cut in sources.STRAIGHT_CUTS}
    missing = sorted(cuts.keys() - {seat["properties"]["name"] for seat in seats})
    if missing:
        raise ValueError(f"no seat to cut called {', '.join(missing)}")
    result: list[Feature] = []
    for seat in seats:
        cut = cuts.get(seat["properties"]["name"])
        if cut is None:
            result.append(seat)
            continue
        (x0, y0), (x1, y1) = cut.start, cut.end
        # The line, made far longer than any seat, with a square on its left side.
        reach = 5 / ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        dx, dy = (x1 - x0) * reach, (y1 - y0) * reach
        left = Polygon(
            [
                (x0 - dx, y0 - dy),
                (x1 + dx, y1 + dy),
                (x1 + dx - dy, y1 + dy + dx),
                (x0 - dx - dy, y0 - dy + dx),
            ]
        )
        result.append(_reshape(seat, shape(seat["geometry"]).difference(left)))
    return result


def match_2010_look(
    seats: Sequence[Feature], region_shapes: Sequence[tuple[str, BaseGeometry]]
) -> list[Feature]:
    """Return ``seats`` with islands, loughs and the Severn drawn as on the 2010 map."""
    return cut_straight(cut_water(shift_islands(seats), water_shapes(region_shapes)))


def fill_gaps(seats: Sequence[Feature], areas: Iterable[BaseGeometry]) -> list[Feature]:
    """Give whatever ``seats`` leave uncovered in ``areas`` to the seats beside it.

    Each piece goes whole to the seat along most of its edge, or to the nearest one if it
    touches none. A piece never runs from one area into the next, so a long strip of shore
    is shared out rather than given to one seat.
    """
    shapes = [shape(seat["geometry"]) for seat in seats]
    tree = STRtree(shapes)
    gained: dict[int, list[BaseGeometry]] = defaultdict(list)
    for area in areas:
        over = [shapes[i] for i in tree.query(area, predicate="intersects")]
        for piece in _parts(repair(area.difference(unary_union(over)))):
            if piece.area >= MIN_GAP:
                gained[_seat_beside(piece, shapes, tree)].append(piece)
    return [
        _reshape(seat, unary_union([shapes[i], *gained[i]])) if i in gained else seat
        for i, seat in enumerate(seats)
    ]


def _seat_beside(gap: BaseGeometry, shapes: list[BaseGeometry], tree: STRtree) -> int:
    around = gap.buffer(GAP_MARGIN)
    beside = [int(i) for i in tree.query(around, predicate="intersects")]
    if not beside:
        return int(tree.nearest(gap))

    def shared(i: int) -> float:
        # Cut down first: a whole seat has tens of thousands of corners.
        nearby = repair(clip_by_rect(shapes[i], *around.bounds))
        return float(around.intersection(nearby).area)

    return max(beside, key=shared) if len(beside) > 1 else beside[0]


def fit_to_outline(
    seats: Sequence[Feature], outline: Sequence[Feature]
) -> list[Feature]:
    """Make ``seats`` cover what the seats of ``outline`` cover: no more and no less.

    Raises:
        ValueError: if a seat is wholly outside the outline.
    """
    areas = [shape(seat["geometry"]) for seat in outline]
    tree = STRtree(areas)
    trimmed: list[Feature] = []
    for seat in seats:
        geometry = shape(seat["geometry"])
        # Joined up first, so that the borders within the outline leave no marks.
        land = unary_union(
            [areas[i] for i in tree.query(geometry, predicate="intersects")]
        )
        trimmed.append(_reshape(seat, geometry.intersection(land)))
    return fill_gaps(trimmed, areas)


def round_corners(seats: Sequence[Feature]) -> list[Feature]:
    """Move every corner to ``CORNER_GRID``, so that borders shared by two seats meet."""
    return [
        _reshape(seat, set_precision(shape(seat["geometry"]), CORNER_GRID))
        for seat in seats
    ]


def rebuild_milton_keynes(
    seats: Sequence[Feature], ons: Sequence[Feature]
) -> list[Feature]:
    """Replace Milton Keynes and Buckingham of 1983 with the three seats of 1992.

    The two new seats come from ``ons``, and Buckingham loses what is now in Milton Keynes
    South West. The sources differ by slivers, so the new seats are kept within the two
    old ones and whatever is left of those is shared out: no other seat changes.

    Raises:
        KeyError: if a seat is missing from either set.
    """
    old = {seat["properties"]["name"]: shape(seat["geometry"]) for seat in seats}
    new = {seat["properties"]["name"]: shape(seat["geometry"]) for seat in ons}
    milton_keynes = old[sources.OLD_MILTON_KEYNES]
    buckingham = old[sources.BUCKINGHAM]
    both = unary_union([milton_keynes, buckingham])
    south_west = new[sources.MILTON_KEYNES_SOUTH_WEST].intersection(both)
    north_east = new[sources.NORTH_EAST_MILTON_KEYNES].intersection(milton_keynes)
    three = {
        sources.BUCKINGHAM: buckingham.difference(south_west),
        sources.MILTON_KEYNES_SOUTH_WEST: south_west,
        sources.NORTH_EAST_MILTON_KEYNES: north_east,
    }
    rebuilt = [
        _seat(name, mapping(unary_union(_without_scraps(geometry))))
        for name, geometry in three.items()
    ]
    replaced = (sources.OLD_MILTON_KEYNES, sources.BUCKINGHAM)
    kept = [seat for seat in seats if seat["properties"]["name"] not in replaced]
    return [*kept, *fill_gaps(rebuilt, [both])]


def check_seats_match_results(
    seats: Sequence[Feature], results: Collection[str]
) -> None:
    """Raise ``ValueError`` unless there is one seat for every result, and no other."""
    counts = Counter(str(seat["properties"]["name"]) for seat in seats)
    wrong = {
        "without a result": sorted(counts.keys() - set(results)),
        "without a seat": sorted(set(results) - counts.keys()),
        "repeated": sorted(name for name, count in counts.items() if count > 1),
    }
    if any(wrong.values()):
        raise ValueError(
            "; ".join(f"{label}: {names}" for label, names in wrong.items() if names)
        )


def assign_regions(
    seats: Sequence[Feature], region_shapes: Sequence[tuple[str, BaseGeometry]]
) -> dict[str, float]:
    """Set each seat's ``region`` to the one that covers most of it.

    Args:
        seats: Seats to update in place.
        region_shapes: Region and shape pairs; a region may be split over many shapes.

    Returns:
        Seat name -> the chosen region's share of the seat's covered area, for the seats
        where that is under ``CLEAR_REGION_SHARE``.

    Raises:
        ValueError: if a seat has no region over it.
    """
    regions = [region for region, _ in region_shapes]
    shapes = [region_shape for _, region_shape in region_shapes]
    tree = STRtree(shapes)
    unclear: dict[str, float] = {}
    for seat in seats:
        name = seat["properties"]["name"]
        geometry = shape(seat["geometry"])
        # Shares are of one seat's own area, so square degrees do as well as square km.
        covered: Counter[str] = Counter()
        for index in tree.query(geometry, predicate="intersects"):
            covered[regions[index]] += geometry.intersection(shapes[index]).area
        total = sum(covered.values())
        if total == 0:
            raise ValueError(f"{name}: no region covers it")
        region, area = covered.most_common(1)[0]
        if area / total < CLEAR_REGION_SHARE:
            unclear[name] = area / total
        seat["properties"]["region"] = region
    return unclear


def shapefile_to_geojson(zip_path: Path, shapefile: str, out: Path) -> dict[str, Any]:
    """Convert a shapefile inside ``zip_path`` to WGS84 GeoJSON and return it parsed."""
    subprocess.run(
        [
            "ogr2ogr",
            "-f",
            "GeoJSON",
            "-t_srs",
            "EPSG:4326",
            str(out),
            f"/vsizip/{zip_path.resolve()}/{shapefile}",
        ],
        check=True,
    )
    data: dict[str, Any] = json.loads(out.read_text(encoding="utf-8"))
    return data


def build_topojson(seats: Sequence[Feature], out_path: Path) -> None:
    """Write ``seats`` as simplified TopoJSON (object name "map") using ``mapshaper``.

    Simplification keeps at least one ring of every feature. Seats are split into their
    separate parts for that step and joined up again after it, so islands over
    ``MIN_ISLAND_AREA`` are kept too, not just the largest part of each seat. The
    exception is an island so close inshore that the simplified coast covers it: joining
    up the parts then merges it into the seat on that coast.
    """
    with tempfile.TemporaryDirectory() as tmp:
        joined = Path(tmp) / "seats.geojson"
        joined.write_text(
            json.dumps({"type": "FeatureCollection", "features": list(seats)}),
            encoding="utf-8",
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "mapshaper",
                str(joined),
                "-clean",
                "-filter-islands",
                f"min-area={MIN_ISLAND_AREA}",
                "-explode",
                "-simplify",
                "variable",
                f"interval={SIMPLIFY_INTERVAL}",
                "keep-shapes",
                "-dissolve",
                "fields=name",
                "copy-fields=region",
                "-rename-layers",
                "map",
                "-o",
                "format=topojson",
                f"quantization={QUANTIZATION}",
                str(out_path),
            ],
            check=True,
        )


def check_built_map(path: Path, seats: Sequence[Feature]) -> None:
    """Check that every seat came through the writing of the map.

    Raises:
        ValueError: if a seat was lost or emptied, or if its area changed by more than
            ``MAX_AREA_CHANGE``, as when one seat is drawn over another.
    """
    topology = json.loads(path.read_text(encoding="utf-8"))
    drawn = {
        feature["properties"]["name"]: shape(feature["geometry"]).area
        for feature in decode_topojson(topology, "map")
    }
    real = {seat["properties"]["name"]: shape(seat["geometry"]).area for seat in seats}
    lost = sorted(name for name in real if not drawn.get(name))
    if lost:
        raise ValueError(f"{path.name}: seats lost in simplification: {lost}")
    changed = sorted(
        name
        for name, area in real.items()
        if abs(drawn[name] / area - 1) > MAX_AREA_CHANGE
    )
    if changed:
        raise ValueError(f"{path.name}: seats drawn at the wrong size: {changed}")


def _verified(raw_dir: Path, download: sources.Download) -> Path:
    return verify_download(raw_dir / download.filename, download)


def _read_shapefile(zip_path: Path, shapefile: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        return shapefile_to_geojson(zip_path, shapefile, Path(tmp) / "seats.json")


def _read_json(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _write_map(
    seats: Sequence[Feature],
    region_shapes: Sequence[tuple[str, BaseGeometry]],
    out_path: Path,
) -> dict[str, float]:
    """Set the seats' regions, write the map, check it and return the unclear regions.

    The map gets its final name only once it passes, so a failed build leaves the map
    already at ``out_path`` as it was.
    """
    unclear = assign_regions(seats, region_shapes)
    part = out_path.with_name(f"{out_path.stem}.part{out_path.suffix}")
    try:
        build_topojson(seats, part)
        check_built_map(part, seats)
        part.replace(out_path)
    finally:
        part.unlink(missing_ok=True)
    return unclear


def build_map(
    recipe: sources.MapRecipe, raw_dir: Path, out_path: Path
) -> tuple[list[Feature], dict[str, float]]:
    """Build one map from 1997 on from the raw files in ``raw_dir``.

    Returns:
        The seats before simplification, and the unclear regions from :func:`assign_regions`.
    """
    gb_zip = _verified(raw_dir, sources.ONS_GB)
    ni_path = _verified(raw_dir, sources.PARLCONST_NI_1997)
    gb = _read_shapefile(gb_zip, recipe.gb_shapefile)
    seats = join_seats(
        gb_seats(gb, recipe.gb_name_field),
        ni_seats(_read_json(ni_path)),
        recipe.gb_seats,
    )
    region_shapes = load_region_shapes()
    seats = match_2010_look(seats, region_shapes)
    return seats, _write_map(seats, region_shapes, out_path)


def build_1992_map(
    raw_dir: Path, out_path: Path
) -> tuple[list[Feature], dict[str, float]]:
    """Build the 1992 map from the raw files in ``raw_dir``.

    Returns:
        As :func:`build_map`.
    """
    recipe = sources.RECIPES[1997]
    ons_zip = _verified(raw_dir, sources.ONS_GB)
    scotland_zip = _verified(raw_dir, sources.SCOTLAND_1983)
    ni_path = _verified(raw_dir, sources.PARLCONST_NI_1983)
    england_wales_paths = {
        _verified(raw_dir, download): count
        for download, count in sources.PARLCONST_ENGLAND_WALES_1983.items()
    }
    results = _read_json(RESULTS_1992).keys()
    region_shapes = load_region_shapes()

    ons = gb_seats(_read_shapefile(ons_zip, recipe.gb_shapefile), recipe.gb_name_field)
    # The outline moves with its islands, so the seats' islands must have moved too.
    ons = match_2010_look(ons, region_shapes)
    assign_regions(ons, region_shapes)
    # Fitted apart, so that a gap on the border goes to a seat on its own side of it.
    scottish = [seat for seat in ons if seat["properties"]["region"] == "scotland"]
    others = [seat for seat in ons if seat["properties"]["region"] != "scotland"]

    scotland = fit_to_outline(
        shift_islands(
            seats_1983(
                _read_shapefile(scotland_zip, sources.SCOTLAND_1983_SHAPEFILE),
                results,
                sources.SCOTLAND_1983_SEATS,
            )
        ),
        scottish,
    )
    england_wales = [
        seat
        for path, count in england_wales_paths.items()
        for seat in seats_1983(_read_json(path), results, count)
    ]
    england_wales = fit_to_outline(rebuild_milton_keynes(england_wales, ons), others)
    # These need no trimming: their outline is the one the 1997 map has.
    northern_ireland = cut_water(
        ni_seats(_read_json(ni_path)), water_shapes(region_shapes)
    )
    seats = sorted(
        [*scotland, *england_wales, *northern_ireland],
        key=lambda seat: str(seat["properties"]["name"]),
    )
    seats = round_corners(seats)
    check_seats_match_results(seats, results)
    return seats, _write_map(seats, region_shapes, out_path)


def main() -> None:
    """CLI entry point: raw downloads -> joined seats with regions -> TopoJSON."""
    years = sorted([1992, *sources.RECIPES])
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    folder = parser.add_mutually_exclusive_group(required=True)
    folder.add_argument(
        "--fetch",
        type=Path,
        metavar="DIR",
        help="Download missing raw files into DIR, then build. Keep DIR outside the repo",
    )
    folder.add_argument(
        "--raw", type=Path, metavar="DIR", help="Build from raw files already in DIR"
    )
    parser.add_argument(
        "--year",
        type=int,
        choices=years,
        help="Build this map only (default: all)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=INPUTS_DIR,
        help="Where to write the maps (default: inputs/westminster)",
    )
    args = parser.parse_args()

    raw_dir: Path = args.raw or args.fetch
    if args.fetch is not None:
        for download in sources.DOWNLOADS:
            fetch(download, raw_dir)
    for year in [args.year] if args.year else years:
        if year == 1992:
            out_path = args.out_dir / sources.FILENAME_1992
            seats, unclear = build_1992_map(raw_dir, out_path)
        else:
            recipe = sources.RECIPES[year]
            out_path = args.out_dir / recipe.filename
            seats, unclear = build_map(recipe, raw_dir, out_path)
        print(f"Wrote {len(seats)} seats to {out_path}")
        for region, count in sorted(
            Counter(seat["properties"]["region"] for seat in seats).items()
        ):
            print(f"  {region}: {count}")
        for name, share in sorted(unclear.items(), key=lambda item: item[1]):
            print(f"  {name}: only {share:.0%} in its region, check it")


if __name__ == "__main__":
    main()
