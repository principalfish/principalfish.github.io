"""Save Parliament's results pages for the general elections of 1992 to 2005.

Reads https://api.parliament.uk/uk-general-elections: one page per general election,
listing its seats, and one page per seat, with every candidate's party and votes. About
2,600 pages, taken no faster than one a second, so a full run takes about an hour.

Pages are kept exactly as served, in a folder outside the repo::

    <folder>/<general election id>/seats.html       the election's list of seats
    <folder>/<general election id>/<seat id>.html   one seat's results

A page is saved only once it has been read and found to hold what it should, and it is
given its name in one step, so a file under one of these names is always a good page. A
run skips those, so one that stopped, or was stopped, carries on when started again.

Any refusal, error or unexpected page ends the run. Nothing is retried: if the site is
pushing back, look at why before starting again.

``parse_election_page`` and ``parse_seat_page`` read the saved pages.

Usage (from ``data/``):
    python importers/results/westminster/fetch_historic_results.py [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.request
from dataclasses import dataclass
from http.client import HTTPException, HTTPMessage
from pathlib import Path
from typing import IO
from urllib.error import HTTPError

from bs4 import BeautifulSoup, Tag

BASE_URL = "https://api.parliament.uk/uk-general-elections"
DEFAULT_OUT_DIR = Path.home() / "election-pages"
USER_AGENT = "election-maps-build"
TIMEOUT_SECONDS = 60
# Slept before every request, the first included, so that stopping and starting again
# can't go faster either.
SECONDS_BETWEEN_REQUESTS = 1.0
# The largest page, an election's list of seats, is about 80 KB.
MAX_PAGE_BYTES = 5 * 1024 * 1024
PROGRESS_EVERY = 100

RESULTS_HEADINGS = ["Candidate", "Party", "Votes"]
_SEAT_LINK = re.compile(re.escape(BASE_URL) + r"/elections/([0-9]+)")
_GENERAL_ELECTION_LINK = re.compile(
    re.escape(BASE_URL) + r"/general-elections/([0-9]+)"
)
_VOTES = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})*|[0-9]+")
_TURNOUT = re.compile(r"([0-9]+(?:\.[0-9]+)?)%")


class HistoricResultsError(Exception):
    """Base class for whatever ends a run."""


class PageError(HistoricResultsError):
    """Raised when a page doesn't hold what it should."""


class DownloadError(HistoricResultsError):
    """Raised when the site refuses a request, fails or can't be reached."""


@dataclass(frozen=True, slots=True)
class GeneralElection:
    """A general election: the site's id for it, its year and its number of seats."""

    id: int
    year: int
    seats: int


GENERAL_ELECTIONS = (
    GeneralElection(id=41, year=1992, seats=651),
    GeneralElection(id=42, year=1997, seats=659),
    GeneralElection(id=43, year=2001, seats=659),
    GeneralElection(id=44, year=2005, seats=646),
)


@dataclass(frozen=True, slots=True)
class SeatLink:
    """A seat in an election's list: the site's id for its results, and its name."""

    id: int
    name: str


@dataclass(frozen=True, slots=True)
class Candidate:
    """One row of a seat's results, worded as on the page ("Surname, First names")."""

    name: str
    party: str
    votes: int


@dataclass(frozen=True, slots=True)
class SeatPage:
    """A seat's results at one general election.

    Attributes:
        name: The seat's name.
        general_election_id: The site's id for the general election.
        turnout: Turnout as a percentage, or ``None`` if the page doesn't give it.
        candidates: Every candidate, in the page's order.
    """

    name: str
    general_election_id: int
    turnout: float | None
    candidates: tuple[Candidate, ...]


def _text(tag: Tag) -> str:
    return " ".join(tag.get_text().split())


def parse_election_page(html: bytes) -> list[SeatLink]:
    """Return the seats a general election's page links to, in its order.

    Raises:
        PageError: if it links to none, or to the same one twice.
    """
    seats: list[SeatLink] = []
    for link in BeautifulSoup(html, "html.parser", from_encoding="utf-8")("a"):
        match = _SEAT_LINK.fullmatch(str(link.get("href", "")))
        if match:
            seats.append(SeatLink(id=int(match[1]), name=_text(link)))
    if not seats:
        raise PageError("no seats listed")
    if len({seat.id for seat in seats}) < len(seats):
        raise PageError("a seat is listed twice")
    return seats


def parse_seat_page(html: bytes) -> SeatPage:
    """Return the results on a seat's page.

    Raises:
        PageError: if there is no results table, or a part of the page can't be read.
    """
    details: dict[str, Tag] = {}
    results: list[list[str]] | None = None
    for table in BeautifulSoup(html, "html.parser", from_encoding="utf-8")("table"):
        rows = [row("td") for row in table("tr")]
        if rows and [_text(cell) for cell in rows[0]] == RESULTS_HEADINGS:
            results = [[_text(cell) for cell in row] for row in rows[1:]]
        else:
            details |= {_text(row[0]): row[1] for row in rows if len(row) == 2}
    if not results:
        raise PageError("no results table")
    if "Constituency" not in details or "General election" not in details:
        raise PageError("no constituency or general election named")
    link = details["General election"].find("a")
    election = _GENERAL_ELECTION_LINK.fullmatch(
        str(link.get("href", "")) if isinstance(link, Tag) else ""
    )
    if election is None:
        raise PageError("no link to its general election")
    turnout = _text(details["Turnout"]) if "Turnout" in details else ""
    return SeatPage(
        name=_text(details["Constituency"]),
        general_election_id=int(election[1]),
        turnout=_parse_turnout(turnout) if turnout else None,
        candidates=tuple(_parse_candidate(row) for row in results),
    )


