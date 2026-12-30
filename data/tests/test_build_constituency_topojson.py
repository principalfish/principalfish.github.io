"""Tests for the builder of the pre-2010 Westminster maps, and the maps it wrote."""

from __future__ import annotations

import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, ClassVar

import pytest
from shapely.geometry import Point, Polygon, box, mapping, shape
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

# Seat name -> longitude, latitude, width and height of a box.
Places = dict[str, tuple[float, float, float, float]]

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
SEATS_1992 = {
    "eastmidlands": 42,
    "eastofengland": 51,
    "london": 84,
    "northeastengland": 30,
    "northernireland": 17,
    "northwestengland": 79,
    "scotland": 72,
    "southeastengland": 78,
    "southwestengland": 48,
    "wales": 38,
    "westmidlands": 58,
    "yorkshireandthehumber": 54,
}

# Square km before simplification.
NEIGHBOURS_OF_BRISTOL_NORTH_WEST = {
    "Bristol East": 23.9,
    "Bristol West": 23.9,
    "Kingswood": 34.7,
    "Newport East": 166.2,
    "Northavon": 470.3,
    "Woodspring": 226.7,
}
NEIGHBOURS_OF_BRISTOL_NORTH_WEST_1992 = {
    "Bristol East": 23.4,
    "Bristol West": 20.8,
    "Kingswood": 20.2,
    "Newport East": 166.3,
    "Northavon": 488.8,
    "Woodspring": 319.7,
}

# Gaps on the 1992 map, set just above what the build gives. Areas are in square degrees,
# of about 7,000 square km; a strip of 0.01 degrees is about 1 km either side.
MAX_HOLES = 1e-6  # measured: none
BORDER_STRIP = 0.01
MAX_BORDER_GAP = 1.5e-4  # measured: 1.0e-4, on the shore at Gretna
MAX_COAST_CHANGE = 0.007  # share of the 1997 map's area; measured: 0.0062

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
# Omagh was in Mid Ulster until West Tyrone was made for 1997.
NI_PLACES_1992 = {
    name: place for name, place in NI_PLACES.items() if name != "West Tyrone"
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


def england_wales(names: list[str], results: list[str]) -> list[dict[str, Any]]:
    """Seats of 1983 as the builder reads them, one expected for each name."""
    return builder.seats_1983(raw(names, "Name"), results, len(names))


class TestNames1983:
    def test_names_become_those_in_the_results(self) -> None:
        results = ["Gillingham", "East Angus", "Bath"]
        seats = england_wales(["Gllingham", "Angus East", "Bath"], results)
        assert names_of(seats) == results

    @pytest.mark.parametrize("name", ["Bath North", None])
    def test_unknown_name_is_an_error(self, name: str | None) -> None:
        collection = raw(["Bath"], "Name")
        collection["features"][0]["properties"]["Name"] = name
        with pytest.raises(ValueError, match="unknown 1983 seat name"):
            builder.seats_1983(collection, ["Bath"], 1)

    def test_seat_replaced_before_1992_needs_no_result(self) -> None:
        assert names_of(england_wales([sources.OLD_MILTON_KEYNES], [])) == [
            sources.OLD_MILTON_KEYNES
        ]

    def test_missing_seat_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="expected 2 seats of 1983, found 1"):
            builder.seats_1983(raw(["Bath"], "Name"), ["Bath"], 2)

    def test_every_full_name_is_in_the_results_and_used_once(self) -> None:
        results = json.loads(builder.RESULTS_1992.read_text(encoding="utf-8"))
        full = list(sources.GB_SEAT_NAMES_1983.values())
        assert set(full) <= results.keys()
        assert len(full) == len(set(full))

    def test_each_full_name_has_the_words_of_its_shortened_one(self) -> None:
        # Two names swapped in the table would still match the results one to one.
        words = {"N": "North", "S": "South", "E": "East", "W": "West", "&": "and"}
        words |= {f"{a}{b}": f"{words[a]} {words[b]}" for a in "NS" for b in "EW"}
        reworded = {
            "Birkendhead": "Birkenhead",
            "Gllingham": "Gillingham",
            "Hull E": "Kingston upon Hull East",
            "Hull N": "Kingston upon Hull North",
            "Hull W": "Kingston upon Hull West",
            "Pembroke": "Pembrokeshire",
            "Richmond": "Richmond (Yorks)",
            "Sheffield Hillborough": "Sheffield, Hillsborough",
            "Wolverhmapton NE": "Wolverhampton North East",
        }

        def plain(name: str) -> list[str]:
            return sorted(re.sub("[,.]", "", name).replace("-", " ").casefold().split())

        for short, full in sources.GB_SEAT_NAMES_1983.items():
            if short in reworded:
                assert full == reworded[short]
                continue
            expanded = " ".join(words.get(word, word) for word in short.split())
            assert plain(expanded) == plain(full), short


