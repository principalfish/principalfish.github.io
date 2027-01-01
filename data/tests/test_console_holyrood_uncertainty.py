"""Holyrood's uncertainty pages and date-range run, against real runs of its model.

Each run is a real one on the temporary database, with few simulations. The date-range
page's subprocess is always faked.
"""

from __future__ import annotations

import html
import json
import re
import sys
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from flask import Flask

from console.holyrood import range_run, raw_simulations
from console.holyrood.range_run import HOLYROOD_RANGE
from console.holyrood.raw_simulations import two_ballot_raw_run
from console.holyrood.uncertainty import (
    HOLYROOD_UNCERTAINTY,
    ballot_groups,
    central_results,
)
from console.paths import EXPORT_ELECTION_SCRIPT, HOLYROOD_MODEL_SCRIPT
from console.shared.model_job import MODEL_TIMEOUT_SECONDS
from console.shared.uncertainty.display import fmt
from console.shared.uncertainty.list_count import central_counts
from console.shared.uncertainty.routes import _with_every_party, section_runs
from console.shared.uncertainty.run_data import RunRecord, names
from core.db import Database
from models.holyrood import (
    holyrood_uncertainty as evidence,
    run_holyrood_uns_model as hmod,
)
from models.support.history import HistoryRecomputationError
from models.support.monte_carlo import SimulationFileError
from models.support.persistence import (
    OutputVote,
    holyrood_uns_scope,
    output_dates,
    replace_output,
)
from models.support.two_ballot_replay import load_two_ballot_draws
from tests import test_holyrood_model as holy
from tests.console_fixtures import RecordingRunner, flashes_on_page, forbid_call
from tests.uk_fixtures import (
    HOLYROOD_CONSTITUENCIES,
    HolyroodWorld,
    seed_holyrood_world,
)

HUB = "/holyrood/uncertainty"
RANGE = "/holyrood/model/range"
AS_OF = holy._POLL_END
SETTINGS = replace(holy.SETTINGS, simulations=50, chunk_size=50)
# The columns of each stored range by ballot.
BALLOT_COLUMNS = {
    "constituency_seats": "Simulated constituency seats low / median / high",
    "list_seats": "Simulated list seats low / median / high",
    "list_vote": "Simulated list vote interval",
}
NO_BALLOT_RANGES = (
    "Ranges for constituency and list seats apart, and for each region's list vote, "
    "were not stored with this run."
)
SNP, LABOUR, CONSERVATIVE = "Scottish National Party", "Labour", "Conservative"


@pytest.fixture(autouse=True)
def public_files(
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    only_the_test_database: Path,
) -> holy._Outputs:
    """Read ``db``, keep the model's files in ``tmp_path``, and start no process."""
    outputs = holy._guard_writes(tmp_path, monkeypatch, only_the_test_database)
    for module in ("uncertainty", "range_run", "outputs", "model"):
        monkeypatch.setattr(f"console.holyrood.{module}.get_db", lambda: db)
    monkeypatch.setattr(hmod, "load_holyrood_uncertainty_config", lambda: SETTINGS)
    monkeypatch.setattr(range_run, "load_holyrood_uncertainty_config", lambda: SETTINGS)
    forbid_call(
        monkeypatch, "console.holyrood.range_run.run_command", "recording_runner"
    )
    return outputs


@pytest.fixture()
def world(db: Database) -> HolyroodWorld:
    return seed_holyrood_world(db)


@pytest.fixture()
def polled(db: Database, world: HolyroodWorld) -> HolyroodWorld:
    """A world with one poll on each ballot."""
    holy._seed_scenario_polls(db, world, constituency=True, list_ballot=True)
    return world


@dataclass(frozen=True)
class _Model:
    """Runs the real model over a range of the temporary database."""

    db: Database
    monkeypatch: pytest.MonkeyPatch

    def run(self, start: date, end: date | None = None, *extra: str) -> None:
        dates = ("--start-date", str(start), "--end-date", str(end or start))
        holy._run_main(self.monkeypatch, self.db, *dates, *extra)

    @property
    def records(self) -> list[RunRecord]:
        return section_runs(self.db, HOLYROOD_UNCERTAINTY)


@pytest.fixture()
def model(db: Database, monkeypatch: pytest.MonkeyPatch) -> _Model:
    return _Model(db, monkeypatch)


def _get(app: Flask, url: str) -> str:
    response = app.test_client().get(url)
    assert response.status_code == 200, url
    return response.get_data(as_text=True)


def _words(body: str) -> str:
    """The page's text with its tags removed and its white space joined up."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())


def _cells(body: str, heading: str, party: str) -> dict[str, str]:
    """A party's row in the table under a heading, by column."""
    section = body.split(f"<h3>{heading}</h3>")[1].split("</section>")[0]
    section = re.sub(r"<details>.*?</details>", "", section, flags=re.DOTALL)
    columns = re.findall(r"<th[^>]*>(.*?)</th>", section, re.DOTALL)
    for row in re.findall(r"<tr>(.*?)</tr>", section, re.DOTALL):
        values = [_words(v) for v in re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)]
        if values and values[0] == party:
            return dict(zip(columns, values, strict=True))
    raise AssertionError(f"no {party} row under {heading}")


# ── Every page, with and without a stored run ─────────────────────────────────

RUN_PAGES = ("/results", "/budget", "/history")


@pytest.mark.parametrize("page", ["", *RUN_PAGES])
@pytest.mark.parametrize("has_map", [False, True])
def test_pages_load_with_no_stored_run(
    app: Flask, db: Database, page: str, has_map: bool
) -> None:
    if has_map:
        seed_holyrood_world(db)

    body = _get(app, HUB + page)

    if page:
        assert "No stored Holyrood run." in body
    elif has_map:
        assert "0 runs have stored uncertainty" in body
    else:
        assert "No Scottish Parliament Constituencies 2026 map" in body