def _parse_turnout(text: str) -> float:
    match = _TURNOUT.fullmatch(text)
    if match is None:
        raise PageError(f"can't read the turnout {text!r}")
    return float(match[1])


def _parse_candidate(row: list[str]) -> Candidate:
    if len(row) != 3 or not all(row) or _VOTES.fullmatch(row[2]) is None:
        raise PageError(f"can't read the results row {row!r}")
    return Candidate(name=row[0], party=row[1], votes=int(row[2].replace(",", "")))


def election_page_path(out_dir: Path, election: GeneralElection) -> Path:
    """Return where an election's list of seats is saved."""
    return out_dir / str(election.id) / "seats.html"


def seat_page_path(out_dir: Path, election: GeneralElection, seat_id: int) -> Path:
    """Return where a seat's results page is saved."""
    return out_dir / str(election.id) / f"{seat_id}.html"


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Leaves a redirect unfollowed, so that urllib raises it as an HTTP error."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        return None


_OPENER = urllib.request.build_opener(_RefuseRedirects)


def download(url: str) -> bytes:
    """Wait out the gap between requests, then return the page at ``url``.

    Raises:
        DownloadError: on anything but a complete page from ``url`` itself.
    """
    time.sleep(SECONDS_BETWEEN_REQUESTS)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with _OPENER.open(request, timeout=TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise DownloadError(f"{url}: HTTP {response.status}")
            content: bytes = response.read(MAX_PAGE_BYTES + 1)
            # A read with a limit doesn't complain of a body that was cut short.
            if response.length:
                raise DownloadError(f"{url}: cut short or over {MAX_PAGE_BYTES} bytes")
    except HTTPError as err:
        raise DownloadError(f"{url}: HTTP {err.code} {err.reason}") from err
    # http.client lets a negative chunk size through to a read that raises ValueError.
    except (OSError, HTTPException, ValueError) as err:
        raise DownloadError(f"{url}: {err or type(err).__name__}") from err
    if len(content) > MAX_PAGE_BYTES:
        raise DownloadError(f"{url}: over {MAX_PAGE_BYTES} bytes")
    return content


def _save(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(content)
    part.replace(path)


def _check_seat_list(
    election: GeneralElection, content: bytes, where: str
) -> list[SeatLink]:
    try:
        seats = parse_election_page(content)
    except PageError as err:
        raise PageError(f"{where}: {err}") from err
    if len(seats) != election.seats:
        raise PageError(f"{where}: {len(seats)} seats listed, not {election.seats}")
    return seats


def read_seat_list(election: GeneralElection, out_dir: Path) -> list[SeatLink]:
    """Return an election's seats from its saved page.

    Raises:
        FileNotFoundError: if the page isn't saved.
        PageError: if it doesn't list the right number of seats.
    """
    path = election_page_path(out_dir, election)
    return _check_seat_list(election, path.read_bytes(), str(path))


def fetch_seat_list(election: GeneralElection, out_dir: Path) -> list[SeatLink]:
    """Return an election's seats, from its saved page or else from the site.

    Raises:
        DownloadError: if the page can't be had.
        PageError: if it doesn't list the right number of seats.
    """
    path = election_page_path(out_dir, election)
    if path.exists():
        return read_seat_list(election, out_dir)
    url = f"{BASE_URL}/general-elections/{election.id}"
    content = download(url)
    seats = _check_seat_list(election, content, url)
    _save(path, content)
    return seats


def fetch_seat(election: GeneralElection, seat: SeatLink, out_dir: Path) -> bool:
    """Save a seat's page unless it is there; return whether it had to be fetched.

    Raises:
        DownloadError: if the page can't be had.
        PageError: if it has no results, or is for another seat or election.
    """
    path = seat_page_path(out_dir, election, seat.id)
    if path.exists():
        return False
    url = f"{BASE_URL}/elections/{seat.id}"
    content = download(url)
    try:
        page = parse_seat_page(content)
    except PageError as err:
        raise PageError(f"{url}: {err}") from err
    if (page.general_election_id, page.name) != (election.id, seat.name):
        raise PageError(
            f"{url}: is {page.name} at general election {page.general_election_id}, "
            f"not {seat.name} at {election.id}"
        )
    _save(path, content)
    return True


def fetch_election(election: GeneralElection, out_dir: Path) -> None:
    """Save every page of one general election that isn't there yet."""
    seats = fetch_seat_list(election, out_dir)
    fetched = 0
    for done, seat in enumerate(seats, start=1):
        fetched += fetch_seat(election, seat, out_dir)
        if done % PROGRESS_EVERY == 0:
            print(f"{election.year}: {done} of {len(seats)} seats", flush=True)
    print(
        f"{election.year}: all {len(seats)} seats saved, {fetched} of them fetched now",
        flush=True,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: save every page, or say what ended the run and return 1."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        metavar="DIR",
        help=f"Where to keep the pages, outside the repo (default: {DEFAULT_OUT_DIR})",
    )
    args = parser.parse_args(argv)
    try:
        for election in GENERAL_ELECTIONS:
            fetch_election(election, args.out_dir)
    except HistoricResultsError as err:
        print(f"Stopped: {err}", file=sys.stderr)
        print("Pages saved so far are kept; run again to carry on.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
