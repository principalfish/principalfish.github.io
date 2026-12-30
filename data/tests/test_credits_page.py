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
YEARS = (1992, 1997, 2001, 2005)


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
    assert (
        f"{first.gb_seats} seats on the 1997 map and {second.gb_seats} on the" in text
    )
    assert f"all {len(constituency_sources.NI_SEAT_NAMES)} seats there" in text
    results_1992 = json.loads(
        (converter.INPUTS_DIR / "1992election.json").read_text(encoding="utf-8")
    )
    assert f"one of {len(results_1992)} seats for 1992" in text
    assert f"All {constituency_sources.SCOTLAND_1983_SEATS} seats, from the" in text


def test_the_scottish_commission_gets_its_exact_credit(page: BeautifulSoup) -> None:
    quotes = [" ".join(quote.get_text().split()) for quote in page("blockquote")]
    assert (
        "© Boundary Commission for Scotland, Local Government Boundary Commission for "
        "Scotland. Contains Ordnance Survey data © Crown copyright and database rights "
        "2013"
    ) in quotes


def test_the_other_1992_doubts_match_the_converters_list(page: BeautifulSoup) -> None:
    listed = " ".join((converter.__doc__ or "").split())
    text = _text(page)
    for in_converter, on_page in (
        (
            "Thirty 1992 figures in named parties",
            "Thirty figures for the parties named",
        ),
        ("by 1,996 in Mid Ulster", "by 1,996 in Mid Ulster"),
        ("Walthamstow lacks a Green", "Walthamstow lacks a Green"),
        ("Alliance vote may be 20 too high", "in South Antrim may be 20 too high"),
    ):
        assert in_converter in listed
        assert on_page in text


def test_the_later_maps_credit_their_sources(
    page: BeautifulSoup,
) -> None:
    section = page.select_one("#since-2010")
    assert section is not None
    text = " ".join(section.get_text(" ").split())
    assert "2010, 2015, 2017, 2019 and 2024" in text
    for covered in ("changed boundaries", "current parliament", "2016 EU referendum"):
        assert covered in text
    assert "The election figures, by-elections included, come from Wikipedia." in text
    licence = "https://creativecommons.org/licenses/by-sa/4.0/"
    assert section.select_one(f'a[href="{licence}"]') is not None
    for year in (2010, 2015, 2017, 2019, 2024):
        article = (
            f"https://en.wikipedia.org/wiki/{year}_United_Kingdom_general_election"
        )
        link = section.select_one(f'a[href="{article}"]')
        assert link is not None and link.get_text() == str(year)
    assert (
        "England, Scotland and Wales come from Ordnance Survey’s Boundary-Line." in text
    )
    assert section.select_one('a[href*="/open-government-licence/version/3/"]')
    assert "Contains OS data © Crown copyright and database right 2026" in text
    assert "The figures and the shapes are edited." in text
    assert "The EU referendum figures are Chris Hanretty’s" in text
    # Hanretty's estimates and the paper on how he made them.
    hanretty_links = {
        (
            "https://medium.com/@chrishanretty/final-estimates-of-the-leave-vote-or-"
            "areal-interpolation-and-the-uks-referendum-on-eu-membership-5490b6cab878"
            "#.4u4zxiklb"
        ),
        "https://dx.doi.org/10.1080/17457289.2017.1287081",
    }
    assert hanretty_links <= {str(link["href"]) for link in section.select("a[href]")}
    # Where Northern Ireland's shapes on these maps came from is not stated.
    assert "Northern Ireland" not in text


def test_parliament_and_ons_get_their_credits(page: BeautifulSoup) -> None:
    quotes = [" ".join(quote.get_text(" ").split()) for quote in page("blockquote")]
    assert (
        "Contains Parliamentary information licensed under the Open Parliament Licence "
        "v3.0."
    ) in quotes
    assert (
        "Source: Office for National Statistics licensed under the Open Government "
        "Licence v.3.0 Contains OS data © Crown copyright and database right 2026"
    ) in quotes
    # Once under the ONS maps, once under the Ordnance Survey ones.
    licence = (
        "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
    )
    assert len(page.select(f'a[href="{licence}"]')) == 2


def test_no_open_question_is_left_on_the_page(page: BeautifulSoup) -> None:
    source = str(page).lower()
    assert "to check" not in source
    assert "to-check" not in source
    assert "[year]" not in source


def test_the_page_introduces_every_election_it_covers(page: BeautifulSoup) -> None:
    description = page.select_one('meta[name="description"]')
    lead = page.select_one(".site-lead")
    assert description is not None and lead is not None
    for text in (str(description["content"]), " ".join(lead.get_text().split())):
        assert "general elections since 1992 and the 2016 EU referendum" in text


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
