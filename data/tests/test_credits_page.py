"""Checks that the UK maps' credits page agrees with the tables it summarises."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from importers.results.westminster import convert_historic_results as converter
from importers.results.westminster.geometry import constituency_sources

PAGE_DIR = Path(__file__).resolve().parents[2] / "electionmaps"
YEARS = (1997, 2001, 2005)


@pytest.fixture(scope="module")
def page() -> BeautifulSoup:
    html = (PAGE_DIR / "credits.html").read_text(encoding="utf-8")
    return BeautifulSoup(html, "html.parser")


def _text(page: BeautifulSoup) -> str:
    return " ".join(page.get_text(" ").split())


def _count(sources: Iterable[str]) -> str:
    """A table cell: the number of corrections, then how many came from each source."""
    by_source = Counter(sources)
    if not by_source:
        return "0"
    parts = (f"{source} {count}" for source, count in by_source.most_common())
    return f"{by_source.total()} ({', '.join(parts)})"


def _sources(year: int) -> tuple[list[str], list[str], list[str]]:
    """The source of each vote correction, party correction and added candidate."""
    return (
        [
            source
            for (when, _), votes in converter.VOTE_CORRECTIONS.items()
            for _, _, source in votes.values()
            if when == year
        ],
        [
            source
            for (when, _), parties in converter.PARTY_CORRECTIONS.items()
            for _, _, source in parties.values()
            if when == year
        ],
        [
            source
            for (when, _), (_, source) in converter.MISSING_CANDIDATES.items()
            if when == year
        ],
    )


def test_the_corrections_table_matches_the_converter(page: BeautifulSoup) -> None:
    rows = [
        [cell.get_text(strip=True) for cell in row(["th", "td"])]
        for row in page.select("#corrections tbody tr")
    ]
    assert rows == [
        [str(year), *(_count(sources) for sources in _sources(year))] for year in YEARS
    ]


def test_every_source_of_a_correction_is_explained(page: BeautifulSoup) -> None:
    used = {source for year in YEARS for kind in _sources(year) for source in kind}
    explained = {
        label.get_text().removesuffix(":") for label in page.select("li > strong")
    }
    assert explained == used


def test_the_doubtful_seats_match_the_converters_list(page: BeautifulSoup) -> None:
    listed = " ".join((converter.__doc__ or "").split())
    seats = 0
    for year in YEARS:
        match = re.search(rf"- {year}: ([^.]+)\.", listed)
        assert match is not None
        seats += len(match[1].split(","))
    shown = page.select_one("#doubtful-seats")
    assert shown is not None and shown.get_text() == str(seats)


def test_the_seat_counts_match_the_map_recipes(page: BeautifulSoup) -> None:
    text = _text(page)
    first, second = (constituency_sources.RECIPES[year] for year in (1997, 2005))
    assert f"one of {first.seats} seats for 1997 and 2001" in text
    assert f"one of {second.seats} seats for 2005" in text
    assert f"{first.gb_seats} seats on the first map and {second.gb_seats}" in text
    assert f"All {len(constituency_sources.NI_SEAT_NAMES)} seats, on both maps" in text


@pytest.mark.parametrize("name", ["1992", "Kimber", "Boundary Commission"])
def test_no_1992_source_is_named(page: BeautifulSoup, name: str) -> None:
    assert name not in str(page)


def test_the_maps_link_to_the_page() -> None:
    shell = json.loads(
        (PAGE_DIR / "data" / "map-modes-shell.json").read_text(encoding="utf-8")
    )
    credits_url = shell["parliamentFeatures"]["westminster"]["creditsUrl"]
    assert (PAGE_DIR / credits_url).resolve() == PAGE_DIR / "credits.html"


def test_the_page_links_back_to_the_maps_and_its_local_files_exist(
    page: BeautifulSoup,
) -> None:
    assert page.select_one('main a[href="./"]') is not None
    linked = [str(tag["href"]) for tag in page.select("link[href], a[href]")]
    linked += [str(tag["src"]) for tag in page.select("script[src]")]
    for url in linked:
        if url.startswith(("https://", "http://")):
            continue
        root = PAGE_DIR.parent if url.startswith("/") else PAGE_DIR
        assert (root / url.lstrip("/")).exists(), url
