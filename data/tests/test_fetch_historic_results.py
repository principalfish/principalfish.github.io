"""Tests for the fetcher of Parliament's results pages, 1992 to 2005.

The connection is replaced below urllib's opener, so its handling of errors and
redirects is the real thing while nothing touches the network. Pages are small copies of
the site's, and are saved under ``tmp_path``.
"""

from __future__ import annotations

import io
import re
import socket
import time
import urllib.request
from collections.abc import Callable
from email.message import Message
from http.client import HTTPResponse, IncompleteRead
from pathlib import Path
from typing import cast
from urllib.response import addinfourl

import pytest

from importers.results.westminster import fetch_historic_results as fetcher
from importers.results.westminster.fetch_historic_results import (
    BASE_URL,
    GENERAL_ELECTIONS,
    Candidate,
    DownloadError,
    GeneralElection,
    PageError,
    SeatLink,
    parse_election_page,
    parse_seat_page,
)
from tests.historic_results_pages import (
    ROWS,
    election_page,
    seat_page,
    seat_page_without_results,
)

ELECTION = GeneralElection(id=44, year=2005, seats=2)
ABERAVON = SeatLink(id=24451, name="Aberavon")
YNYS_MON = SeatLink(id=25096, name="Ynys Môn")
LIST_URL = f"{BASE_URL}/general-elections/44"
ABERAVON_URL = f"{BASE_URL}/elections/24451"
YNYS_MON_URL = f"{BASE_URL}/elections/25096"


class Site:
    """Stands in for the site: the page or failure at each URL, and what was asked."""

    def __init__(self) -> None:
        self.pages: dict[str, bytes | int | Exception] = {
            LIST_URL: election_page(ABERAVON, YNYS_MON),
            ABERAVON_URL: seat_page(),
            YNYS_MON_URL: seat_page("Ynys Môn"),
        }
        self.bytes_owed = 0
        # Requests and waits, in the order they happened.
        self.events: list[str | float] = []

    @property
    def requested(self) -> list[str]:
        return [event for event in self.events if isinstance(event, str)]

    def respond(self, request: urllib.request.Request) -> addinfourl:
        self.events.append(request.full_url)
        page = self.pages[request.full_url]
        if isinstance(page, Exception):
            raise page
        headers = Message()
        # Only a redirect status makes urllib look at this.
        headers["Location"] = ABERAVON_URL
        status = page if isinstance(page, int) else 200
        body = b"" if isinstance(page, int) else page
        response = addinfourl(io.BytesIO(body), headers, request.full_url, status)
        # http.client's responses have these two; addinfourl doesn't declare them.
        vars(response).update(msg="status text", length=self.bytes_owed)
        return response


@pytest.fixture(autouse=True)
def site(monkeypatch: pytest.MonkeyPatch) -> Site:
    fake = Site()
    respond: Callable[..., addinfourl] = lambda _, request: fake.respond(request)
    monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", respond)
    monkeypatch.setattr(time, "sleep", fake.events.append)
    monkeypatch.setattr(fetcher, "GENERAL_ELECTIONS", (ELECTION,))
    return fake


def run(out_dir: Path) -> int:
    return fetcher.main(["--out-dir", str(out_dir)])


def saved(out_dir: Path) -> set[str]:
    return {
        str(path.relative_to(out_dir)) for path in out_dir.rglob("*") if path.is_file()
    }


