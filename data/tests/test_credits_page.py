"""Checks that the UK maps' credits page names every source and required credit."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup, Tag

from importers.results.westminster import convert_historic_results as converter

PAGE_DIR = Path(__file__).resolve().parents[2] / "electionmaps"

# How the page names each source in the converter's correction tables. "Published total"
# is worked out from national totals, so it is no source to credit.
CORRECTION_CREDITS = {
    "Wikipedia": "Wikipedia",
    "BBC": "the BBC",
    "Kimber": "Richard Kimber",
    "Commons Library": "the House of Commons Library (via politicsresources.net)",
}
UNCREDITED = {"Published total"}

OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
ONS = "Office for National Statistics"
PARLCONST = "parlconst.org"
SCOTLAND = "Boundary Commission for Scotland"
BOUNDARY_LINE = "Ordnance Survey Boundary-Line"
BOUNDARY_LINE_PAGE = "https://www.ordnancesurvey.co.uk/products/boundary-line"
ONS_PAGE = (
    "https://www.data.gov.uk/dataset/c6f9c53b-e2ba-487f-925e-0d8e8064651a/"
    "westminster-parliamentary-constituencies-2001-and-2005-boundaries-gb-bfe"
)
PARLCONST_PAGE = "https://www.parlconst.org/constituency-maps"
SCOTLAND_PAGE = (
    "https://www.bcomm-scotland.independent.gov.uk/boundary-maps/"
    "boundary-maps-data-files/"
)
PARLIAMENT_PAGE = "https://api.parliament.uk/uk-general-elections"
BBC_PAGE = "http://news.bbc.co.uk/hi/english/static/vote2001/results_constituencies/"
REPUBLISHER_PAGE = "https://www.politicsresources.net/area/uk/ge97.htm"


@pytest.fixture(scope="module")
def page() -> BeautifulSoup:
    html = (PAGE_DIR / "credits.html").read_text(encoding="utf-8")
    return BeautifulSoup(html, "html.parser")


def _text(tag: Tag) -> str:
    return " ".join(tag.get_text().split())


def _item(page: BeautifulSoup, list_id: str, label: str) -> Tag:
    """The entry of a list on the page that starts with ``label`` in bold."""
    for item in page.select(f"#{list_id} > li"):
        if item.strong is not None and _text(item.strong) == label:
            return item
    raise AssertionError(f"no {label!r} in #{list_id}")


def _correction_sources(years: tuple[int, ...]) -> set[str]:
    """The sources of every correction the converter makes to those years."""
    used: set[str] = set()
    for (year, _), votes in converter.VOTE_CORRECTIONS.items():
        if year in years:
            used.update(source for _, _, source in votes.values())
    for (year, _), parties in converter.PARTY_CORRECTIONS.items():
        if year in years:
            used.update(source for _, _, source in parties.values())
    for (year, _), (_, source) in converter.MISSING_CANDIDATES.items():
        if year in years:
            used.add(source)
    return used


@pytest.mark.parametrize(
    ("label", "years"),
    [("1992", (1992,)), ("1997, 2001 and 2005", (1997, 2001, 2005))],
)
def test_each_map_names_the_sources_of_its_corrections(
    page: BeautifulSoup, label: str, years: tuple[int, ...]
) -> None:
    text = _text(_item(page, "sources", label))
    match = re.search(r"with corrections from (.+)\.$", text)
    assert match is not None
    named = re.split(r", | and ", match[1])
    used = _correction_sources(years) - UNCREDITED
    assert sorted(named) == sorted(CORRECTION_CREDITS[source] for source in used)


def test_the_correction_groups_cover_every_corrected_year() -> None:
    tables = (
        converter.VOTE_CORRECTIONS,
        converter.PARTY_CORRECTIONS,
        converter.MISSING_CANDIDATES,
    )
    assert {year for table in tables for year, _ in table} == {1992, 1997, 2001, 2005}


@pytest.mark.parametrize(
    ("label", "boundaries", "results"),
    [
        ("1992", f"{PARLCONST}, {SCOTLAND}, {ONS}", "UK Parliament"),
        ("1997, 2001 and 2005", f"{ONS}, {PARLCONST}", "UK Parliament"),
        (
            "2010 to today",
            f"{BOUNDARY_LINE} (Great Britain)",
            "Wikipedia (2010, 2015, 2017, 2019, 2024)",
        ),
        (
            "2016 EU referendum",
            f"{BOUNDARY_LINE} (Great Britain)",
            "Chris Hanretty’s estimates and the paper behind them",
        ),
    ],
)
def test_each_map_names_its_sources(
    page: BeautifulSoup, label: str, boundaries: str, results: str
) -> None:
    item = _item(page, "sources", label)
    lines = [_text(line) for line in item("p")]
    assert len(lines) == 2
    assert lines[0] == f"Boundaries: {boundaries}."
    assert lines[1].startswith(f"Results: {results}")


def test_the_page_covers_no_other_maps(page: BeautifulSoup) -> None:
    assert len(page.select("#sources > li")) == 4


def _links(page: BeautifulSoup, label: str) -> dict[str, str]:
    """Where each link of a map's sources goes, by its text."""
    links = _item(page, "sources", label).select("a")
    return {_text(link): str(link["href"]) for link in links}