def test_pages_load_with_a_stored_run(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    [run] = model.records

    assert f"full detail on: {run.name}" in _get(app, HUB)
    for page in (
        *RUN_PAGES,
        f"/results/{run.election_id}",
        f"/budget/{run.election_id}",
    ):
        body = _get(app, HUB + page)
        assert f"{run.name} · as of {AS_OF}" in _words(body)
        assert 'class="alert"' not in body
        # Pages Holyrood does not have.
        for missing in ("Calibration", "Validation"):
            assert missing not in body
    results = _get(app, f"{HUB}/results")
    assert "How the central forecast's list seats were shared out" in results
    assert "was not stored with this run" not in results
    assert NO_BALLOT_RANGES not in _words(results)
    for page in ("/results/999", "/budget/999"):
        assert "No stored Holyrood run." in _get(app, HUB + page)


def test_the_outputs_page_links_to_the_run(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    election_id = model.records[0].election_id

    body = _get(app, f"/holyrood/outputs/{election_id}")

    for page in ("results", "budget"):
        assert f'href="{HUB}/{page}/{election_id}"' in body


def test_an_unreadable_summary_is_reported(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model.run(AS_OF)
    monkeypatch.setattr(
        "models.support.persistence.UNCERTAINTY_SCHEMA", "a-later-schema"
    )
    for page in ("", *RUN_PAGES):
        assert "a-later-schema" in _get(app, HUB + page)


# ── Runs that lack something ──────────────────────────────────────────────────


def test_a_run_without_ranges_shows_its_central_projection_and_says_so(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    model.run(AS_OF + timedelta(days=1), None, "--no-uncertainty")
    latest, first = model.records
    assert (latest.has_summary, first.has_summary) == (False, True)

    assert "1 stored run has no ranges, only a central projection." in _words(
        _get(app, HUB)
    )
    for page in ("results", "budget"):
        # The latest run is the one shown, not the latest with ranges.
        body = _words(_get(app, f"{HUB}/{page}"))
        assert latest.name in body
        assert "it has no ranges, odds or error budget" in body
        assert "National summary only" not in body
    body = _get(app, f"{HUB}/results")
    row = _cells(body, "National outcomes", LABOUR)
    assert row["Central seats"] == "6"
    assert row["Constituency + list"] == "0 + 6"
    assert row["Simulated mean seats"] == "not stored"
    assert row["P(majority)"] == "not stored"
    assert _cells(body, "Glasgow", LABOUR)["Constituency + list"] == "0 + 3"
    history = _words(_get(app, f"{HUB}/history"))
    assert f"{latest.name} Stored no ranges, only its central projection." in history
    assert f"{first.name} " in history


def test_a_run_stored_before_the_budget_was_says_so(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = evidence.uncertainty_payload

    def older(ranges: Any, averaging: Any) -> Any:
        payload = real(ranges, averaging)
        national = dict(payload.national)
        national["budget"] = {"poll_average": averaging.to_json()}
        return replace(
            payload, national=national, regions=ranges.run.summary.regions_json()
        )

    monkeypatch.setattr(hmod, "uncertainty_payload", older)
    model.run(AS_OF)

    budget = _words(_get(app, f"{HUB}/budget"))
    assert "This run stored its ranges but not its error budget" in budget
    # What it did store is shown.
    assert "Their weight halves every 30.00 days" in budget
    results = _get(app, f"{HUB}/results")
    row = _cells(results, "National outcomes", SNP)
    assert row["Simulated mean seats"] != "not stored"
    assert (
        "How each region's list seats were shared out was not stored with this run. "
        f"To get it, run the model for {AS_OF} again."
    ) in _words(results)


def test_a_run_stored_before_the_ranges_by_ballot_were_says_so(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = evidence.uncertainty_payload

    def older(ranges: Any, averaging: Any) -> Any:
        payload = real(ranges, averaging)
        regions: Any = payload.regions
        for block in (payload.national, *regions.values()):
            for field in BALLOT_COLUMNS:
                # The national list vote was stored from the start.
                if block is not payload.national or field != "list_vote":
                    del block[field]
        return payload

    monkeypatch.setattr(hmod, "uncertainty_payload", older)
    model.run(AS_OF)

    body = _get(app, f"{HUB}/results")
    assert f"{NO_BALLOT_RANGES} To get them, run the model for {AS_OF} again." in (
        _words(body)
    )
    row = _cells(body, "National outcomes", SNP)
    seats, list_seats, list_vote = (row[column] for column in BALLOT_COLUMNS.values())
    assert (seats, list_seats) == ("-", "-")
    assert list_vote != "-"
    row = _cells(body, "Glasgow", SNP)
    assert [row[column] for column in BALLOT_COLUMNS.values()] == ["-"] * 3
    assert row["Simulated seats low / median / high"] != "-"


def test_a_stored_list_count_that_does_not_add_up_is_reported(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = evidence.uncertainty_payload

    def wrong(ranges: Any, averaging: Any) -> Any:
        payload = real(ranges, averaging)
        regions: Any = payload.regions
        winners = regions[str(polled.region_ids["Glasgow"])]["list_count"]["winners"]
        assert winners[0] != polled.party_ids[SNP]
        winners[0] = polled.party_ids[SNP]
        return payload

    monkeypatch.setattr(hmod, "uncertainty_payload", wrong)
    model.run(AS_OF)

    body = _get(app, f"{HUB}/results")

    assert '<p class="alert">Stored list count: ' in body
    assert _cells(body, "National outcomes", LABOUR)["Constituency + list"] == "0 + 6"
    assert "list seats were shared out" not in body


def test_the_rounds_keep_the_order_won_when_the_seats_are_numbered_otherwise(
    app: Flask, db: Database, world: HolyroodWorld, model: _Model
) -> None:
    holy._seed_reordered_list_seats(db, world)
    model.run(AS_OF)
    [record] = model.records
    stored = {
        vote.seat_id: vote.party_id
        for vote in db.get_votes_for_election(record.election_id)
        if vote.elected
    }

    counts = central_counts(record)

    for region, region_id in world.region_ids.items():
        rounds = [int(item.winner) for item in counts[str(region_id)].rounds]
        assert rounds == [
            world.party_ids[name] for name in holy._LIST_WINNERS_IN_ORDER_WON
        ]
        seats = [stored[world.list_seat_ids[f"{region} List {n}"]] for n in (1, 2, 3)]
        assert seats == [world.party_ids[name] for name in holy._LIST_WINNERS_BY_SEAT]
    body = _get(app, f"{HUB}/results")
    assert "Stored list count: " not in body
    assert "list seats were shared out" in body
    assert _cells(body, "Glasgow", CONSERVATIVE)["Constituency + list"] == "0 + 2"


def test_an_earlier_date_keeps_its_national_tables(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF, AS_OF + timedelta(days=1))
    earlier = model.records[1].election_id

    results = _get(app, f"{HUB}/results/{earlier}")
    budget = _get(app, f"{HUB}/budget/{earlier}")

    assert "National summary only" in results
    assert "<h3>Constituencies</h3>" not in results
    # Its central seats by region are in its votes, though its ranges there are gone.
    assert _cells(results, "Glasgow", LABOUR)["Central seats"] == "3"
    assert "<h3>List ballot: Scotland</h3>" in budget
    assert "<h3>List ballot: Glasgow</h3>" not in budget


# ── Results ───────────────────────────────────────────────────────────────────


def test_list_votes_are_counted_once_a_region(
    app: Flask, db: Database, world: HolyroodWorld
) -> None:
    """Regions that repeat their list votes a different number of times weigh the same."""
    snp, labour = world.party_ids[SNP], world.party_ids[LABOUR]
    seats = {**world.constituency_seat_ids, **world.list_seat_ids}
    list_votes = {"Glasgow": {snp: 100, labour: 300}}
    list_votes["North East Scotland"] = {snp: 900, labour: 100}
    copies = {"Glasgow": 3, "North East Scotland": 1}
    votes = [
        OutputVote(seats[f"{region} List {number}"], party, "", total, party == labour)
        for region, totals in list_votes.items()
        for number in range(1, copies[region] + 1)
        for party, total in totals.items()
    ]
    votes += [
        OutputVote(seats["Glasgow Southside"], party, "", total, party == snp)
        for party, total in ((snp, 60), (labour, 40))
    ]
    _name, election_id = replace_output(
        Path(db.config.database_path),
        holyrood_uns_scope(world.map_id),
        AS_OF,
        f"Holyrood UNS {AS_OF}",
        votes,
    )

    central = central_results(db, election_id)

    # 1,000 of 1,400. Counting every list seat gives 1,200 of 2,200.
    assert central["split"]["list_vote"][str(snp)] == pytest.approx(100 * 1000 / 1400)
    # The list's votes are no part of the constituency vote.
    assert central["split"]["vote"] == {str(snp): 60.0, str(labour): 40.0}
    glasgow = central["region_split"][str(world.region_ids["Glasgow"])]
    assert glasgow["list_vote"] == {str(snp): 25.0, str(labour): 75.0}
    # Its seats, though, all count.
    assert glasgow["list"] == {str(labour): 3}
    assert central["totals"] == {str(snp): 1, str(labour): 4}
    row = _cells(_get(app, f"{HUB}/results"), "National outcomes", SNP)
    assert row["Central list vote"] == "71.43"
    assert row["Central constituency vote"] == "60.00"


def test_results_show_both_ballots_and_every_stored_range(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    [run] = model.records
    national: Any = run.stored.national
    body = _get(app, f"{HUB}/results")

    for name, seats, split in ((SNP, "4", "4 + 0"), (LABOUR, "6", "0 + 6")):
        party = str(polled.party_ids[name])
        stored = national["parties"][party]
        row = _cells(body, "National outcomes", name)
        assert row["Central seats"] == seats
        assert row["Constituency + list"] == split
        assert row["Simulated seats low / median / high"] == str(stored["s"])
        assert row["Simulated mean seats"] == fmt(stored["mean"])
        assert row["Simulated constituency vote interval"] == str(stored["v"])
        for field, column in BALLOT_COLUMNS.items():
            assert row[column] == str(national[field][party])
        assert row["P(majority)"] == f"{100 * stored['pm']:.1f}%"
        assert row["P(largest)"] == f"{100 * stored['pl']:.1f}%"
        assert fmt(100 * national["hung"], ".1f") + "%" in body
    regions = run.stored.regions
    assert regions is not None
    for region, region_id in polled.region_ids.items():
        block: Any = regions[str(region_id)]
        row = _cells(body, region, LABOUR)
        assert row["Constituency + list"] == "0 + 3"
        assert row["Simulated seats low / median / high"] == str(
            block["parties"][str(polled.party_ids[LABOUR])]["s"]
        )
        for field, column in BALLOT_COLUMNS.items():
            assert row[column] == str(block[field][str(polled.party_ids[LABOUR])])
    constituencies = body.split("<h3>Constituencies</h3>")[1]
    for seat in polled.constituency_seat_ids:
        assert f">{seat}</a></td>" in constituencies
    # A list seat's number is only a label, so it has no chances.
    assert "Glasgow List 1" not in constituencies


def test_a_party_with_only_a_range_by_ballot_is_added_after_those_with_votes() -> None:
    block = {
        "parties": {"1": {"s": [1, 2, 3]}},
        "list_seats": {"1": [1, 1, 2], "2": [0, 0, 1], "3": [0, 0, 0]},
        "list_vote": {"3": [0.0, 0.0]},
    }
    central = {"vote": {"1": 60.0, "4": 10.0}, "list_vote": {"1": 50.0, "5": 30.0}}

    result = _with_every_party(block, central)

    assert list(result["parties"]) == ["1", "5", "4", "2"]
    assert result["parties"]["2"] == {}


def test_the_central_votes_are_the_projections_own(
    db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)

    split = central_results(db, model.records[0].election_id)["split"]

    # Equal regions, so the national swing lands exactly on the polls' shares.
    for name, share in holy._LIST_SHARES.items():
        assert split["list_vote"][str(polled.party_ids[name])] == pytest.approx(
            share, abs=0.1
        )
    assert sum(split["vote"].values()) == pytest.approx(100)


# ── Error budget ──────────────────────────────────────────────────────────────


def test_each_ballot_has_its_own_tables_and_named_polls(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    groups = ballot_groups(model.records[0], names(db))
    snp = str(polled.party_ids[SNP])

    assert [group["name"] for group in groups] == [
        f"{ballot}: {place}"
        for ballot in ("Constituency ballot", "List ballot")
        for place in ("Scotland", *polled.region_ids)
    ]
    body = _get(app, f"{HUB}/budget")
    for group, share, pollster in (
        (groups[0], 70.0, "Constituency Pollster"),
        (groups[3], 20.0, "List Pollster"),
    ):
        [cell] = [cell for cell in group["cells"] if cell["party"] == snp]
        [poll] = cell["values"]["polls"]
        assert (poll["pollster"], poll["share"]) == (pollster, share)
        assert [(s.pollster, s.polls, s.after) for s in cell["pollsters"]] == [
            (pollster, 1, 100.0)
        ]
        row = _cells(body, group["name"], SNP)
        assert row["Average / baseline / swing"].startswith(f"{share:.2f} / ")
        assert row["Largest pollster's weight before / after limit"].startswith(
            pollster
        )
        values = cell["values"]
        assert row["Combined polling SD"] == fmt(values["combined_sd"])
        assert row[
            "Within any one region: national / regional / combined SD"
        ] == " / ".join(
            fmt(values[f"region_{kind}_sd"])
            for kind in ("national", "systematic", "combined")
        )
        assert f'href="/polls/{poll["poll_id"]}"' in body
    # None of Westminster's explanations that do not apply.
    for text in ("rossbreak", "area swings", "geographically ineligible", "England"):
        assert text not in body


def test_a_party_with_no_votes_in_a_region_is_not_called_ineligible(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    record = model.records[0]
    regions: Any = record.stored.regions
    glasgow = str(polled.region_ids["Glasgow"])
    labour = str(polled.party_ids[LABOUR])
    regions[glasgow]["budget"]["list"][labour]["baseline_share"] = 0.0

    cells = [
        cell
        for group in ballot_groups(record, names(db))
        for cell in group["cells"]
        if cell["party"] == labour
    ]

    assert not any(cell["ineligible"] for cell in cells)


def test_a_chosen_cell_is_explained(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    snp, glasgow = polled.party_ids[SNP], polled.region_ids["Glasgow"]
    body = _get(app, f"{HUB}/budget")
    run_id = model.records[0].election_id
    link = f"{HUB}/budget/{run_id}?region={glasgow}&party={snp}&ballot=list"
    assert f'href="{html.escape(link)}"' in body

    text = _words(_get(app, link))

    assert f"{SNP} in List ballot: Glasgow: Scotland's poll average is 20.00%" in text


def test_a_list_without_polls_says_whose_errors_it_takes(
    app: Flask, db: Database, world: HolyroodWorld, model: _Model
) -> None:
    holy._seed_scenario_polls(db, world, constituency=True, list_ballot=False)
    model.run(AS_OF)
    snp = world.party_ids[SNP]

    body = _get(app, f"{HUB}/budget?party={snp}&ballot=list")

    assert "No list poll counted" in body
    assert "there is no poll average, against a baseline here of" in _words(body)
    for place in ("Scotland", "Glasgow"):
        row = _cells(body, f"List ballot: {place}", SNP)
        assert row["Average / baseline / swing"].startswith("- / ")


def test_a_party_not_standing_has_no_average_anywhere(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(hmod, "EXCLUDED_PARTIES", {CONSERVATIVE})
    model.run(AS_OF)

    body = _get(app, f"{HUB}/budget")

    for place in ("Scotland", "Glasgow"):
        section = body.split(f"<h3>List ballot: {place}</h3>")[1].split("</section>")[0]
        assert section.count(evidence.NOT_STANDING) >= 1
        [row] = [
            row
            for row in section.split("<tr>")
            if f">{CONSERVATIVE}</a>" in row and "Average" not in row
        ]
        assert '<td class="num">- / ' in row


def test_the_budget_page_names_the_newest_pollster_as_the_site_does(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    newest = AS_OF + timedelta(days=1)
    holy._add_holyrood_poll(
        db,
        polled,
        "newest_holyrood_list",
        newest,
        holy._LIST_SHARES,
        pollster_name="Ipsos (Holyrood list)",
    )
    model.run(newest)

    body = _words(_get(app, f"{HUB}/budget"))

    assert f"Newest poll counted: Ipsos, whose fieldwork ended on {newest}." in body


# ── Single simulations ────────────────────────────────────────────────────────

SIMS = f"{HUB}/sims"


def _tables(body: str) -> list[list[list[str]]]:
    """Every table on the page as rows of text, outside the folded sections."""
    body = re.sub(r"<details>.*?</details>", "", body, flags=re.DOTALL)
    return [
        [
            [
                _words(cell)
                for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.DOTALL)
            ]
            for row in re.findall(r"<tr>(.*?)</tr>", table, re.DOTALL)
        ]
        for table in re.findall(r"<table>(.*?)</table>", body, re.DOTALL)
    ]


def _sims_urls(world: HolyroodWorld) -> list[str]:
    seat = world.constituency_seat_ids["Glasgow Southside"]
    return [SIMS, f"{SIMS}/7", f"{SIMS}/seat/{seat}", f"{SIMS}/7/seat/{seat}"]


def test_the_simulation_pages_load_and_are_linked(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)

    for url in _sims_urls(polled):
        assert 'class="alert"' not in _get(app, url), url
    run_id = model.records[0].election_id
    results = _get(app, f"{HUB}/results")
    for seat in polled.constituency_seat_ids.values():
        assert f'href="{SIMS}/seat/{seat}?election_id={run_id}"' in results
    assert f'href="{SIMS}"' in _get(app, HUB)


def test_the_simulation_pages_say_why_there_is_nothing_to_show(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    urls = _sims_urls(polled)
    for url in urls:
        assert "No stored Holyrood run." in _get(app, url)

    model.run(AS_OF, AS_OF + timedelta(days=1))
    earlier = model.records[1].election_id
    raw = Path(db.config.holyrood_simulations_path)
    for url in urls:
        assert "Raw file does not match this stored run" in _get(
            app, f"{url}?election_id={earlier}"
        )
    # The same date again, run differently and without writing the raw file.
    later = AS_OF + timedelta(days=1)
    model.run(later, None, "--simulations", "40", "--no-raw-sims")
    for url in urls:
        assert "Raw file does not match this stored run" in _get(app, url)
    raw.unlink()
    for url in urls:
        assert "Raw simulations are unavailable" in _get(app, url)
    # The central list seats are stored with the run, so they are still explained.
    results = _get(app, f"{HUB}/results")
    assert "How the central forecast's list seats were shared out" in results

    model.run(AS_OF + timedelta(days=2), None, "--no-uncertainty")
    for url in urls:
        body = _get(app, url)
        assert "This run stored no simulations" in body
        assert "Raw" not in body


def test_a_raw_file_with_other_list_votes_is_refused(
    db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    [run] = model.records
    path = Path(db.config.holyrood_simulations_path)
    national: Any = dict(run.stored.national)
    assert two_ballot_raw_run(path, run).seat_count == 10
    national["list_vote"] = {
        party: [low + 1, high + 1]
        for party, (low, high) in national["list_vote"].items()
    }
    edited = replace(run, stored=replace(run.stored, national=national))

    with pytest.raises(SimulationFileError, match="Raw list votes do not match"):
        two_ballot_raw_run(path, edited)


def test_a_raw_file_from_another_version_shows_results_but_no_working(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model.run(AS_OF)
    monkeypatch.setattr(
        "models.support.two_ballot_replay.TWO_BALLOT_KERNEL_VERSION", "a-later-one"
    )
    raw_simulations._load.cache_clear()
    listed, one, seat, seat_in_one = (_get(app, url) for url in _sims_urls(polled))

    assert "This older file has no supported replay snapshot" in listed
    assert "Exact replay unavailable" in one
    assert "National result" in one
    assert "Seat error SDs unavailable" in seat
    assert "Exact replay unavailable" in seat_in_one


def test_the_seat_filters_count_seats_of_both_kinds(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    party = polled.party_ids[LABOUR]
    raw = two_ballot_raw_run(
        Path(db.config.holyrood_simulations_path), model.records[0]
    )
    seats = raw.draws.seats[:, raw.draws.party_ids.index(party)]
    # Four constituencies and six list seats: more seats than there are constituencies.
    bound = int(seats.max())
    assert bound > len(raw.draws.seat_ids)

    body = _get(app, f"{SIMS}?min_{party}={bound}")

    assert f"{int((seats == bound).sum())} / 50 simulations" in _words(body)
    assert 'max="10"' in body
    assert "Seat bounds must lie within" in _get(app, f"{SIMS}?min_{party}=11")


def test_the_simulations_are_set_beside_the_central_forecast(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    [run] = model.records
    raw = two_ballot_raw_run(Path(db.config.holyrood_simulations_path), run)
    assert raw.list_draws is not None
    k = raw.draws.party_ids.index(polled.party_ids[LABOUR])
    split = central_results(db, run.election_id)["split"]
    party = str(polled.party_ids[LABOUR])

    head, *rows = _tables(_get(app, SIMS))[0]
    [labour] = [dict(zip(head, row, strict=True)) for row in rows if row[0] == LABOUR]

    assert labour["Central seats"] == "6"
    assert labour["Central list seats"] == "6"
    assert labour["Central constituency vote"] == fmt(split["vote"][party])
    assert labour["Central list vote"] == fmt(split["list_vote"][party])
    for column, values, spec in (
        ("Median seats", raw.draws.seats, ".1f"),
        ("Median list seats", raw.list_draws.seats, ".1f"),
        ("Median constituency vote", raw.draws.vote, ".2f"),
        ("Median list vote", raw.list_draws.vote, ".2f"),
    ):
        median = fmt(float(np.median(values[:, k])), spec)
        assert labour[f"{column}: matching / all"] == f"{median} / {median}"


def test_one_simulations_national_table_is_the_raw_files(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    [run] = model.records
    raw = two_ballot_raw_run(Path(db.config.holyrood_simulations_path), run)
    assert raw.list_draws is not None
    draws, party = raw.draws, str(polled.party_ids[LABOUR])
    k = draws.party_ids.index(polled.party_ids[LABOUR])
    split = central_results(db, run.election_id)["split"]
    seats, list_seats = int(draws.seats[7, k]), int(raw.list_draws.seats[7, k])

    row = _cells(_get(app, f"{SIMS}/7"), "National result", LABOUR)

    assert row["Central seats"] == "6"
    assert row["Simulated seats"] == str(seats)
    assert row["Central constituency + list"] == "0 + 6"
    assert row["Simulated constituency + list"] == (
        f"{seats - list_seats} + {list_seats}"
    )
    for column, value in (
        ("Central list vote", split["list_vote"][party]),
        ("Simulated list vote", raw.list_draws.vote[7, k]),
        ("Central constituency vote", split["vote"][party]),
        ("Simulated constituency vote", draws.vote[7, k]),
        ("Saved globally centred national error", draws.e_nat[7, k]),
        ("Swing-type draw", draws.swing_type[7, k]),
    ):
        assert row[column] == fmt(float(value)), column


def _check_rounds(
    table: list[list[str]], region_seats: int
) -> dict[str, tuple[int, int]]:
    """Share the list seats out again from a table's own figures; return each party's."""
    parties, votes, held = table[0][1:-1], table[1][1:-1], table[2][1:-1]
    rounds, total = table[3:-1], table[-1][1:-1]
    assert len(rounds) == region_seats
    seats = [int(value) for value in held]
    start = list(seats)
    for row in rounds:
        *quotients, winner = row[1:]
        shown: dict[str, float] = {}
        for party, vote, seat, cell in zip(parties, votes, seats, quotients):
            if cell == "-":
                continue
            # Every shown quotient is the votes over the seats held and one more.
            shown[party] = float(cell.split(" ")[0].replace(",", ""))
            expected = float(vote.replace(",", "")) / (seat + 1)
            assert shown[party] == pytest.approx(expected, abs=0.51)
            assert cell.endswith(f"(÷{seat + 1})")
        assert max(shown.values()) == shown[winner]
        seats[parties.index(winner)] += 1
    result = {
        party: (first, last - first)
        for party, first, last in zip(parties, start, seats, strict=True)
    }
    assert [f"{a} + {b}" for a, b in result.values()] == total
    return result


@pytest.mark.parametrize("index", [0, 7, 49])
def test_a_constituency_is_followed_to_its_regions_list_seats(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model, index: int
) -> None:
    model.run(AS_OF)
    path = Path(db.config.holyrood_simulations_path)
    raw = two_ballot_raw_run(path, model.records[0])
    saved = load_two_ballot_draws(path).draws
    name = "Glasgow Southside"
    seat = polled.constituency_seat_ids[name]
    labels = names(db)["parties"]

    def party(k: int) -> str:
        return str(labels[str(raw.draws.party_ids[k])])

    working, won, list_working, count = _tables(
        _get(app, f"{SIMS}/{index}/seat/{seat}")
    )

    # The largest share in the working is the saved winner's, and it is listed as won.
    s = raw.draws.seat_ids.index(seat)
    winner = party(int(raw.draws.winner[index, s]))
    share = working[0].index("Normalised share")
    assert max(working[1:], key=lambda row: float(row[share]))[0] == winner
    [row] = [row for row in won[1:] if row[0] == winner]
    assert name in row[2]
    # The list's shares are what the rounds start from.
    shares = {row[0]: row[share] for row in list_working[1:]}
    assert dict(zip(count[0][1:-1], count[1][1:-1], strict=True)) == shares
    seats = _check_rounds(count, 3)
    assert {row[0]: int(row[1]) for row in won[1:]} == {
        name: first for name, (first, _) in seats.items() if first
    }
    # The rounds' winners are the ones saved, in the order they were won.
    r = raw.draws.region_ids.index(polled.region_ids["Glasgow"])
    assert [row[-1] for row in count[3:-1]] == [
        party(int(k)) for k in saved.list_winners[index, r]
    ]
    # The whole simulation's page has the same rounds.
    assert count in _tables(_get(app, f"{SIMS}/{index}"))


def test_the_central_forecast_is_followed_the_same_way(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    seat = polled.constituency_seat_ids["Glasgow Southside"]
    central = central_results(db, model.records[0].election_id)
    split = central["region_split"][str(polled.region_ids["Glasgow"])]

    *_, working, won, list_working, count = _tables(_get(app, f"{SIMS}/seat/{seat}"))

    labels = names(db)["parties"]
    column = working[0].index("Normalised share")
    for table, stored in (
        (working, central["seats"][str(seat)]["shares"]),
        (list_working, split["list_vote"]),
    ):
        shares = {labels[party]: share for party, share in stored.items()}
        for row in table[1:]:
            # Votes are stored as whole numbers.
            assert float(row[column]) == pytest.approx(shares.get(row[0], 0), abs=0.05)
            assert row[column] == row[table[0].index("Central share")]
            assert row[table[0].index("Seat error")] == "0.00"
    assert sum(int(row[1]) for row in won[1:]) == 2
    seats = _check_rounds(count, 3)
    for party, name in labels.items():
        assert seats.get(name, (0, 0)) == (
            split["constituency"].get(party, 0),
            split["list"].get(party, 0),
        )


def test_the_list_errors_are_the_list_ballots_own(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    regions: Any = model.records[0].stored.regions
    budget = regions[str(polled.region_ids["Glasgow"])]["budget"]
    party = str(polled.party_ids[SNP])

    tables = _tables(_get(app, f"{SIMS}/7"))

    for table, ballot in ((tables[1], "constituency"), (tables[2], "list")):
        [row] = [row for row in table if row[:2] == ["Glasgow", SNP]]
        cell = budget[ballot][party]
        assert row[2] == fmt(cell["swing"])
        assert f"({fmt(cell['national_sd'])};" in row[3]
        assert f"({fmt(cell['regional_sd'])};" in row[4]


def test_a_simulation_says_why_a_party_not_standing_has_no_error(
    app: Flask,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(hmod, "EXCLUDED_PARTIES", {CONSERVATIVE})
    model.run(AS_OF)

    body = _get(app, f"{SIMS}/7")

    rows = [row for row in body.split("<tr>") if evidence.NOT_STANDING in row]
    # Every region, on each ballot, and no other party.
    regions = len(model.records[0].stored.regions or {})
    assert len(rows) == 2 * regions
    assert all(f"<td>{CONSERVATIVE}<br>" in row for row in rows)


def test_unknown_simulations_and_seats_are_reported(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    seat = polled.constituency_seat_ids["Glasgow Southside"]
    list_seat = polled.list_seat_ids["Glasgow List 1"]

    for url in (f"{SIMS}/50", f"{SIMS}/50/seat/{seat}"):
        assert "Simulation number is outside this run" in _get(app, url)
    for url in (f"{SIMS}/seat/{list_seat}", f"{SIMS}/0/seat/{list_seat}"):
        assert "Seat is not in this simulation run" in _get(app, url)


# ── What the site shows ───────────────────────────────────────────────────────


def test_every_published_figure_is_in_the_console(
    app: Flask,
    db: Database,
    polled: HolyroodWorld,
    model: _Model,
    public_files: holy._Outputs,
) -> None:
    model.run(AS_OF, AS_OF + timedelta(days=1))
    prediction, ranges, trends, meta = (
        json.loads(path.read_text())
        for path in (
            public_files.prediction,
            public_files.prediction.with_name(
                f"{public_files.prediction.stem}-uncertainty.json"
            ),
            public_files.trend,
            public_files.meta,
        )
    )
    labels = names(db)
    party_names = {int(party): name for party, name in labels["parties"].items()}
    latest = model.records[0].election_id
    results = _get(app, f"{HUB}/results")

    # The map: every seat's winner and votes, and each constituency's ranges.
    seats = {
        row[0]: row for row in _tables(_get(app, f"/holyrood/outputs/{latest}"))[-1]
    }
    chances = {row[0]: row[4] for row in _tables(results)[-1]}
    assert len(prediction["seats"]) == 10
    for seat in prediction["seats"]:
        _, winner, votes, _ = seats[seat["n"]]
        assert winner == party_names[seat["w"]]
        for party, total in seat["p"]:
            assert f"{party_names[party]} {total:,.0f}" in votes
        for party, low, high, win in seat.get("u", []):
            found = re.search(
                rf"{party_names[party]} \[([\d.]+), ([\d.]+)\] ([\d.]+)%",
                chances[seat["n"]],
            )
            assert found is not None
            assert [float(value) for value in found.groups()] == pytest.approx(
                [low, high, 100 * win], abs=0.11
            )

    # The ranges, for Scotland and every region.
    assert set(ranges["regions"]) == {str(i) for i in polled.region_ids.values()}
    for heading, block in (
        ("National outcomes", ranges["national"]),
        *((labels["regions"][key], block) for key, block in ranges["regions"].items()),
    ):
        section = results.split(f"<h3>{heading}</h3>")[1].split("</section>")[0]
        assert f"majority: {100 * block['hung']:.1f}%" in _words(section)
        for party, figures in block["parties"].items():
            row = _cells(results, heading, party_names[int(party)])
            assert json.loads(
                row["Simulated constituency vote interval"]
            ) == pytest.approx(figures["v"], abs=0.051)
            assert (
                json.loads(row["Simulated seats low / median / high"]) == (figures["s"])
            )
            assert float(row["Simulated mean seats"]) == figures["mean"]
            assert row["Mean as whole seats"] == str(figures["m"])
            for key, column in (("pm", "P(majority)"), ("pl", "P(largest)")):
                assert float(row[column].rstrip("%")) == pytest.approx(
                    100 * figures[key], abs=0.11
                )
            for offset, count in enumerate(figures.get("hist", {}).get("counts", [])):
                seats_won = figures["hist"]["start"] + offset
                assert f"<title>{seats_won} seats: {count} simulations</title>" in (
                    section
                )

        fields = set(BALLOT_COLUMNS)
        if heading == "National outcomes":
            fields.remove("list_vote")  # The trend file's, below.
        assert fields <= block.keys()
        for field in fields:
            for party, values in block[field].items():
                # A party that wins no votes or seats there has no row.
                if values[-1] > 0:
                    row = _cells(results, heading, party_names[int(party)])
                    assert json.loads(row[BALLOT_COLUMNS[field]]) == pytest.approx(
                        values, abs=0.051
                    )

    # The poll tracker: a point for each stored run that changed anything.
    assert trends
    for entry in trends:
        body = _get(app, f"{HUB}/results/{entry['election_id']}")
        for party, figures in entry["parties"].items():
            row = _cells(body, "National outcomes", party_names[int(party)])
            low, _, high = json.loads(row["Simulated seats low / median / high"])
            assert row["Central seats"] == str(figures["s"])
            assert [low, high] == [figures["sl"], figures["sh"]]
            # A party standing on the list alone is a dash here and 0 in the file.
            central = row["Central constituency vote"].replace("-", "0")
            assert float(central) == pytest.approx(figures["v"], abs=0.051)
            assert json.loads(
                row["Simulated constituency vote interval"]
            ) == pytest.approx([figures["vl"], figures["vh"]], abs=0.051)
            assert float(row["Central list vote"]) == pytest.approx(
                figures["lv"], abs=0.051
            )
            assert json.loads(row["Simulated list vote interval"]) == pytest.approx(
                [figures["lvl"], figures["lvh"]], abs=0.051
            )
            assert float(row["Simulated mean seats"]) == pytest.approx(
                figures["sm"], abs=0.051
            )

    # The latest poll.
    [(pollster, day)] = re.findall(
        r"Latest poll used: (.*) \((.*)\)", meta["latest_poll_snippet"]
    )
    assert f"Newest poll counted: {pollster}, whose fieldwork ended on {day}." in (
        _words(_get(app, f"{HUB}/budget"))
    )


# ── The output's own page ─────────────────────────────────────────────────────


def test_the_output_page_keeps_the_ballots_apart(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    election_id = model.records[0].election_id
    split = central_results(db, election_id)["split"]

    totals, constituency, lists, _seats = _tables(
        _get(app, f"/holyrood/outputs/{election_id}")
    )

    row = next(row for row in totals if row[0] == SNP)
    party = str(polled.party_ids[SNP])
    assert row[1:4] == ["4", "4 + 0", "+2"]
    # Half of both ballots' votes at the last election.
    assert row[4:] == [
        f"{split['vote'][party]:.1f}",
        f"{split['vote'][party] - 50:+.1f}",
        f"{split['list_vote'][party]:.1f}",
        f"{split['list_vote'][party] - 50:+.1f}",
    ]
    for table, ballot in ((constituency, "vote"), (lists, "list_vote")):
        cells = next(row for row in table if row[0] == SNP)[1:]
        assert len(cells) == len(polled.region_ids)
        assert cells[0].startswith(f"{split[ballot][party]:.1f} (")


def test_the_output_page_says_which_constituencies_changed(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    election_id = model.records[0].election_id

    *_, seats = _tables(_get(app, f"/holyrood/outputs/{election_id}"))

    # The SNP won the first of Glasgow's two last time, and Labour the second.
    kept, gained = HOLYROOD_CONSTITUENCIES["Glasgow"]
    listed = {row[0]: (row[1], row[3]) for row in seats}
    assert listed[kept] == (SNP, "No change")
    assert listed[gained] == (SNP, f"Changed ({LABOUR} → {SNP})")


def test_a_list_seat_goes_to_the_elected_party_not_the_one_with_most_votes(
    app: Flask, db: Database, world: HolyroodWorld
) -> None:
    snp, labour = world.party_ids[SNP], world.party_ids[LABOUR]
    votes = [
        OutputVote(world.list_seat_ids[f"Glasgow List {n}"], party, "", total, won)
        for n in (1, 2, 3)
        for party, total, won in ((snp, 900, False), (labour, 100, True))
    ]
    southside = world.constituency_seat_ids["Glasgow Southside"]
    votes.append(OutputVote(southside, snp, "", 50, True))
    _name, election_id = replace_output(
        Path(db.config.database_path),
        holyrood_uns_scope(world.map_id),
        AS_OF,
        f"Holyrood UNS {AS_OF}",
        votes,
    )

    totals, _, _, seats = _tables(_get(app, f"/holyrood/outputs/{election_id}"))

    listed = {row[0]: row[1:] for row in seats}
    assert listed["Glasgow List 2"] == [LABOUR, f"{SNP} 900; {LABOUR} 100", "List seat"]
    rows = {row[0]: row for row in totals}
    assert rows[LABOUR][1:3] == ["3", "0 + 3"]
    # The constituency vote has none of the list's.
    assert (rows[SNP][4], rows[SNP][6]) == ("100.0", "90.0")
    assert (rows[LABOUR][4], rows[LABOUR][6]) == ("0.0", "10.0")


# ── History ───────────────────────────────────────────────────────────────────


def test_history_has_the_list_vote_and_filters_by_date(
    app: Flask, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF, AS_OF + timedelta(days=1))
    later, earlier = model.records
    list_vote: Any = later.stored.national["list_vote"]

    body = _get(app, f"{HUB}/history?since={later.as_of}")

    assert "List vote interval" in body
    assert f'<td class="num">{list_vote[str(polled.party_ids[SNP])]}</td>' in body
    assert f"/results/{later.election_id}" in body
    assert f"/results/{earlier.election_id}" not in body


@pytest.mark.parametrize("query", ["since={later}&until={earlier}", "since=x"])
def test_history_dates_that_cannot_be_used_filter_nothing(
    app: Flask, polled: HolyroodWorld, model: _Model, query: str
) -> None:
    model.run(AS_OF, AS_OF + timedelta(days=1))
    later, earlier = model.records
    query = query.format(later=later.as_of, earlier=earlier.as_of)

    body = _get(app, f"{HUB}/history?{query}")

    assert "Use valid dates" in body
    for run in (later, earlier):
        assert f"/results/{run.election_id}" in body


# ── Run over a range of dates ─────────────────────────────────────────────────


@pytest.fixture()
def recording_runner(monkeypatch: pytest.MonkeyPatch) -> RecordingRunner:
    runner = RecordingRunner()
    monkeypatch.setattr("console.holyrood.range_run.run_command", runner)
    return runner


def _preview(app: Flask, start: date, end: date, extra: str = "") -> str:
    return _get(app, f"{RANGE}/preview?start_date={start}&end_date={end}{extra}")


def _run_url(body: str) -> str:
    url: str
    [url] = set(re.findall(rf'action="({RANGE}/run/[0-9a-f]+)"', body))
    return url


def test_the_range_form_loads_without_a_baseline_election(app: Flask) -> None:
    assert 'min=""' in _get(app, RANGE)
    [message] = flashes_on_page(_preview(app, AS_OF, AS_OF))
    assert message.startswith("Could not preview the range: Map not found")


def test_a_range_cannot_start_before_the_last_election_is_over(
    app: Flask, world: HolyroodWorld
) -> None:
    assert 'min="2026-05-08"' in _get(app, RANGE)

    [message] = flashes_on_page(_preview(app, date(2026, 5, 7), AS_OF))

    assert message == (
        "Invalid date range: The start date can't be before 2026-05-08, the day after "
        "the Scottish Parliament election the model swings from"
    )


def test_the_preview_matches_what_the_model_then_does(
    app: Flask, db: Database, polled: HolyroodWorld, model: _Model
) -> None:
    model.run(AS_OF)
    path, scope = Path(db.config.database_path), holyrood_uns_scope(polled.map_id)
    end = AS_OF + timedelta(days=2)

    text = _words(_preview(app, AS_OF, end))

    assert "Stored predictions overwritten 1 New predictions 2" in text
    assert "electionmaps/data/results/holyrood-trends.json" in text
    assert (
        "holyrood-prediction.json , holyrood-prediction-meta.json and "
        "holyrood-prediction-uncertainty.json beside it" in text
    )
    assert f"2 dates in this range are after the newest poll ( {AS_OF} )" in (
        text.replace(f"({AS_OF})", f"( {AS_OF} )")
    )
    assert output_dates(path, scope) == {AS_OF}, "the preview ran the model"
    model.run(AS_OF, end)
    assert output_dates(path, scope) == {AS_OF + timedelta(days=n) for n in range(3)}


@pytest.mark.parametrize(
    ("changed", "breaks"),
    [(None, False), ("errors", True), ("sampling", True), ("half-life", True)],
)
def test_the_tracker_warning_follows_holyroods_settings(
    app: Flask,
    db: Database,
    polled: HolyroodWorld,
    model: _Model,
    monkeypatch: pytest.MonkeyPatch,
    changed: str | None,
    breaks: bool,
) -> None:
    model.run(AS_OF)
    later = AS_OF + timedelta(days=1)
    extra = ""
    if changed == "errors":
        other = replace(SETTINGS, sigma_nat=SETTINGS.sigma_nat + 1)
        monkeypatch.setattr(
            range_run, "load_holyrood_uncertainty_config", lambda: other
        )
    elif changed == "sampling":
        sampling = replace(
            evidence.load_poll_sampling_config(), default_sample_size=700
        )
        monkeypatch.setattr(range_run, "load_poll_sampling_config", lambda: sampling)
    elif changed == "half-life":
        extra = "&half_life_days=7"

    assert ("line will break" in _preview(app, later, later, extra)) is breaks


def test_the_run_uses_holyroods_script_and_full_export(
    app: Flask, polled: HolyroodWorld, recording_runner: RecordingRunner
) -> None:
    url = _run_url(_preview(app, AS_OF, AS_OF + timedelta(days=1)))
    confirmed = {
        "dry_run": "false",
        "confirm_overwrite": "on",
        "export_when_done": "on",
    }

    response = app.test_client().post(url, data=confirmed)

    assert response.status_code == 303
    command, export = recording_runner.calls
    assert command == (
        sys.executable,
        str(HOLYROOD_MODEL_SCRIPT),
        "--start-date",
        "2026-05-30",
        "--end-date",
        "2026-05-31",
        "--continue-on-error",
        "--progress-every",
        "1",
    )
    assert export == (sys.executable, str(EXPORT_ELECTION_SCRIPT))
    assert recording_runner.timeouts[0] == MODEL_TIMEOUT_SECONDS + 2 * (
        HOLYROOD_RANGE.pace.limit
    )
    job = _get(app, response.headers["Location"])
    assert "Holyrood model, 2026-05-30 to 2026-05-31" in job
    assert f'href="{RANGE}/preview?' in job


def test_one_parliaments_preview_cannot_start_the_others_run(
    app: Flask, polled: HolyroodWorld, recording_runner: RecordingRunner
) -> None:
    url = _run_url(_preview(app, AS_OF, AS_OF))

    response = app.test_client().post(
        url.replace("/holyrood/", "/westminster/"),
        data={"dry_run": "false", "confirm_overwrite": "on"},
    )

    assert response.headers["Location"] == "/westminster/model/range"
    assert recording_runner.calls == []


@pytest.mark.parametrize(
    ("last", "summary", "has_note"),
    [
        (AS_OF, "1 of 2 (2026-05-29). 1 worked and were saved", True),
        (AS_OF - timedelta(days=1), "1 of 1 (2026-05-29). None worked", False),
    ],
    ids=["some", "all"],
)
def test_failed_dates_are_named(
    app: Flask,
    db: Database,
    polled: HolyroodWorld,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    last: date,
    summary: str,
    has_note: bool,
) -> None:
    """The real model's output, from the day before the first poll."""

    class InProcess(RecordingRunner):
        def __call__(self, command: Any, *, cwd: Any = None, timeout: int) -> Any:
            result = super().__call__(command, cwd=cwd, timeout=timeout)
            capsys.readouterr()
            with pytest.raises(HistoryRecomputationError):
                holy._run_main(monkeypatch, db, *command[2:])
            result.returncode, result.stdout = 1, capsys.readouterr().out
            return result

    monkeypatch.setattr(range_run, "run_command", InProcess())
    url = _run_url(_preview(app, AS_OF - timedelta(days=1), last))

    response = app.test_client().post(
        url, data={"dry_run": "false", "confirm_overwrite": "on"}
    )

    text = _words(_get(app, response.headers["Location"]))
    assert f"Failed dates: {summary}." in text
    assert ("prediction files are for the last date that worked" in text) is has_note


def test_a_baseline_without_a_date_is_reported(
    app: Flask, db: Database, world: HolyroodWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(range_run, "BASELINE_ELECTION_NAME", "Another election")

    [message] = flashes_on_page(_preview(app, AS_OF, AS_OF))

    assert message == (
        "Could not preview the range: The Scottish Parliament election the model "
        "swings from is not stored, or has no date"
    )
