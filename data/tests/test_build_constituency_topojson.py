"""Tests for the builder of the pre-2010 Westminster maps, and the maps it wrote."""

from __future__ import annotations

import hashlib
import io
import json
import math
import shutil
import subprocess
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from shapely.geometry import Point, box, mapping, shape
from shapely.ops import unary_union
from shapely.validation import make_valid

from export.serialize import compact_json
from importers.results.westminster.geometry import (
    build_constituency_topojson as builder,
    constituency_sources as sources,
)
from importers.results.westminster.import_topojson import (
    REGION_DISPLAY_NAMES,
    decode_topojson,
)

NAME_FIELD = "PCON01NM"

# Seats per region, from the boundary reviews behind each map.
SEATS_1997 = {
    "eastmidlands": 44,
    "eastofengland": 56,
    "london": 74,
    "northeastengland": 30,
    "northernireland": 18,
    "northwestengland": 76,
    "scotland": 72,
    "southeastengland": 83,
    "southwestengland": 51,
    "wales": 40,
    "westmidlands": 59,
    "yorkshireandthehumber": 56,
}
SEATS_2005 = {**SEATS_1997, "scotland": 59}

NEIGHBOURS_OF_BRISTOL_NORTH_WEST = {
    "Bristol East": 23.9,
    "Bristol West": 23.9,
    "Kingswood": 34.7,
    "Newport East": 166.2,
    "Northavon": 470.3,
    "Woodspring": 226.7,
}

# A place well inside each Northern Ireland seat, as longitude and latitude.
NI_PLACES = {
    "Belfast East": (-5.83, 54.605),  # Stormont
    "Belfast North": (-5.955, 54.618),  # Ardoyne
    "Belfast South": (-5.935, 54.584),  # Queen's University
    "Belfast West": (-5.965, 54.595),  # Falls Road
    "East Antrim": (-5.82, 54.853),  # Larne
    "East Londonderry": (-6.665, 55.13),  # Coleraine
    "Fermanagh and South Tyrone": (-7.64, 54.345),  # Enniskillen
    "Foyle": (-7.32, 54.997),  # Derry
    "Lagan Valley": (-6.045, 54.512),  # Lisburn
    "Mid Ulster": (-6.745, 54.645),  # Cookstown
    "Newry and Armagh": (-6.655, 54.35),  # Armagh
    "North Antrim": (-6.276, 54.863),  # Ballymena
    "North Down": (-5.67, 54.655),  # Bangor
    "South Antrim": (-6.21, 54.717),  # Antrim
    "South Down": (-5.715, 54.328),  # Downpatrick
    "Strangford": (-5.69, 54.592),  # Newtownards
    "Upper Bann": (-6.445, 54.42),  # Portadown
    "West Tyrone": (-7.3, 54.6),  # Omagh
}


def raw(names: list[str], field: str, y: float = 0) -> dict[str, Any]:
    """A raw FeatureCollection: a row of unit squares, one per name."""
    return {
        "features": [
            {"properties": {field: name}, "geometry": mapping(box(i, y, i + 1, y + 1))}
            for i, name in enumerate(names)
        ]
    }


def gb(names: list[str]) -> list[dict[str, Any]]:
    """Great Britain seats as the builder reads them."""
    return builder.gb_seats(raw(names, NAME_FIELD), NAME_FIELD)


def ni() -> list[dict[str, Any]]:
    """All the Northern Ireland seats, from their shortened names."""
    return builder.ni_seats(raw(list(sources.NI_SEAT_NAMES), "Name", y=5))


def names_of(seats: list[dict[str, Any]]) -> list[str]:
    return [seat["properties"]["name"] for seat in seats]