def test_the_sources_are_linked(page: BeautifulSoup) -> None:
    assert _links(page, "1992") == {
        PARLCONST: PARLCONST_PAGE,
        SCOTLAND: SCOTLAND_PAGE,
        ONS: ONS_PAGE,
        "UK Parliament": PARLIAMENT_PAGE,
    }
    assert _links(page, "1997, 2001 and 2005") == {
        ONS: ONS_PAGE,
        PARLCONST: PARLCONST_PAGE,
        "UK Parliament": PARLIAMENT_PAGE,
        "the BBC": BBC_PAGE,
        "politicsresources.net": REPUBLISHER_PAGE,
    }
    articles = {
        str(year): (
            f"https://en.wikipedia.org/wiki/{year}_United_Kingdom_general_election"
        )
        for year in (2010, 2015, 2017, 2019, 2024)
    }
    assert _links(page, "2010 to today") == {
        BOUNDARY_LINE: BOUNDARY_LINE_PAGE,
        **articles,
    }
    # Hanretty's estimates and the paper on how he made them.
    assert _links(page, "2016 EU referendum") == {
        BOUNDARY_LINE: BOUNDARY_LINE_PAGE,
        "estimates": (
            "https://medium.com/@chrishanretty/final-estimates-of-the-leave-vote-or-"
            "areal-interpolation-and-the-uks-referendum-on-eu-membership-5490b6cab878"
            "#.4u4zxiklb"
        ),
        "the paper behind them": "https://dx.doi.org/10.1080/17457289.2017.1287081",
    }


@pytest.mark.parametrize(
    ("label", "credit", "licence"),
    [
        (
            ONS,
            (
                "Source: Office for National Statistics licensed under the Open Government "
                "Licence v.3.0. Contains OS data © Crown copyright and database right 2026."
            ),
            OGL,
        ),
        (
            "Ordnance Survey",
            (
                "Open Government Licence v3.0. Contains OS data © Crown copyright and "
                "database right 2026."
            ),
            OGL,
        ),
        (
            PARLCONST,
            (
                "CC BY 4.0. Based on Ordnance Survey and Ordnance Survey of Northern "
                "Ireland data."
            ),
            "https://creativecommons.org/licenses/by/4.0/",
        ),
        (
            SCOTLAND,
            (
                "© Boundary Commission for Scotland, Local Government Boundary Commission "
                "for Scotland. Contains Ordnance Survey data © Crown copyright and database "
                "rights 2013."
            ),
            None,
        ),
        (
            "UK Parliament",
            (
                "Contains Parliamentary information licensed under the Open Parliament "
                "Licence v3.0."
            ),
            (
                "https://www.parliament.uk/site-information/copyright-parliament/"
                "open-parliament-licence/"
            ),
        ),
        (
            "Wikipedia",
            "CC BY-SA 4.0.",
            "https://creativecommons.org/licenses/by-sa/4.0/",
        ),
    ],
)
def test_each_source_gets_its_exact_credit_and_licence(
    page: BeautifulSoup, label: str, credit: str, licence: str | None
) -> None:
    item = _item(page, "licences", f"{label}:")
    assert _text(item) == f"{label}: {credit}"
    links = [link["href"] for link in item.select("a")]
    assert links == ([] if licence is None else [licence])


def test_the_page_says_that_the_maps_are_edited(page: BeautifulSoup) -> None:
    lead = page.select_one(".site-lead")
    assert lead is not None
    assert "Boundaries and figures are edited." in _text(lead)


def test_the_origin_of_later_northern_ireland_shapes_is_not_stated(
    page: BeautifulSoup,
) -> None:
    for label in ("2010 to today", "2016 EU referendum"):
        assert "Northern Ireland" not in _text(_item(page, "sources", label))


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