class TestSeatsMatchResults:
    def test_one_seat_for_each_result_passes(self) -> None:
        builder.check_seats_match_results(gb(["Bath", "Wells"]), {"Bath", "Wells"})

    @pytest.mark.parametrize(
        ("names", "message"),
        [
            (["Bath"], "without a seat: \\['Wells'\\]"),
            (["Bath", "Wells", "Yeovil"], "without a result: \\['Yeovil'\\]"),
            (["Bath", "Wells", "Bath"], "repeated: \\['Bath'\\]"),
        ],
    )
    def test_any_other_set_is_an_error(self, names: list[str], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            builder.check_seats_match_results(gb(names), ["Bath", "Wells"])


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
        assert islet.area < builder.MIN_SCRAP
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


def drawn_shapes(seats: list[dict[str, Any]]) -> dict[str, Any]:
    return {s["properties"]["name"]: shape(s["geometry"]) for s in seats}


class TestFitToOutline:
    """Giving the 1992 seats the coast of a later map."""

    def test_coastal_seat_loses_its_sea_and_keeps_its_islands(self) -> None:
        land, island = box(0, 0, 1, 1), box(1.5, 0.4, 1.6, 0.5)
        with_sea = seat("Coast", box(0, 0, 3, 1))
        fitted = builder.fit_to_outline([with_sea], [seat("Later", land.union(island))])
        assert drawn_shapes(fitted)["Coast"].equals(land.union(island))

    def test_borders_inside_the_outline_leave_no_marks(self) -> None:
        inland = box(0.5, 0.2, 1.5, 0.8)
        outline = [seat("West", box(0, 0, 1, 1)), seat("East", box(1, 0, 2, 1))]
        around = seat("Around", box(0, 0, 2, 1).difference(inland))
        fitted = builder.fit_to_outline([seat("Inland", inland), around], outline)
        drawn = drawn_shapes(fitted)["Inland"]
        assert drawn.equals(inland)
        assert len(drawn.exterior.coords) == 5

    def test_shore_left_out_goes_to_the_seats_beside_it(self) -> None:
        # The later seats run 0.1 further out than the two old ones.
        old = [seat("South", box(0, 0, 1, 1)), seat("North", box(0, 1, 1, 2))]
        outline = [seat("A", box(0, 0, 1.1, 1)), seat("B", box(0, 1, 1.1, 2))]
        fitted = drawn_shapes(builder.fit_to_outline(old, outline))
        assert fitted["South"].equals(box(0, 0, 1.1, 1))
        assert fitted["North"].equals(box(0, 1, 1.1, 2))

    def test_gap_goes_whole_to_the_seat_along_most_of_its_edge(self) -> None:
        # The gap has 0.9 of its edge along Long and 0.2 along Short.
        long, short = box(0, 0, 1, 1), box(0.9, 1, 2, 2)
        gap = box(0, 1, 0.9, 1.2)
        filled = drawn_shapes(
            builder.fill_gaps(
                [seat("Short", short), seat("Long", long)],
                [unary_union([long, short, gap])],
            )
        )
        assert filled["Long"].equals(long.union(gap))
        assert filled["Short"].equals(short)

    def test_island_touching_no_seat_goes_to_the_nearest(self) -> None:
        near, far, island = box(0, 0, 1, 1), box(-3, 0, -2, 1), box(1.2, 0, 1.3, 1)
        filled = drawn_shapes(
            builder.fill_gaps([seat("Far", far), seat("Near", near)], [island])
        )
        assert filled["Near"].equals(near.union(island))
        assert filled["Far"].equals(far)

    def test_covered_area_changes_no_seat(self) -> None:
        bath = seat("Bath", box(0, 0, 1, 1))
        assert builder.fill_gaps([bath], [box(0, 0, 1, 1)])[0] is bath

    def test_seat_outside_the_outline_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="Sea: no shape"):
            builder.fit_to_outline(
                [seat("Sea", box(5, 5, 6, 6))], [seat("Later", box(0, 0, 1, 1))]
            )

    def test_borders_a_hair_apart_meet_once_rounded(self) -> None:
        # 2e-8 degrees is about 2 mm.
        west = seat("West", box(0, 0, 1, 1))
        east = seat("East", box(1 - 2e-8, 0, 2, 1))
        assert shape(west["geometry"]).intersection(shape(east["geometry"])).area > 0
        rounded = drawn_shapes(builder.round_corners([west, east]))
        assert rounded["West"].intersection(rounded["East"]).area == 0
        assert rounded["West"].union(rounded["East"]).equals(box(0, 0, 2, 1))