class TestSeatPage:
    def test_candidates_parties_votes_and_turnout_are_read(self) -> None:
        page = parse_seat_page(seat_page("Ynys Môn"))
        assert page.name == "Ynys Môn"
        assert page.general_election_id == 44
        assert page.turnout == 59.4
        assert page.candidates == (
            Candidate("Francis, Hywel", "Labour", 18077),
            Candidate("Waller, Claire", "Liberal Democrats", 4140),
            Candidate("Wright, Jim", "Veritas", 768),
        )

    def test_missing_turnout_is_none(self) -> None:
        assert parse_seat_page(seat_page(turnout="")).turnout is None

    def test_unreadable_turnout_is_refused(self) -> None:
        with pytest.raises(PageError, match="turnout 'unknown'"):
            parse_seat_page(seat_page(turnout="unknown"))

    @pytest.mark.parametrize("page", [seat_page_without_results(), seat_page(rows=[])])
    def test_page_without_results_is_refused(self, page: bytes) -> None:
        with pytest.raises(PageError, match="no results table"):
            parse_seat_page(page)

    @pytest.mark.parametrize("label", ["Constituency", "General election"])
    def test_page_without_its_seat_or_election_is_refused(self, label: str) -> None:
        page = seat_page().replace(f"<td>{label}</td>".encode(), b"<td>Other</td>")
        with pytest.raises(PageError, match="no constituency or general election"):
            parse_seat_page(page)

    @pytest.mark.parametrize("href", [f"{BASE_URL}/years/42", "/general-elections/44"])
    def test_page_without_a_general_election_link_is_refused(self, href: str) -> None:
        page = seat_page().replace(LIST_URL.encode(), href.encode())
        with pytest.raises(PageError, match="no link to its general election"):
            parse_seat_page(page)

    @pytest.mark.parametrize(
        "row",
        [
            ("Francis, Hywel", "Labour", ""),
            ("Francis, Hywel", "Labour", "18,07"),
            ("Francis, Hywel", "Labour", "-5"),
            ("Francis, Hywel", "", "18,077"),
        ],
    )
    def test_unreadable_row_is_refused(self, row: tuple[str, str, str]) -> None:
        with pytest.raises(PageError, match="can't read the results row"):
            parse_seat_page(seat_page(rows=[*ROWS, row]))


class TestElectionPage:
    def test_seat_ids_and_names_are_read(self) -> None:
        page = election_page(ABERAVON, YNYS_MON)
        assert parse_election_page(page) == [ABERAVON, YNYS_MON]

    def test_links_elsewhere_are_ignored(self) -> None:
        links = b"".join(
            b'<a href="%s">Aberavon</a>' % href
            for href in (
                b"https://example.com/uk-general-elections/elections/1",
                BASE_URL.encode() + b"/elections/1/../../admin",
                BASE_URL.encode() + b"/elections/one",
            )
        )
        assert parse_election_page(links + election_page(ABERAVON)) == [ABERAVON]

    def test_page_without_seats_is_refused(self) -> None:
        with pytest.raises(PageError, match="no seats listed"):
            parse_election_page(election_page())

    def test_repeated_seat_is_refused(self) -> None:
        with pytest.raises(PageError, match="listed twice"):
            parse_election_page(election_page(ABERAVON, ABERAVON))


