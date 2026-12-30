"""Tests for the converter of Parliament's results pages, and the inputs it wrote."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from importers.results.westminster import convert_historic_results as converter
from importers.results.westminster.convert_historic_results import (
    ConversionError,
    SeatResult,
)
from importers.results.westminster.fetch_historic_results import (
    Candidate,
    GeneralElection,
    PageError,
    SeatLink,
    SeatPage,
    election_page_path,
    parse_seat_page,
    seat_page_path,
)
from tests.historic_results_pages import (
    election_page,
    seat_page,
    seat_page_without_results,
)

SEATS = {1992: 651, 1997: 659, 2001: 659, 2005: 646}
# National votes that must equal the published ones: UK Political Info's, and for the
# Referendum Party and UKIP those in Wikipedia's article on each election. The parties
# left out are a little off, or have no single published total.
NATIONAL_VOTES = {
    1992: {
        "plaidcymru": 156796,
        "uu": 271049,
        "sdlp": 184445,
        "dup": 103039,
        "sinnfein": 78291,
        "ulsterpopularunionist": 19305,
    },
    1997: {
        "conservative": 9600943,
        "labour": 13518167,
        "libdems": 5242947,
        "snp": 621550,
        "plaidcymru": 161030,
        "referendum": 811849,
        "ukip": 105722,
        "uu": 258349,
        "sdlp": 190814,
        "dup": 107348,
        "sinnfein": 126921,
        "ukunionist": 12817,
    },
    2001: {
        "libdems": 4814321,
        "snp": 464314,
        "plaidcymru": 195893,
        "ukip": 390563,
        "uu": 216839,
        "sdlp": 169865,
        "dup": 181999,
        "sinnfein": 175933,
    },
    2005: {
        "labour": 9552436,
        "snp": 412267,
        "plaidcymru": 174838,
        "ukip": 605973,
        "uu": 127414,
        "sdlp": 125626,
        "dup": 241856,
        "sinnfein": 174530,
    },
}
# The files' own national votes where they aren't the published ones. These are our
# figures, not a source's: they are here so that losing or mistyping a correction shows.
OWN_NATIONAL_VOTES = {
    1992: {"conservative": 14093030, "labour": 11559849, "libdems": 5999499},
    1997: {"green": 63991},
    2001: {"conservative": 8357587, "labour": 10724955},
    2005: {"conservative": 8784916, "libdems": 5985414},
}
# Published totals, written out here so that a change to the converter's own table shows.
SEATS_WON = {
    1992: {
        "conservative": 336,
        "labour": 271,
        "libdems": 20,
        "uu": 9,
        "plaidcymru": 4,
        "sdlp": 4,
        "dup": 3,
        "snp": 3,
        "ulsterpopularunionist": 1,
    },
    1997: {
        "labour": 418,
        "conservative": 165,
        "libdems": 46,
        "uu": 10,
        "snp": 6,
        "plaidcymru": 4,
        "sdlp": 3,
        "dup": 2,
        "sinnfein": 2,
        "other": 2,
        "ukunionist": 1,
    },
    2001: {
        "labour": 412,
        "conservative": 166,
        "libdems": 52,
        "uu": 6,
        "dup": 5,
        "snp": 5,
        "plaidcymru": 4,
        "sinnfein": 4,
        "sdlp": 3,
        "healthconcern": 1,
        "other": 1,
    },
    2005: {
        "labour": 355,
        "conservative": 198,
        "libdems": 62,
        "dup": 9,
        "snp": 6,
        "sinnfein": 5,
        "plaidcymru": 3,
        "sdlp": 3,
        "other": 2,
        "healthconcern": 1,
        "respect": 1,
        "uu": 1,
    },
}
YEARS = sorted(SEATS)

ELECTION = GeneralElection(id=44, year=2005, seats=2)
MAP = {"Aberavon": "wales", "Ynys Mon": "wales"}


def convert(*rows: tuple[str, int]) -> SeatResult:
    """Convert a seat contested by these parties, each with a candidate named for it."""
    candidates = tuple(
        Candidate(f"{party}, Pat", party, votes) for party, votes in rows
    )
    return converter.convert_seat(SeatPage("Seat", 44, 60.0, candidates), "wales")


def totals(result: SeatResult) -> dict[str, int]:
    return {key: party["total"] for key, party in result["partyInfo"].items()}


def save_pages(
    pages_dir: Path, *names: str, election: GeneralElection = ELECTION
) -> None:
    seats = [SeatLink(number, name) for number, name in enumerate(names, start=1)]
    path = election_page_path(pages_dir, election)
    path.parent.mkdir(parents=True)
    path.write_bytes(election_page(*seats))
    for seat in seats:
        page = seat_page_path(pages_dir, election, seat.id)
        page.write_bytes(seat_page(seat.name))


class TestParties:
    @pytest.mark.parametrize("label", ["Labour", "Labour Co-op", "Labour Co-Op"])
    def test_labour_co_op_counts_as_labour(self, label: str) -> None:
        result = convert((label, 10), ("Conservative", 5))
        assert totals(result) == {"labour": 10, "conservative": 5}
        assert result["seatInfo"]["current"] == "labour"

    def test_small_parties_are_added_up_as_others(self) -> None:
        result = convert(
            ("Labour", 10), ("Natural Law", 3), ("Independent", 2), ("Veritas", 1)
        )
        assert totals(result) == {"labour": 10, "others": 6}
        assert result["partyInfo"]["others"]["name"] == "Others"

    @pytest.mark.parametrize(
        ("label", "key"),
        [
            ("Referendum", "referendum"),
            ("Health Concern", "healthconcern"),
            ("Respect", "respect"),
            ("UK Unionist", "ukunionist"),
            ("NI Conservatives", "conservative"),
            ("Plaid Cymru-Greens Alliance", "plaidcymru"),
            ("UKIP", "ukip"),
            ("Greens", "green"),
            ("Scottish Greens", "green"),
            ("Greens (NI)", "green"),
            ("Alliance", "alliance"),
        ],
    )
    def test_named_party_keeps_its_votes_where_it_lost(
        self, label: str, key: str
    ) -> None:
        assert totals(convert(("Labour", 10), (label, 4), ("BNP", 1))) == {
            "labour": 10,
            key: 4,
            "others": 1,
        }

    @pytest.mark.parametrize(
        "label",
        ["Independent Green", "ProLife Alliance", "Struck off Doctors Alliance"],
    )
    def test_party_with_a_similar_label_stays_in_others(self, label: str) -> None:
        assert totals(convert(("Labour", 10), (label, 4))) == {
            "labour": 10,
            "others": 4,
        }

    @pytest.mark.parametrize("label", ["Independent", "Speaker"])
    def test_winner_without_a_party_is_other(self, label: str) -> None:
        result = convert((label, 10), ("SNP", 5), ("Independent", 2))
        assert totals(result) == {"other": 10, "snp": 5, "others": 2}
        assert result["partyInfo"]["other"]["name"] == f"Pat {label}"
        assert result["seatInfo"]["current"] == "other"

    def test_two_candidates_of_one_party_are_added_up(self) -> None:
        result = convert(("Labour", 10), ("Conservative", 2), ("Conservative", 4))
        assert totals(result) == {"labour": 10, "conservative": 6}

    def test_winner_from_an_unnamed_party_is_refused(self) -> None:
        with pytest.raises(ConversionError, match="won by Monster Raving Loony"):
            convert(("Monster Raving Loony", 10), ("Labour", 5))

    def test_label_belongs_to_one_party(self) -> None:
        labels = [
            label for labels in converter.NAMED_PARTIES.values() for label in labels
        ]
        assert len(labels) == len(set(labels))
        assert not {"other", "others"} & converter.NAMED_PARTIES.keys()


class TestSeat:
    def test_seat_details(self) -> None:
        assert convert(("BNP", 3), ("Labour", 10), ("Veritas", 4))["seatInfo"] == {
            "electorate": None,
            "majority": 6,
            "region": "wales",
            "current": "labour",
        }

    def test_votes_in_equal_votes_out(self) -> None:
        labels = [*converter.PARTY_KEYS, "Speaker", "Independent", "Natural Law"]
        rows = [(label, 1000 + number) for number, label in enumerate(labels)]
        # The winner's label comes twice, first to win and then to lose.
        rows.append(("Independent", 9000))
        assert sum(totals(convert(*rows)).values()) == sum(votes for _, votes in rows)

    def test_tie_is_refused(self) -> None:
        with pytest.raises(ConversionError, match="tie"):
            convert(("Labour", 10), ("Conservative", 10))

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("Cormack, Sir Patrick", "Sir Patrick Cormack"),
            ("Öpik, Lembit", "Lembit Öpik"),
            ("Bishop", "Bishop"),
        ],
    )
    def test_candidate_names_are_turned_round(self, name: str, expected: str) -> None:
        assert converter.candidate_name(name) == expected


ABERAVON = parse_seat_page(seat_page())
CORRECTED = (2005, "Aberavon")


class TestCorrections:
    @pytest.fixture(autouse=True)
    def corrections(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Correct one vote and one party, and add a candidate, on the sample page."""
        for table, corrections in (
            ("VOTE_CORRECTIONS", {"Liberal Democrats": (4140, 5140, "BBC")}),
            ("PARTY_CORRECTIONS", {"Wright, Jim": ("Veritas", "UKIP", "BBC")}),
            (
                "MISSING_CANDIDATES",
                (Candidate("Evans, Philip", "Plaid Cymru", 3545), "BBC"),
            ),
        ):
            monkeypatch.setattr(converter, table, {CORRECTED: corrections})

    def test_votes_party_and_missing_candidate_are_put_right(self) -> None:
        page = converter.correct_page(ABERAVON, *CORRECTED)
        assert page.candidates == (
            Candidate("Francis, Hywel", "Labour", 18077),
            Candidate("Waller, Claire", "Liberal Democrats", 5140),
            Candidate("Wright, Jim", "UKIP", 768),
            Candidate("Evans, Philip", "Plaid Cymru", 3545),
        )

    def test_converted_election_is_corrected(self, tmp_path: Path) -> None:
        save_pages(tmp_path, "Aberavon", "Ynys Môn")
        results = converter.convert_election(ELECTION, tmp_path, MAP)
        assert totals(results["Aberavon"])["libdems"] == 5140
        assert totals(results["Ynys Mon"])["libdems"] == 4140

    @pytest.mark.parametrize("key", [(2001, "Aberavon"), (2005, "Bath")])
    def test_other_seats_and_years_are_left_alone(self, key: tuple[int, str]) -> None:
        assert converter.correct_page(ABERAVON, *key) == ABERAVON

    @pytest.mark.parametrize(
        ("table", "correction", "message"),
        [
            (
                "VOTE_CORRECTIONS",
                {"Liberal Democrats": (4141, 5140, "BBC")},
                "doesn't show Liberal Democrats 4141",
            ),
            (
                "PARTY_CORRECTIONS",
                {"Wright, Jim": ("Labour", "UKIP", "BBC")},
                "doesn't show Wright, Jim as Labour",
            ),
            (
                "MISSING_CANDIDATES",
                (Candidate("Waller, Claire", "Liberal Democrats", 4140), "BBC"),
                "now has a Liberal Democrats",
            ),
        ],
    )
    def test_error_no_longer_on_the_page_stops_the_run(
        self,
        monkeypatch: pytest.MonkeyPatch,
        table: str,
        correction: object,
        message: str,
    ) -> None:
        monkeypatch.setattr(converter, table, {CORRECTED: correction})
        with pytest.raises(ConversionError, match=message):
            converter.correct_page(ABERAVON, *CORRECTED)

    def test_correction_that_changes_the_winner_is_refused(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        correction = {CORRECTED: {"Liberal Democrats": (4140, 41400, "BBC")}}
        monkeypatch.setattr(converter, "VOTE_CORRECTIONS", correction)
        with pytest.raises(ConversionError, match="change the winner"):
            converter.correct_page(ABERAVON, *CORRECTED)


class TestElection:
    def test_pages_become_results_under_the_map_names(self, tmp_path: Path) -> None:
        save_pages(tmp_path, "Ynys Môn", "Aberavon")
        results = converter.convert_election(ELECTION, tmp_path, MAP)
        assert list(results) == ["Aberavon", "Ynys Mon"]
        # The votes of the page's three candidates, one of them from a small party.
        assert totals(results["Ynys Mon"]) == {
            "labour": 18077,
            "libdems": 4140,
            "others": 768,
        }
        assert results["Ynys Mon"]["partyInfo"]["labour"]["name"] == "Hywel Francis"

    def test_unmatched_seat_name_stops_the_run(self, tmp_path: Path) -> None:
        save_pages(tmp_path, "Aberavon", "Avalon")
        with pytest.raises(ConversionError, match="no seat on the map called Avalon"):
            converter.convert_election(ELECTION, tmp_path, MAP)

    def test_map_seat_without_a_result_stops_the_run(self, tmp_path: Path) -> None:
        save_pages(tmp_path, "Aberavon", "Ynys Môn")
        with pytest.raises(ConversionError, match="no result for Bath"):
            converter.convert_election(ELECTION, tmp_path, {**MAP, "Bath": "wales"})

    def test_missing_page_stops_the_run(self, tmp_path: Path) -> None:
        save_pages(tmp_path, "Aberavon", "Ynys Môn")
        seat_page_path(tmp_path, ELECTION, 2).unlink()
        with pytest.raises(FileNotFoundError):
            converter.convert_election(ELECTION, tmp_path, MAP)

    def test_two_results_for_one_seat_stop_the_run(self, tmp_path: Path) -> None:
        election = replace(ELECTION, seats=3)
        save_pages(tmp_path, "Aberavon", "Ynys Môn", "Ynys Mon", election=election)
        with pytest.raises(ConversionError, match="two results for Ynys Mon"):
            converter.convert_election(election, tmp_path, MAP)

    def test_unreadable_page_is_named(self, tmp_path: Path) -> None:
        save_pages(tmp_path, "Aberavon", "Ynys Môn")
        path = seat_page_path(tmp_path, ELECTION, 2)
        path.write_bytes(seat_page_without_results())
        with pytest.raises(PageError, match=re.escape(f"{path}: no results table")):
            converter.convert_election(ELECTION, tmp_path, MAP)

    def test_1992_may_lack_only_seats_new_in_1997(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        election = GeneralElection(id=41, year=1992, seats=2)
        save_pages(tmp_path, "Aberavon", "Ynys Môn", election=election)
        regions = {**MAP, "Bath": "southwestengland"}
        monkeypatch.setattr(converter, "REGIONS_1992", {"wales": ("Aberavon",)})
        results = converter.convert_election(election, tmp_path, regions)
        assert list(results) == ["Aberavon", "Ynys Mon"]
        monkeypatch.setattr(converter, "REGIONS_1992", {"southwestengland": ("Bath",)})
        with pytest.raises(ConversionError, match="no result for Bath"):
            converter.convert_election(election, tmp_path, regions)


class TestMain:
    """A run over two elections, 2001 and 2005, with the same two seats."""

    @pytest.fixture
    def out_dir(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        elections = (GeneralElection(id=43, year=2001, seats=2), ELECTION)
        for election in elections:
            save_pages(tmp_path, "Aberavon", "Ynys Môn", election=election)
        monkeypatch.setattr(converter, "GENERAL_ELECTIONS", elections)
        monkeypatch.setattr(converter, "seat_regions", lambda _: MAP)
        won = {2001: {"labour": 2}, 2005: {"labour": 2}}
        monkeypatch.setattr(converter, "SEATS_WON", won)
        out = tmp_path / "out"
        out.mkdir()
        return out

    def run(self, out_dir: Path) -> int:
        return converter.main(
            ["--pages", str(out_dir.parent), "--out-dir", str(out_dir)]
        )

    def test_every_election_is_written(self, out_dir: Path) -> None:
        assert self.run(out_dir) == 0
        written = {path.name for path in out_dir.iterdir()}
        assert written == {"2001election.json", "2005election.json"}

    def test_wrong_totals_in_a_later_election_write_nothing(
        self, out_dir: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        converter.SEATS_WON[2005] = {"labour": 1, "libdems": 1}
        assert self.run(out_dir) == 1
        assert not list(out_dir.iterdir())
        assert "Nothing written: 2005: seats won are" in capsys.readouterr().err

    def test_unreadable_page_writes_nothing(
        self, out_dir: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = seat_page_path(out_dir.parent, ELECTION, 2)
        path.write_bytes(seat_page_without_results())
        assert self.run(out_dir) == 1
        assert not list(out_dir.iterdir())
        assert f"Nothing written: {path}: " in capsys.readouterr().err


@pytest.fixture(params=YEARS)
def year(request: pytest.FixtureRequest) -> int:
    value: int = request.param
    return value


def committed(year: int) -> dict[str, Any]:
    path = converter.INPUTS_DIR / f"{year}election.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def national_votes(year: int) -> Counter[str]:
    votes: Counter[str] = Counter()
    for seat in committed(year).values():
        for key, party in seat["partyInfo"].items():
            votes[key] += party["total"]
    return votes


class TestCommittedFiles:
    def test_seat_count_and_seats_won(self, year: int) -> None:
        results = committed(year)
        assert len(results) == SEATS[year]
        won = Counter(seat["seatInfo"]["current"] for seat in results.values())
        assert won == SEATS_WON[year]
        assert sum(SEATS_WON[year].values()) == SEATS[year]

    def test_national_votes_are_the_published_ones(self, year: int) -> None:
        votes = national_votes(year)
        assert {key: votes[key] for key in NATIONAL_VOTES[year]} == NATIONAL_VOTES[year]

    def test_other_national_votes_are_unchanged(self, year: int) -> None:
        votes = national_votes(year)
        expected = OWN_NATIONAL_VOTES[year]
        assert {key: votes[key] for key in expected} == expected

    @pytest.mark.parametrize("map_year", [1997, 2001, 2005])
    def test_seats_and_regions_are_those_of_the_map(self, map_year: int) -> None:
        regions = {
            name: seat["seatInfo"]["region"]
            for name, seat in committed(map_year).items()
        }
        assert regions == converter.seat_regions(map_year)

    def test_corrections_are_in_the_files_and_change_no_winner(self) -> None:
        tables = (
            converter.VOTE_CORRECTIONS,
            converter.PARTY_CORRECTIONS,
            converter.MISSING_CANDIDATES,
        )
        for year, name in {key for table in tables for key in table}:
            seat = committed(year)[name]
            votes = Counter(
                {key: party["total"] for key, party in seat["partyInfo"].items()}
            )
            # Take the corrections out again, to give the votes as Parliament has them.
            for label, (shown, corrected, _) in converter.VOTE_CORRECTIONS.get(
                (year, name), {}
            ).items():
                key = converter.PARTY_KEYS[label]
                assert votes[key] == corrected, name
                votes[key] = shown
            if (year, name) in converter.MISSING_CANDIDATES:
                missing, _ = converter.MISSING_CANDIDATES[year, name]
                key = converter.PARTY_KEYS[missing.party]
                assert votes.pop(key) == missing.votes
            winner, _ = votes.most_common(1)[0]
            assert winner == seat["seatInfo"]["current"], name

    @pytest.mark.parametrize(
        ("election", "seat", "key", "votes"),
        [
            (1992, "Kingston upon Thames", "libdems", 10522),
            (1992, "Kingston upon Thames", "others", 1106),
            (1997, "Birmingham, Yardley", "referendum", 646),
            (1997, "Keighley", "referendum", 1470),
            (1997, "Leeds West", "referendum", 1210),
            (1997, "Stockton South", "referendum", 1400),
            (1997, "St. Ives", "ukip", 567),
            (1997, "Epping Forest", "referendum", 2208),
            (1997, "Northavon", "referendum", 1900),
            (1997, "Croydon South", "ukip", 309),
            (1997, "Exeter", "ukip", 638),
            (1997, "Halifax", "ukip", 779),
            (1997, "South Thanet", "ukip", 631),
            (1997, "Wansdyke", "ukip", 438),
            (2005, "Redditch", "labour", 18012),
            (2005, "Redditch", "ukip", 1381),
        ],
    )
    def test_corrected_parties(
        self, election: int, seat: str, key: str, votes: int
    ) -> None:
        assert committed(election)[seat]["partyInfo"][key]["total"] == votes

    @pytest.mark.parametrize(
        ("election", "seat", "key", "name"),
        [
            (1992, "Hackney South and Shoreditch", "libdems", "George Wintle"),
            (1997, "Birmingham, Yardley", "referendum", "Duncan Livingston"),
            (1997, "Epping Forest", "referendum", "Jason Berry"),
            (1997, "Keighley", "referendum", "Colin Carpenter"),
            (1997, "Leeds West", "referendum", "Bill Finley"),
        ],
    )
    def test_missing_candidate_is_named(
        self, election: int, seat: str, key: str, name: str
    ) -> None:
        assert committed(election)[seat]["partyInfo"][key]["name"] == name

    def test_1992_region_table_holds_only_seats_the_1997_map_lacks(self) -> None:
        names = [name for names in converter.REGIONS_1992.values() for name in names]
        assert len(names) == len(set(names))
        assert not set(names) & converter.seat_regions(1997).keys()
        assert set(names) <= committed(1992).keys()

    def test_1992_regions(self) -> None:
        regions = converter.seat_regions(1992)
        for name, seat in committed(1992).items():
            assert seat["seatInfo"]["region"] == regions[name], name
        seats = committed(1992).values()
        assert Counter(seat["seatInfo"]["region"] for seat in seats) == {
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

    def test_winner_has_the_most_votes(self, year: int) -> None:
        for name, seat in committed(year).items():
            votes = {key: party["total"] for key, party in seat["partyInfo"].items()}
            votes.pop("others", 0)
            winner = seat["seatInfo"]["current"]
            assert max(votes, key=votes.__getitem__) == winner, name
            assert 0 < seat["seatInfo"]["majority"] <= votes[winner], name

    @pytest.mark.parametrize(
        ("election", "seat", "expected"),
        [
            (1992, "North Down", {"ulsterpopularunionist": 19305, "conservative": 14371, "dup": 4414, "alliance": 6611, "others": 255}),
            (1997, "Tatton", {"other": 29354, "conservative": 18277, "others": 1158}),
            (2001, "Glasgow Springburn", {"other": 16053, "snp": 4675, "others": 3376}),
            (2005, "South Staffordshire", {"conservative": 13343, "labour": 4496, "libdems": 3540, "ukip": 2675, "green": 437, "others": 1144}),
        ],
    )  # fmt: skip
    def test_awkward_seats(
        self, election: int, seat: str, expected: dict[str, int]
    ) -> None:
        parties = committed(election)[seat]["partyInfo"]
        assert {key: party["total"] for key, party in parties.items()} == expected