class TestSeatNames:
    def test_ampersands_are_written_out(self) -> None:
        assert names_of(gb(["Argyll & Bute", "Bath"])) == ["Argyll and Bute", "Bath"]

    def test_corrected_spelling_is_used(self) -> None:
        for wrong, right in sources.GB_NAME_CORRECTIONS.items():
            assert names_of(gb([wrong])) == [right]

    def test_shortened_names_become_the_names_the_2010_map_uses(self) -> None:
        topology = json.loads(builder.REGION_MAP.read_text(encoding="utf-8"))
        current = {
            geometry["properties"]["name"]
            for geometry in topology["objects"]["map"]["geometries"]
            if geometry["properties"]["region"] == "northernireland"
        }
        assert set(names_of(ni())) == current

    def test_each_full_name_has_the_words_of_its_shortened_one(self) -> None:
        # Two names swapped in the table would still give the right set of 18.
        words = {"E": "East", "N": "North", "S": "South", "W": "West", "&": "and"}
        for short, full in sources.NI_SEAT_NAMES.items():
            expanded = [words.get(word, word) for word in short.split()]
            assert sorted(expanded) == sorted(full.split()), short

    @pytest.mark.parametrize("name", ["Antrim NE", None])
    def test_unknown_shortened_name_is_an_error(self, name: str | None) -> None:
        collection = raw(["Foyle"], "Name")
        collection["features"][0]["properties"]["Name"] = name
        with pytest.raises(ValueError, match="unknown Northern Ireland seat name"):
            builder.ni_seats(collection)

    def test_seat_without_a_shape_is_an_error(self) -> None:
        collection = raw(["Bath"], NAME_FIELD)
        collection["features"][0]["geometry"] = None
        with pytest.raises(ValueError, match="Bath: no shape"):
            builder.gb_seats(collection, NAME_FIELD)