class TestRun:
    def test_every_page_is_saved_as_served(self, site: Site, tmp_path: Path) -> None:
        assert run(tmp_path) == 0
        assert saved(tmp_path) == {"44/seats.html", "44/24451.html", "44/25096.html"}
        path = fetcher.seat_page_path(tmp_path, ELECTION, YNYS_MON.id)
        assert path.read_bytes() == site.pages[YNYS_MON_URL]

    def test_each_request_waits_a_second_first(
        self, site: Site, tmp_path: Path
    ) -> None:
        run(tmp_path)
        assert site.events == [1.0, LIST_URL, 1.0, ABERAVON_URL, 1.0, YNYS_MON_URL]

    def test_second_run_fetches_nothing(self, site: Site, tmp_path: Path) -> None:
        run(tmp_path)
        site.events.clear()
        assert run(tmp_path) == 0
        assert site.events == []

    def test_stopped_run_carries_on_where_it_was(
        self, site: Site, tmp_path: Path
    ) -> None:
        good = site.pages[YNYS_MON_URL]
        site.pages[YNYS_MON_URL] = 503
        assert run(tmp_path) == 1
        site.pages[YNYS_MON_URL] = good
        site.events.clear()
        assert run(tmp_path) == 0
        assert site.requested == [YNYS_MON_URL]

    def test_half_written_page_is_fetched_again(
        self, site: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        write_bytes = Path.write_bytes

        def cut_off(path: Path, content: bytes) -> int:
            write_bytes(path, content[:100])
            raise KeyboardInterrupt

        with monkeypatch.context() as patch:
            patch.setattr(Path, "write_bytes", cut_off)
            with pytest.raises(KeyboardInterrupt):
                fetcher.fetch_seat(ELECTION, ABERAVON, tmp_path)
        assert fetcher.fetch_seat(ELECTION, ABERAVON, tmp_path)
        path = fetcher.seat_page_path(tmp_path, ELECTION, ABERAVON.id)
        assert path.read_bytes() == site.pages[ABERAVON_URL]

    def test_progress_and_final_count_are_printed(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(fetcher, "PROGRESS_EVERY", 1)
        run(tmp_path)
        assert capsys.readouterr().out.splitlines() == [
            "2005: 1 of 2 seats",
            "2005: 2 of 2 seats",
            "2005: all 2 seats saved, 2 of them fetched now",
        ]


class TestStopping:
    """Whatever goes wrong at one seat ends the run there, with that page unsaved."""

    @pytest.mark.parametrize(
        ("page", "message"),
        [
            (seat_page_without_results(), "no results table"),
            (seat_page("Aberdeen North"), "is Aberdeen North at general election 44"),
            (seat_page(election=43), "is Aberavon at general election 43"),
            (403, "HTTP 403"),
            (429, "HTTP 429"),
            (500, "HTTP 500"),
            (302, "HTTP 302"),
            (204, "HTTP 204"),
            (TimeoutError("timed out"), "timed out"),
            (IncompleteRead(b"<html>", 900), "IncompleteRead"),
        ],
    )
    def test_run_stops(
        self,
        site: Site,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        page: bytes | int | Exception,
        message: str,
    ) -> None:
        site.pages[ABERAVON_URL] = page
        assert run(tmp_path) == 1
        assert site.requested == [LIST_URL, ABERAVON_URL]
        assert saved(tmp_path) == {"44/seats.html"}
        error = capsys.readouterr().err
        assert f"Stopped: {ABERAVON_URL}: " in error
        assert message in error

    @pytest.mark.parametrize(
        ("page", "message"),
        [
            (election_page(), "no seats listed"),
            (election_page(ABERAVON, ABERAVON), "a seat is listed twice"),
        ],
    )
    def test_bad_seat_list_stops_the_run(
        self,
        site: Site,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        page: bytes,
        message: str,
    ) -> None:
        site.pages[LIST_URL] = page
        assert run(tmp_path) == 1
        assert saved(tmp_path) == set()
        assert f"Stopped: {LIST_URL}: {message}" in capsys.readouterr().err

    def test_wrong_number_of_seats_stops_the_run(
        self, site: Site, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        site.pages[LIST_URL] = election_page(ABERAVON)
        assert run(tmp_path) == 1
        assert site.requested == [LIST_URL]
        assert saved(tmp_path) == set()
        assert "1 seats listed, not 2" in capsys.readouterr().err

    def test_negative_chunk_size_stops_the_run(
        self,
        site: Site,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        raw = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n-5\r\n<html>"

        class Connection:
            """As much of a socket as ``HTTPResponse`` uses."""

            def makefile(self, _: str) -> io.BufferedReader:
                return io.BufferedReader(io.BytesIO(raw))

        def respond(*_: object) -> HTTPResponse:
            response = HTTPResponse(cast(socket.socket, Connection()))
            response.begin()
            return response

        monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", respond)
        assert run(tmp_path) == 1
        assert saved(tmp_path) == set()
        assert f"Stopped: {LIST_URL}: " in capsys.readouterr().err

    def test_page_cut_short_is_refused(self, site: Site) -> None:
        site.bytes_owed = 900
        with pytest.raises(DownloadError, match="cut short"):
            fetcher.download(ABERAVON_URL)

    def test_oversized_page_is_refused(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(fetcher, "MAX_PAGE_BYTES", 100)
        with pytest.raises(DownloadError, match=re.escape("over 100 bytes")):
            fetcher.download(ABERAVON_URL)


def test_elections_have_the_published_seat_counts() -> None:
    assert [(e.id, e.year, e.seats) for e in GENERAL_ELECTIONS] == [
        (41, 1992, 651),
        (42, 1997, 659),
        (43, 2001, 659),
        (44, 2005, 646),
    ]