class TestMiltonKeynes:
    """Three seats in place of two, whose sources differ a little."""

    MILTON_KEYNES = box(1, 0, 2, 1)
    BUCKINGHAM = box(0, 0, 1, 1)
    # The later seats fall short of the old outline to the north and pass it to the east.
    SOUTH_WEST = box(0.8, 0, 1.5, 0.98)
    NORTH_EAST = box(1.5, 0, 2.02, 0.98)

    def rebuilt(self, south_west: Any = SOUTH_WEST) -> dict[str, Any]:
        old = [
            seat("Daventry", box(2, 0, 3, 1)),
            seat(sources.OLD_MILTON_KEYNES, self.MILTON_KEYNES),
            seat(sources.BUCKINGHAM, self.BUCKINGHAM),
        ]
        ons = [
            seat(sources.MILTON_KEYNES_SOUTH_WEST, south_west),
            seat(sources.NORTH_EAST_MILTON_KEYNES, self.NORTH_EAST),
        ]
        return drawn_shapes(builder.rebuild_milton_keynes(old, ons))

    def test_three_seats_cover_the_two_old_ones_without_overlap(self) -> None:
        rebuilt = self.rebuilt()
        assert rebuilt.pop("Daventry").equals(box(2, 0, 3, 1))
        assert set(rebuilt) == {
            "Buckingham",
            "Milton Keynes South West",
            "North East Milton Keynes",
        }
        both = self.MILTON_KEYNES.union(self.BUCKINGHAM)
        three = list(rebuilt.values())
        assert unary_union(three).symmetric_difference(both).area < 1e-9
        assert sum(s.area for s in three) == pytest.approx(both.area)

    def test_buckingham_loses_only_what_south_west_takes(self) -> None:
        rebuilt = self.rebuilt()
        lost = self.BUCKINGHAM.difference(rebuilt["Buckingham"])
        assert lost.area > 0.19
        assert lost.difference(rebuilt["Milton Keynes South West"]).area < 1e-9

    def test_scraps_cut_off_from_a_seat_go_to_the_seat_beside_them(self) -> None:
        # The later seat stops a hair short of the old border, leaving a scrap of
        # Buckingham between the two.
        south_west = box(0.8, 0, 1.5, 1).difference(box(0.999, 0.4, 1, 0.45))
        rebuilt = self.rebuilt(south_west)
        assert rebuilt["Buckingham"].geom_type == "Polygon"
        assert rebuilt["Milton Keynes South West"].contains(Point(0.9995, 0.42))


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