class TestRepair:
    def test_crossed_outline_becomes_valid_polygons(self) -> None:
        bow_tie = shape(
            {
                "type": "Polygon",
                "coordinates": [[[0, 0], [2, 2], [2, 0], [0, 2], [0, 0]]],
            }
        )
        assert not bow_tie.is_valid
        repaired = builder.repair(bow_tie)
        assert repaired.is_valid
        assert repaired.area == pytest.approx(2)

    def test_stray_line_is_dropped(self) -> None:
        # A unit square whose outline runs out along a spike and back again.
        spiked = shape(
            {
                "type": "Polygon",
                "coordinates": [
                    [[0, 0], [1, 0], [3, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
                ],
            }
        )
        assert make_valid(spiked).geom_type == "GeometryCollection"
        repaired = builder.repair(spiked)
        assert repaired.geom_type in ("Polygon", "MultiPolygon")
        assert repaired.area == pytest.approx(1)


class TestJoinSeats:
    def test_two_sources_become_one_set_in_name_order(self) -> None:
        joined = builder.join_seats(gb(["Yeovil", "Bath"]), ni(), 2)
        names = names_of(joined)
        assert len(names) == len(set(names)) == 20
        assert names == sorted(names)
        assert {"Bath", "Yeovil", "Mid Ulster"} <= set(names)

    @pytest.mark.parametrize("names", [["Bath"], ["Bath", "Yeovil", "Wells"]])
    def test_missing_or_extra_seat_is_an_error(self, names: list[str]) -> None:
        with pytest.raises(ValueError, match="Great Britain: expected 2 seats"):
            builder.join_seats(gb(names), ni(), 2)

    def test_extra_seat_in_one_source_does_not_hide_one_missing_in_the_other(
        self,
    ) -> None:
        with pytest.raises(ValueError, match="Northern Ireland: expected 18 seats"):
            builder.join_seats(gb(["Bath", "Yeovil"]), ni()[1:], 2)

    @pytest.mark.parametrize("repeated", ["Bath", "Foyle"])
    def test_duplicate_name_is_an_error(self, repeated: str) -> None:
        with pytest.raises(ValueError, match=f"duplicate seat names.*{repeated}"):
            builder.join_seats(gb(["Bath", repeated]), ni(), 2)


class TestAssignRegions:
    def test_straddling_seat_takes_the_larger_share(self) -> None:
        seats = gb(["Border"])
        regions = [
            ("wales", box(-5, 0, 0.3, 1)),
            ("westmidlands", box(0.3, 0, 5, 1)),
        ]
        unclear = builder.assign_regions(seats, regions)
        assert seats[0]["properties"]["region"] == "westmidlands"
        assert unclear == {"Border": pytest.approx(0.7)}

    def test_shapes_of_one_region_add_up(self) -> None:
        seats = gb(["Border"])
        regions = [
            ("wales", box(0, 0, 0.4, 1)),
            ("westmidlands", box(0.4, 0, 0.7, 1)),
            ("westmidlands", box(0.7, 0, 1, 1)),
        ]
        builder.assign_regions(seats, regions)
        assert seats[0]["properties"]["region"] == "westmidlands"

    def test_clear_region_is_not_reported(self) -> None:
        assert builder.assign_regions(gb(["Bath"]), [("wales", box(0, 0, 1, 1))]) == {}

    def test_uncovered_seat_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="Island: no region covers it"):
            builder.assign_regions(gb(["Island"]), [("wales", box(5, 0, 6, 1))])


def seat(name: str, geometry: Any) -> dict[str, Any]:
    """A seat as ``join_seats`` returns it."""
    return {
        "type": "Feature",
        "properties": {"name": name},
        "geometry": mapping(geometry),
    }


class TestLookOfThe2010Map:
    """Moving the northern isles, emptying the loughs and ending a seat at the coast."""

    def test_orkney_and_shetland_move_by_their_own_shifts(self) -> None:
        orkney, shetland = box(-3.2, 58.9, -3, 59.1), box(-1.4, 60.2, -1.2, 60.5)
        bath = seat("Bath", box(-2.5, 51.3, -2.3, 51.5))
        moved = builder.shift_islands(
            [bath, seat(sources.SHIFTED_SEAT, orkney.union(shetland))]
        )
        assert moved[0] is bath
        expected = box(-0.1, 57.075, 0.1, 57.275).union(
            box(0.555, 57.995, 0.755, 58.295)
        )
        drawn = shape(moved[1]["geometry"])
        assert drawn.symmetric_difference(expected).area < 1e-9

    def test_fair_isle_and_north_rona_are_left_out(self) -> None:
        orkney, lewis = box(-3.2, 58.9, -3, 59.1), box(-7, 58, -6.5, 58.4)
        fair_isle = box(-1.66, 59.51, -1.6, 59.55)
        north_rona = box(-5.85, 59.11, -5.8, 59.13)
        moved = builder.shift_islands(
            [
                seat(sources.SHIFTED_SEAT, orkney.union(fair_isle)),
                seat("Western Isles", lewis.union(north_rona)),
            ]
        )
        assert shape(moved[0]["geometry"]).area == pytest.approx(orkney.area)
        assert shape(moved[1]["geometry"]).equals(lewis)

    def test_island_in_neither_group_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="latitude 62.05 is in no group"):
            builder.shift_islands([seat(sources.SHIFTED_SEAT, box(-3.2, 62, -3, 62.1))])

    def test_missing_northern_isles_are_an_error(self) -> None:
        with pytest.raises(ValueError, match="no seat called Orkney and Shetland"):
            builder.shift_islands([seat("Bath", box(-2.5, 51.3, -2.3, 51.5))])

    def test_waters_are_the_two_loughs(self) -> None:
        water = builder.water_shapes(builder.load_region_shapes())
        loughs = sorted(water.geoms, key=lambda lough: lough.bounds)
        assert len(loughs) == 2
        # Square km at this latitude; the real loughs are about 390 and 150.
        assert [round(lough.area * 7180) for lough in loughs] == [368, 149]

    def test_land_where_a_water_should_be_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="Lough Neagh: not water"):
            builder.water_shapes([("northernireland", box(-9, 54, -5, 56))])

    def test_water_and_scraps_of_shore_leave_only_the_seats_they_touch(self) -> None:
        # The water runs down the middle of the first seat, leaving a scrap on its right.
        # The seat's islet is as small as the scrap, but clear of the water.
        water = box(0.4, 0, 0.99995, 1)
        islet = box(1.5, 0, 1.505, 0.01)
        assert islet.area < builder.MIN_SHORE_SCRAP
        dry = seat("Dry", box(2, 0, 3, 1))
        wet = builder.cut_water([seat("Wet", box(0, 0, 1, 1).union(islet)), dry], water)
        assert shape(wet[0]["geometry"]).equals(box(0, 0, 0.4, 1).union(islet))
        assert wet[1] is dry

    def test_water_over_a_whole_seat_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="Wet: no shape"):
            builder.cut_water([seat("Wet", box(0, 0, 1, 1))], box(-1, -1, 2, 2))

    def test_straight_cut_ends_its_own_seat_only(self) -> None:
        # Both seats lie across the line; only Bristol North West is cut.
        across = box(-3.1, 51.4, -2.6, 51.55)
        other = seat("Woodspring", across)
        cut, untouched = builder.cut_straight(
            [seat("Bristol North West", across), other]
        )
        assert untouched is other
        drawn = shape(cut["geometry"])
        assert drawn.contains(Point(-2.65, 51.5))
        assert not drawn.contains(Point(-2.8, 51.5))
        # The cut passes through both ends of the line.
        for cut_line in sources.STRAIGHT_CUTS:
            for end in (cut_line.start, cut_line.end):
                assert drawn.boundary.distance(Point(end)) < 1e-9

    def test_missing_seat_to_cut_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="called Bristol North West"):
            builder.cut_straight([seat("Bath", box(-2.5, 51.3, -2.3, 51.5))])

    def test_whole_look_moves_empties_and_cuts(self) -> None:
        # Each seat starts with the place it must lose.
        lough, severn = Point(-6.41, 54.61), Point(-2.8, 51.5)
        before = [
            seat("Mid Ulster", box(-6.7, 54.4, -6.1, 54.8)),
            seat("Bristol North West", box(-3.1, 51.4, -2.6, 51.55)),
            seat(sources.SHIFTED_SEAT, box(-3.2, 58.9, -3, 59.1)),
        ]
        ulster, bristol, orkney = (
            shape(changed["geometry"])
            for changed in builder.match_2010_look(before, builder.load_region_shapes())
        )
        assert shape(before[0]["geometry"]).contains(lough)
        assert not ulster.intersects(lough)
        assert ulster.contains(Point(-6.65, 54.45))
        assert shape(before[1]["geometry"]).contains(severn)
        assert not bristol.intersects(severn)
        assert bristol.contains(Point(-2.65, 51.5))
        assert orkney.bounds == pytest.approx((-0.1, 57.075, 0.1, 57.275))