class TestBuild1992:
    """The 1992 build from made-up raw files. The shapefiles are given as GeoJSON."""

    # Places as longitude, latitude, width and height, inside the right regions.
    ONS: ClassVar[Places] = {
        "Bristol North West": (-2.7, 51.48, 0.1, 0.05),
        "Milton Keynes South West": (-0.8, 52.0, 0.05, 0.05),
        "North East Milton Keynes": (-0.75, 52.0, 0.05, 0.05),
        "Aylesbury": (-0.9, 52.0, 0.1, 0.05),
        "Dumfries": (-3.6, 55.2, 0.2, 0.1),
        "Orkney & Shetland": (-3.2, 58.9, 0.2, 0.2),
    }
    ENGLAND: ClassVar[Places] = {
        "Bristol NW": (-2.75, 51.48, 0.15, 0.05),  # runs out to sea
        "Milton Keynes": (-0.78, 52.0, 0.08, 0.05),
        "Buckingham": (-0.9, 52.0, 0.12, 0.05),
    }
    SCOTLAND: ClassVar[Places] = {
        "Dumfries": (-3.6, 55.2, 0.2, 0.1),
        "Orkney and Shetland": (-3.2, 58.9, 0.2, 0.2),
    }
    NI: ClassVar[Places] = {
        short: (-7.9 + i * 0.1, 54.35, 0.1, 0.1)
        for i, short in enumerate(sources.NI_SEAT_NAMES)
        if short != "Tyrone W"
    } | {
        "Antrim E": (-7.9000003, 54.35, 0.1000003, 0.1),  # west side off the grid
        "Strangford": (-6.5, 54.35, 0.1, 0.35),  # runs across Lough Neagh
    }
    ENGLAND_FILES = (
        "PARLCONST_ENGLAND_SOUTH_1983",
        "PARLCONST_ENGLAND_MIDLANDS_1983",
        "PARLCONST_ENGLAND_NORTH_1983",
        "PARLCONST_WALES_1983",
    )

    @staticmethod
    def collection(places: Places, field: str) -> dict[str, Any]:
        return {
            "features": [
                {
                    "properties": {field: name},
                    "geometry": mapping(box(x, y, x + width, y + height)),
                }
                for name, (x, y, width, height) in places.items()
            ]
        }

    @pytest.fixture
    def raw_dir(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        folder = tmp_path / "raw"
        folder.mkdir()
        contents: dict[str, str] = {
            "ONS_GB": "ons",
            "SCOTLAND_1983": "scotland",
            "PARLCONST_NI_1983": json.dumps(self.collection(self.NI, "Name")),
        }
        # One seat in each of three files, and none in the last.
        england = [{name: place} for name, place in self.ENGLAND.items()]
        for attribute, places in zip(self.ENGLAND_FILES, [*england, {}], strict=True):
            contents[attribute] = json.dumps(self.collection(places, "Name"))
        pinned: dict[str, sources.Download] = {}
        for attribute, text in contents.items():
            path = folder / getattr(sources, attribute).filename
            path.write_text(text, encoding="utf-8")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            pinned[attribute] = sources.Download(path.name, "unused", digest)
            monkeypatch.setattr(sources, attribute, pinned[attribute])
        monkeypatch.setattr(
            sources,
            "PARLCONST_ENGLAND_WALES_1983",
            {
                pinned[attribute]: count
                for attribute, count in zip(
                    self.ENGLAND_FILES, (1, 1, 1, 0), strict=True
                )
            },
        )
        monkeypatch.setattr(sources, "SCOTLAND_1983_SEATS", 2)
        shapefiles = {
            sources.RECIPES[1997].gb_shapefile: self.collection(self.ONS, NAME_FIELD),
            sources.SCOTLAND_1983_SHAPEFILE: self.collection(self.SCOTLAND, "Name"),
        }
        monkeypatch.setattr(
            builder,
            "shapefile_to_geojson",
            lambda _, shapefile, __: shapefiles[shapefile],
        )
        results = tmp_path / "results.json"
        results.write_text(json.dumps(dict.fromkeys(self.names())), encoding="utf-8")
        monkeypatch.setattr(builder, "RESULTS_1992", results)
        return folder

    def names(self) -> list[str]:
        return [
            "Bristol North West",
            "Buckingham",
            "Dumfries",
            "Milton Keynes South West",
            "North East Milton Keynes",
            "Orkney and Shetland",
            *(sources.NI_SEAT_NAMES[short] for short in self.NI),
        ]

    @pytest.mark.skipif(
        shutil.which("mapshaper") is None, reason="mapshaper not installed"
    )
    def test_sources_become_one_map(self, raw_dir: Path, tmp_path: Path) -> None:
        out = tmp_path / "map.json"
        seats, _ = builder.build_1992_map(raw_dir, out)
        assert names_of(seats) == sorted(self.names())
        features = decode_topojson(json.loads(out.read_text(encoding="utf-8")), "map")
        assert names_of(features) == names_of(seats)
        fitted = drawn_shapes(seats)
        # The sea off Bristol is gone, Milton Keynes is split, and Orkney has moved once.
        assert fitted["Bristol North West"].bounds[0] >= -2.71
        for name, (x, y, width, height) in list(self.ONS.items())[1:3]:
            expected = box(x, y, x + width, y + height)
            assert fitted[name].symmetric_difference(expected).area < 1e-8
        assert fitted["Orkney and Shetland"].bounds == pytest.approx(
            (-0.1, 57.075, 0.1, 57.275)
        )

    @pytest.fixture
    def fitted(
        self, raw_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> dict[str, Any]:
        """The seats as handed to mapshaper, which isn't run."""
        monkeypatch.setattr(builder, "build_topojson", lambda _, path: path.touch())
        monkeypatch.setattr(builder, "check_built_map", lambda *_: None)
        seats, _ = builder.build_1992_map(raw_dir, tmp_path / "map.json")
        return drawn_shapes(seats)

    def test_corners_are_on_the_grid(self, fitted: dict[str, Any]) -> None:
        west = fitted["East Antrim"].bounds[0]
        steps = west / builder.CORNER_GRID
        assert steps == pytest.approx(round(steps), abs=1e-3)
        assert west == pytest.approx(-7.9, abs=1e-9)

    def test_lough_neagh_is_in_no_seat(self, fitted: dict[str, Any]) -> None:
        lough = Point(-6.41, 54.61)
        x, y, width, height = self.NI["Strangford"]
        assert box(x, y, x + width, y + height).contains(lough)
        assert not [name for name, s in fitted.items() if s.contains(lough)]

    def test_seat_without_a_result_stops_the_build(
        self, raw_dir: Path, tmp_path: Path
    ) -> None:
        extra = [*self.names(), "West Tyrone"]
        builder.RESULTS_1992.write_text(
            json.dumps(dict.fromkeys(extra)), encoding="utf-8"
        )
        with pytest.raises(ValueError, match="without a seat: \\['West Tyrone'\\]"):
            builder.build_1992_map(raw_dir, tmp_path / "map.json")

    @pytest.mark.parametrize(
        "attribute",
        ["ONS_GB", "SCOTLAND_1983", "PARLCONST_NI_1983", *ENGLAND_FILES],
    )
    def test_changed_file_stops_the_build(
        self, raw_dir: Path, tmp_path: Path, attribute: str
    ) -> None:
        name = getattr(sources, attribute).filename
        (raw_dir / name).write_bytes(b"changed")
        with pytest.raises(ValueError, match=f"{name}: SHA-256 is"):
            builder.build_1992_map(raw_dir, tmp_path / "map.json")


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


@pytest.fixture
def small_recipe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> sources.MapRecipe:
    """A recipe for a map of three seats and Northern Ireland, from files it writes."""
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
    return sources.MapRecipe(1997, "gb.shp", NAME_FIELD, 3)


def test_a_rejected_map_leaves_the_old_one_as_it_was(
    small_recipe: sources.MapRecipe, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def write_empty_map(_: object, out_path: Path) -> None:
        empty = {"arcs": [], "objects": {"map": {"geometries": []}}}
        out_path.write_text(json.dumps(empty), encoding="utf-8")

    monkeypatch.setattr(builder, "build_topojson", write_empty_map)
    out = tmp_path / "built" / "out.json"
    out.parent.mkdir()
    out.write_text("old map", encoding="utf-8")
    with pytest.raises(ValueError, match="seats lost in simplification.*Bath"):
        builder.build_map(small_recipe, tmp_path, out)
    assert out.read_text(encoding="utf-8") == "old map"
    assert list(out.parent.iterdir()) == [out]


def test_a_mapshaper_failure_leaves_the_old_map_as_it_was(
    small_recipe: sources.MapRecipe, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_half_way(command: list[str], *, check: bool) -> None:
        assert check
        Path(command[-1]).write_text("half a map", encoding="utf-8")
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", fail_half_way)
    out = tmp_path / "built" / "out.json"
    out.parent.mkdir()
    out.write_text("old map", encoding="utf-8")
    with pytest.raises(subprocess.CalledProcessError):
        builder.build_map(small_recipe, tmp_path, out)
    assert out.read_text(encoding="utf-8") == "old map"
    assert list(out.parent.iterdir()) == [out]


class TestMain:
    """The command line, with the downloads and builds recorded and not run."""

    @pytest.fixture
    def calls(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[object, ...]]:
        made: list[tuple[object, ...]] = []
        built = (
            [{"properties": {"name": "Bath", "region": "southwestengland"}}],
            {"Bath": 0.6},
        )

        def fetch(download: sources.Download, dest_dir: Path) -> None:
            made.append(("fetch", download, dest_dir))

        def build_map(recipe: sources.MapRecipe, raw_dir: Path, out: Path) -> object:
            made.append(("build", recipe, raw_dir, out))
            return built

        def build_1992_map(raw_dir: Path, out: Path) -> object:
            made.append(("build 1992", raw_dir, out))
            return built

        monkeypatch.setattr(builder, "fetch", fetch)
        monkeypatch.setattr(builder, "build_map", build_map)
        monkeypatch.setattr(builder, "build_1992_map", build_1992_map)
        return made

    def test_raw_builds_every_map_without_fetching(
        self,
        calls: list[tuple[object, ...]],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        raw_dir, out = tmp_path / "raw", tmp_path / "out"
        arguments = ["build", "--raw", str(raw_dir), "--out-dir", str(out)]
        monkeypatch.setattr("sys.argv", arguments)
        builder.main()
        assert calls == [
            ("build 1992", raw_dir, out / "constituencies-1992.json"),
            (
                "build",
                sources.RECIPES[1997],
                raw_dir,
                out / "constituencies-1997.json",
            ),
            (
                "build",
                sources.RECIPES[2005],
                raw_dir,
                out / "constituencies-2005.json",
            ),
        ]
        printed = capsys.readouterr().out
        assert f"Wrote 1 seats to {out / 'constituencies-1992.json'}" in printed
        assert "Bath: only 60% in its region, check it" in printed

    def test_fetch_downloads_everything_then_builds_the_year_asked_for(
        self,
        calls: list[tuple[object, ...]],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        arguments = ["build", "--fetch", str(tmp_path), "--year", "1992"]
        monkeypatch.setattr("sys.argv", arguments)
        builder.main()
        assert calls == [
            *(("fetch", download, tmp_path) for download in sources.DOWNLOADS),
            ("build 1992", tmp_path, builder.INPUTS_DIR / "constituencies-1992.json"),
        ]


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


def test_a_seat_drawn_over_another_is_an_error(tmp_path: Path) -> None:
    # Bath is drawn twice as wide as it is, over Wells, which keeps a sliver.
    square = [[0, 0], [1.9, 0], [1.9, 1], [0, 1], [0, 0]]
    sliver = [[1.9, 0], [2, 0], [2, 1], [1.9, 1], [1.9, 0]]
    geometries = [
        {"type": "Polygon", "arcs": [[i]], "properties": {"name": name}}
        for i, name in enumerate(("Bath", "Wells"))
    ]
    topology = {
        "type": "Topology",
        "arcs": [square, sliver],
        "objects": {"map": {"geometries": geometries}},
    }
    out = tmp_path / "map.json"
    out.write_text(json.dumps(topology), encoding="utf-8")
    with pytest.raises(ValueError, match="wrong size: \\['Bath', 'Wells'\\]"):
        builder.check_built_map(out, gb(["Bath", "Wells"]))


def committed_path(year: int) -> Path:
    if year == 1992:
        return builder.INPUTS_DIR / sources.FILENAME_1992
    return builder.INPUTS_DIR / sources.RECIPES[year].filename


def committed_topology(year: int) -> dict[str, Any]:
    path = committed_path(year)
    topology: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return topology


@pytest.mark.parametrize(
    ("year", "places"),
    [(1992, NI_PLACES_1992), (1997, NI_PLACES), (2005, NI_PLACES)],
)
def test_northern_ireland_seats_are_where_their_names_say(
    year: int, places: dict[str, tuple[float, float]]
) -> None:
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
        for place, position in places.items()
    }
    assert found == {place: [place] for place in places}


def committed_shapes(year: int) -> dict[str, Any]:
    """Seat name -> valid shape on one committed map."""
    return {
        feature["properties"]["name"]: builder.repair(shape(feature["geometry"]))
        for feature in decode_topojson(committed_topology(year), "map")
    }


@pytest.mark.parametrize("year", [1992, 1997, 2005])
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
        # Areas of the neighbours in the source files. Simplification moves the borders a
        # little; the cut must not take a bite out of any of them.
        neighbours = (
            NEIGHBOURS_OF_BRISTOL_NORTH_WEST_1992
            if year == 1992
            else NEIGHBOURS_OF_BRISTOL_NORTH_WEST
        )
        for name, area in neighbours.items():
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
    [(1992, 651, SEATS_1992), (1997, 659, SEATS_1997), (2005, 646, SEATS_2005)],
)
class TestCommittedMaps:
    """Invariants of the maps in ``inputs/westminster``."""

    def test_seats_and_regions(
        self, year: int, seats: int, regions: dict[str, int]
    ) -> None:
        features = decode_topojson(committed_topology(year), "map")
        names = names_of(features)
        assert len(names) == len(set(names)) == seats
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
        } == set(sources.NI_SEAT_NAMES.values()) - (
            {"West Tyrone"} if year == 1992 else set()
        )

    def test_size(self, year: int, seats: int, regions: dict[str, int]) -> None:
        # The export writes a map as compact JSON, so that is the size the site serves.
        path = committed_path(year)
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


class TestCommitted1992:
    """What is particular to the 1992 map."""

    def test_each_result_has_a_seat_in_the_same_region_and_the_reverse(self) -> None:
        results = json.loads(builder.RESULTS_1992.read_text(encoding="utf-8"))
        assert {
            feature["properties"]["name"]: feature["properties"]["region"]
            for feature in decode_topojson(committed_topology(1992), "map")
        } == {name: result["seatInfo"]["region"] for name, result in results.items()}

    def test_lough_neagh_is_the_only_hole(self) -> None:
        drawn = unary_union(list(committed_shapes(1992).values()))
        holes = [
            Polygon(ring)
            for part in getattr(drawn, "geoms", [drawn])
            for ring in part.interiors
        ]
        lough = [hole for hole in holes if hole.contains(Point(-6.41, 54.61))]
        assert len(lough) == 1
        assert sum(hole.area for hole in holes) - lough[0].area <= MAX_HOLES

    def test_there_is_no_gap_along_the_scottish_border(self) -> None:
        # Two sources meet there. The border is where the regions meet on the 1997 map.
        features = decode_topojson(committed_topology(1997), "map")
        scotland, others = (
            unary_union(
                [
                    builder.repair(shape(feature["geometry"]))
                    for feature in features
                    if (feature["properties"]["region"] == "scotland") is scottish
                ]
            )
            for scottish in (True, False)
        )
        border = scotland.intersection(others)
        assert border.length > 1.9
        strip = border.buffer(BORDER_STRIP).intersection(scotland.union(others))
        drawn = unary_union(list(committed_shapes(1992).values()))
        assert strip.difference(drawn).area < MAX_BORDER_GAP

    def test_coast_is_the_one_of_the_1997_map(self) -> None:
        # Each map's coast is simplified seat by seat, so the two differ a little.
        drawn, later = (
            unary_union(list(committed_shapes(year).values())) for year in (1992, 1997)
        )
        change = drawn.symmetric_difference(later).area / later.area
        assert change < MAX_COAST_CHANGE

    def test_milton_keynes_seats_hold_their_places(self) -> None:
        places = {
            "Buckingham": (-0.988, 52.0),
            "Milton Keynes South West": (-0.735, 51.995),  # Bletchley
            "North East Milton Keynes": (-0.724, 52.086),  # Newport Pagnell
        }
        shapes = committed_shapes(1992)
        assert sources.OLD_MILTON_KEYNES not in shapes
        for name, place in places.items():
            assert [n for n, s in shapes.items() if s.contains(Point(place))] == [name]