class TestDownloads:
    def download(self, content: bytes) -> sources.Download:
        return sources.Download(
            "raw.json",
            "https://www.arcgis.com/raw.json",
            hashlib.sha256(content).hexdigest(),
        )

    def serve(self, monkeypatch: pytest.MonkeyPatch, content: bytes, url: str) -> None:
        """Answer every request with ``content``, as if redirected to ``url``."""

        class Response(io.BytesIO):
            def geturl(self) -> str:
                return url

        monkeypatch.setattr(
            urllib.request, "urlopen", lambda *_, **__: Response(content)
        )

    def test_file_with_the_recorded_hash_is_accepted(self, tmp_path: Path) -> None:
        path = tmp_path / "raw.json"
        path.write_bytes(b"good")
        assert builder.verify_download(path, self.download(b"good")) == path

    def test_file_with_another_hash_is_refused(self, tmp_path: Path) -> None:
        path = tmp_path / "raw.json"
        path.write_bytes(b"changed")
        with pytest.raises(ValueError, match="raw.json: SHA-256 is"):
            builder.verify_download(path, self.download(b"good"))

    def test_build_refuses_a_changed_file(self, tmp_path: Path) -> None:
        (tmp_path / sources.ONS_GB.filename).write_bytes(b"changed")
        with pytest.raises(ValueError, match="SHA-256 is"):
            builder.build_map(sources.RECIPES[1997], tmp_path, tmp_path / "out.json")

    def test_missing_file_is_named(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="raw.json not found"):
            builder.verify_download(tmp_path / "raw.json", self.download(b"good"))

    def test_fetch_keeps_a_good_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        download = self.download(b"good")
        self.serve(monkeypatch, b"good", download.url)
        assert builder.fetch(download, tmp_path / "raw").read_bytes() == b"good"

    @pytest.fixture
    def offline(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def refuse(*_: object, **__: object) -> None:
            raise AssertionError("the network was used")

        monkeypatch.setattr(urllib.request, "urlopen", refuse)

    @pytest.mark.usefixtures("offline")
    def test_fetch_reuses_a_good_file_without_the_network(self, tmp_path: Path) -> None:
        path = tmp_path / "raw.json"
        path.write_bytes(b"good")
        assert builder.fetch(self.download(b"good"), tmp_path) == path
        assert path.read_bytes() == b"good"

    @pytest.mark.usefixtures("offline")
    def test_fetch_refuses_a_changed_file_already_there(self, tmp_path: Path) -> None:
        (tmp_path / "raw.json").write_bytes(b"changed")
        with pytest.raises(ValueError, match="raw.json: SHA-256 is"):
            builder.fetch(self.download(b"good"), tmp_path)

    @pytest.mark.usefixtures("offline")
    def test_fetch_refuses_an_unknown_host_before_any_request(
        self, tmp_path: Path
    ) -> None:
        elsewhere = sources.Download("raw.json", "https://example.com/raw.json", "")
        with pytest.raises(ValueError, match="refusing to fetch"):
            builder.fetch(elsewhere, tmp_path)

    def test_fetch_gives_a_changed_file_no_final_name(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        download = self.download(b"good")
        self.serve(monkeypatch, b"changed", download.url)
        with pytest.raises(ValueError, match="SHA-256 is"):
            builder.fetch(download, tmp_path)
        assert not (tmp_path / "raw.json").exists()

    def test_fetch_refuses_a_redirect_to_another_host(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.serve(monkeypatch, b"good", "https://example.com/raw.json")
        with pytest.raises(ValueError, match="refusing to fetch"):
            builder.fetch(self.download(b"good"), tmp_path)

    @pytest.mark.parametrize(
        "url",
        ["http://www.arcgis.com/x", "https://example.com/x", "file:///etc/passwd"],
    )
    def test_other_hosts_and_schemes_are_refused(self, url: str) -> None:
        with pytest.raises(ValueError, match="refusing to fetch"):
            sources.check_url(url)

    def test_every_recorded_source_is_on_a_known_host(self) -> None:
        for download in sources.DOWNLOADS:
            assert sources.check_url(download.url) == download.url


@pytest.mark.skipif(shutil.which("mapshaper") is None, reason="mapshaper not installed")
def test_build_topojson_keeps_islands_and_drops_rocks(tmp_path: Path) -> None:
    # Two seats side by side. Bath also has an island of about 5 square km and a rock of
    # about 0.05, both off to the west.
    island = box(-0.5, 51.4, -0.46, 51.415)
    rock = box(-0.8, 51.4, -0.797, 51.402)
    bath = box(0, 51, 0.5, 51.5).union(island).union(rock)
    seats = [
        {
            "type": "Feature",
            "properties": {"name": name, "region": "southwestengland"},
            "geometry": mapping(geometry),
        }
        for name, geometry in (("Bath", bath), ("Wells", box(0.5, 51, 1, 51.5)))
    ]
    out = tmp_path / "map.json"
    builder.build_topojson(seats, out)
    builder.check_built_map(out, seats)

    features = decode_topojson(json.loads(out.read_text(encoding="utf-8")), "map")
    assert [feature["properties"] for feature in features] == [
        {"name": "Bath", "region": "southwestengland"},
        {"name": "Wells", "region": "southwestengland"},
    ]
    drawn = shape(features[0]["geometry"])
    assert drawn.intersects(island)
    assert not drawn.intersects(rock)


def pin_hashes(monkeypatch: pytest.MonkeyPatch, gb_file: Path, ni_file: Path) -> None:
    """Make the build expect these two files as they are now."""
    for attribute, path in (("ONS_GB", gb_file), ("PARLCONST_NI_1997", ni_file)):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        monkeypatch.setattr(
            sources, attribute, sources.Download(path.name, "unused", digest)
        )


def write_ni(path: Path) -> None:
    """Write a raw Northern Ireland file: a row of 18 boxes, south of Lough Neagh."""
    features = [
        {
            "type": "Feature",
            "properties": {"Name": short},
            "geometry": mapping(box(-7.9 + i * 0.1, 54.35, -7.8 + i * 0.1, 54.45)),
        }
        for i, short in enumerate(sources.NI_SEAT_NAMES)
    ]
    path.write_text(json.dumps({"features": features}), encoding="utf-8")


def test_build_refuses_a_changed_northern_ireland_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gb_file, ni_file = tmp_path / "gb.zip", tmp_path / "ni.json"
    gb_file.write_bytes(b"good")
    write_ni(ni_file)
    pin_hashes(monkeypatch, gb_file, ni_file)
    ni_file.write_bytes(b"changed")
    with pytest.raises(ValueError, match="ni.json: SHA-256 is"):
        builder.build_map(sources.RECIPES[1997], tmp_path, tmp_path / "out.json")


def test_build_checks_the_map_it_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gb_file, ni_file = tmp_path / "gb.zip", tmp_path / "ni.json"
    gb_file.write_bytes(b"good")
    write_ni(ni_file)
    pin_hashes(monkeypatch, gb_file, ni_file)
    gb_raw = {
        "features": [
            {"properties": {NAME_FIELD: name}, "geometry": mapping(geometry)}
            for name, geometry in (
                ("Bath", box(-2.4, 51.3, -2.3, 51.4)),
                ("Bristol North West", box(-2.7, 51.48, -2.6, 51.53)),
                ("Orkney & Shetland", box(-3.2, 58.9, -3, 59.1)),
            )
        ]
    }
    monkeypatch.setattr(builder, "shapefile_to_geojson", lambda *_: gb_raw)

    def write_empty_map(_: object, out_path: Path) -> None:
        empty = {"arcs": [], "objects": {"map": {"geometries": []}}}
        out_path.write_text(json.dumps(empty), encoding="utf-8")

    monkeypatch.setattr(builder, "build_topojson", write_empty_map)
    recipe = sources.MapRecipe(1997, "gb.shp", NAME_FIELD, 3)
    with pytest.raises(ValueError, match="seats lost in simplification.*Bath"):
        builder.build_map(recipe, tmp_path, tmp_path / "out.json")


@pytest.mark.skipif(
    shutil.which("ogr2ogr") is None or shutil.which("mapshaper") is None,
    reason="ogr2ogr and mapshaper are required",
)
def test_build_map_from_raw_files_to_topojson(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    # Great Britain: 10 km squares in British National Grid metres, around Bath, Bristol,
    # Norwich and Kirkwall, in a zipped shapefile.
    gb_raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {NAME_FIELD: name},
                "geometry": mapping(box(x, y, x + 10_000, y + 10_000)),
            }
            for name, x, y in (
                ("Norwich", 618_000, 303_000),
                ("Bath & Keynsham", 370_000, 160_000),
                ("Bristol North West", 354_000, 172_000),
                ("Orkney & Shetland", 340_000, 1_005_000),
            )
        ],
    }
    gb_json = tmp_path / "gb.geojson"
    gb_json.write_text(json.dumps(gb_raw), encoding="utf-8")
    shapefile = tmp_path / "shp" / "gb.shp"
    shapefile.parent.mkdir()
    subprocess.run(
        ["ogr2ogr", "-f", "ESRI Shapefile", "-a_srs", "EPSG:27700"]
        + [str(shapefile), str(gb_json)],
        check=True,
        capture_output=True,
    )
    gb_zip = raw_dir / "gb.zip"
    with zipfile.ZipFile(gb_zip, "w") as archive:
        for part in shapefile.parent.iterdir():
            archive.write(part, part.name)
    ni_json = raw_dir / "ni.json"
    write_ni(ni_json)
    pin_hashes(monkeypatch, gb_zip, ni_json)

    out = tmp_path / "built" / "map.json"
    recipe = sources.MapRecipe(1997, "gb.shp", NAME_FIELD, 4)
    seats, unclear = builder.build_map(recipe, raw_dir, out)

    expected = dict.fromkeys(sources.NI_SEAT_NAMES.values(), "northernireland")
    expected |= {
        "Bath and Keynsham": "southwestengland",
        "Bristol North West": "southwestengland",
        "Norwich": "eastofengland",
        "Orkney and Shetland": "scotland",
    }
    features = decode_topojson(json.loads(out.read_text(encoding="utf-8")), "map")
    for built in (seats, features):
        assert names_of(built) == sorted(expected)
        assert {
            seat["properties"]["name"]: seat["properties"]["region"] for seat in built
        } == expected
    assert unclear == {}
    # The metres became longitude and latitude: each square holds its city.
    drawn = {f["properties"]["name"]: shape(f["geometry"]) for f in features}
    assert drawn["Bath and Keynsham"].contains(Point(-2.36, 51.38))
    assert drawn["Norwich"].contains(Point(1.297, 52.63))
    # Kirkwall is at 58.98 north, and is drawn off Aberdeenshire.
    assert drawn["Orkney and Shetland"].contains(Point(-2.96 + 3.10, 58.98 - 1.825))


def test_a_seat_lost_from_the_built_map_is_an_error(tmp_path: Path) -> None:
    topology = {"type": "Topology", "arcs": [], "objects": {"map": {"geometries": []}}}
    out = tmp_path / "map.json"
    out.write_text(json.dumps(topology), encoding="utf-8")
    with pytest.raises(ValueError, match="seats lost in simplification.*Bath"):
        builder.check_built_map(out, gb(["Bath"]))


def test_a_seat_drawn_with_no_area_is_an_error(tmp_path: Path) -> None:
    flat = {"type": "Polygon", "arcs": [[0]], "properties": {"name": "Bath"}}
    topology = {
        "type": "Topology",
        "arcs": [[[0, 0], [1, 1], [2, 2], [0, 0]]],
        "objects": {"map": {"geometries": [flat]}},
    }
    out = tmp_path / "map.json"
    out.write_text(json.dumps(topology), encoding="utf-8")
    with pytest.raises(ValueError, match="seats lost in simplification.*Bath"):
        builder.check_built_map(out, gb(["Bath"]))


def committed_topology(year: int) -> dict[str, Any]:
    path = builder.INPUTS_DIR / sources.RECIPES[year].filename
    topology: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return topology


@pytest.mark.parametrize("year", [1997, 2005])
def test_northern_ireland_seats_are_where_their_names_say(year: int) -> None:
    # This covers the built maps, where a swap or a mix-up in the source would show. The
    # table of shortened names has its own test, which needs no rebuild.
    assert set(NI_PLACES) == set(sources.NI_SEAT_NAMES.values())
    features = decode_topojson(committed_topology(year), "map")
    found = {
        place: [
            feature["properties"]["name"]
            for feature in features
            if builder.repair(shape(feature["geometry"])).contains(Point(position))
        ]
        for place, position in NI_PLACES.items()
    }
    assert found == {place: [place] for place in NI_PLACES}


def committed_shapes(year: int) -> dict[str, Any]:
    """Seat name -> valid shape on one committed map."""
    return {
        feature["properties"]["name"]: builder.repair(shape(feature["geometry"]))
        for feature in decode_topojson(committed_topology(year), "map")
    }


@pytest.mark.parametrize("year", [1997, 2005])
class TestCommittedLook:
    """The committed maps have the look of the 2010 one."""

    def test_orkney_and_shetland_are_where_the_2010_map_has_them(
        self, year: int
    ) -> None:
        topology = json.loads(builder.REGION_MAP.read_text(encoding="utf-8"))
        current = {
            feature["properties"]["name"]: builder.repair(shape(feature["geometry"]))
            for feature in decode_topojson(topology, "map")
        }
        isles = committed_shapes(year)[sources.SHIFTED_SEAT]
        assert box(*unary_union(list(current.values())).bounds).contains(isles)
        # Both groups must land on their old selves, not just somewhere on the page.
        for group in (box(-1, 56, 2, 57.6), box(-1, 57.6, 2, 59)):
            new = isles.intersection(group)
            old = current[sources.SHIFTED_SEAT].intersection(group)
            assert new.intersection(old).area / old.area > 0.8

    def test_nothing_else_makes_the_map_taller(self, year: int) -> None:
        # The page fits a map to its height, so a taller map would be drawn smaller.
        south, north = unary_union(list(committed_shapes(year).values())).bounds[1::2]
        assert south > 49.88
        assert north < 58.7

    @pytest.mark.parametrize(
        "position",
        [(-6.41, 54.61), (-6.35, 54.68), (-5.6, 54.47), (-5.59, 54.42)],
        ids=["Neagh", "Neagh north", "Strangford", "Strangford south"],
    )
    def test_loughs_are_in_no_seat(
        self, year: int, position: tuple[float, float]
    ) -> None:
        point = Point(position)
        assert not [
            name
            for name, drawn in committed_shapes(year).items()
            if drawn.intersects(point)
        ]

    def test_bristol_north_west_ends_at_the_coast(self, year: int) -> None:
        shapes = committed_shapes(year)
        assert shapes["Bristol North West"].bounds[0] > -2.74
        assert shapes["Bristol North West"].contains(Point(-2.68, 51.51))  # Avonmouth
        # Square km of the neighbours in the ONS file. Simplification moves the borders a
        # little; the cut must not take a bite out of any of them.
        for name, area in NEIGHBOURS_OF_BRISTOL_NORTH_WEST.items():
            drawn = shapes[name].area * 111.2 * 111.32 * math.cos(math.radians(51.5))
            assert drawn == pytest.approx(area, rel=0.04), name


def test_seats_outside_scotland_have_the_same_names_on_both_maps() -> None:
    names_1997, names_2005 = (
        {
            feature["properties"]["name"]
            for feature in decode_topojson(committed_topology(year), "map")
            if feature["properties"]["region"] != "scotland"
        }
        for year in (1997, 2005)
    )
    assert len(names_1997) == 587
    assert names_1997 == names_2005


@pytest.mark.parametrize(
    ("year", "seats", "regions"),
    [(1997, 659, SEATS_1997), (2005, 646, SEATS_2005)],
)
class TestCommittedMaps:
    """Invariants of the maps in ``inputs/westminster``."""

    def test_seats_and_regions(
        self, year: int, seats: int, regions: dict[str, int]
    ) -> None:
        features = decode_topojson(committed_topology(year), "map")
        names = names_of(features)
        assert len(names) == len(set(names)) == seats == sources.RECIPES[year].seats
        assert not [name for name in names if "&" in name]
        assert all(shape(feature["geometry"]).area > 0 for feature in features)
        assert set(regions) == set(REGION_DISPLAY_NAMES)
        assert (
            Counter(feature["properties"]["region"] for feature in features) == regions
        )
        assert {
            feature["properties"]["name"]
            for feature in features
            if feature["properties"]["region"] == "northernireland"
        } == set(sources.NI_SEAT_NAMES.values())

    def test_size(self, year: int, seats: int, regions: dict[str, int]) -> None:
        # The export writes a map as compact JSON, so that is the size the site serves.
        path = builder.INPUTS_DIR / sources.RECIPES[year].filename
        served = len(compact_json(committed_topology(year)).encode("utf-8"))
        assert 170_000 <= path.stat().st_size <= 210_000
        assert 170_000 <= served <= 210_000

    def test_seats_do_not_overlap(
        self, year: int, seats: int, regions: dict[str, int]
    ) -> None:
        shapes = [
            builder.repair(shape(feature["geometry"]))
            for feature in decode_topojson(committed_topology(year), "map")
        ]
        total = sum(seat_shape.area for seat_shape in shapes)
        # Rounding to the grid moves corners by up to 50 m, which can cross thin necks.
        assert total - unary_union(shapes).area < total * 1e-5
