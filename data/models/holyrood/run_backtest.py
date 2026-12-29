#!/usr/bin/env python3
"""Score the Holyrood model on the 2016, 2021 and 2026 elections and write the report.

Reads committed files only: it never opens the elections database.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path

from models.holyrood.backtest import (
    CAMPAIGNS,
    CHANGES,
    FLAT,
    GREENS_2011_LIST_SHARE,
    MODEL,
    OLD_AVERAGE,
    OLD_HALF_LIFE_DAYS,
    Backtest,
    BacktestError,
    Campaign,
    Evidence,
    Score,
    Scores,
    campaign_poll_average,
    national_shares,
    run_backtest,
)
from models.holyrood.holyrood_uncertainty import HolyroodPollAggregation, HolyroodRanges
from models.holyrood.run_holyrood_uns_model import OTHERS_PARTY_NAME
from models.support.poll_average import averaging_for

REPORT_PATH = Path(__file__).resolve().parents[2] / "docs" / "holyrood-backtest.md"

# The party whose average shows the polls' weights: every poll has a figure for it.
_WEIGHTS_PARTY = "Scottish National Party"
# Polls with less of the average than this are counted together.
_MIN_LISTED_WEIGHT = 1.0

# Two methods this close in every election are reported as too close to tell apart.
_NEGLIGIBLE_SEATS = 1
# How often the ranges should hold, and how often ones that are too narrow might.
_RANGE_COVERAGE = 0.9
_NARROW_COVERAGE = 0.8
# A score with less chance than this is evidence about the ranges' width.
_UNLIKELY = 0.05


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=REPORT_PATH,
        help="Where to write the report (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    try:
        backtest = run_backtest()
        args.output.write_text(render(backtest), encoding="utf-8")
    except (OSError, ValueError) as err:
        print(f"Backtest failed: {err}", file=sys.stderr)
        return 1
    print("\n".join(_summary(backtest)))
    print(f"\nWrote {args.output}")
    return 0


# ── Report ────────────────────────────────────────────────────────────────────


def render(backtest: Backtest) -> str:
    """The whole report as Markdown."""
    return "\n".join(
        [
            "# Holyrood backtest",
            "",
            (
                "Written by `models/holyrood/run_backtest.py`; don't edit it by hand. "
                "[Models](models.md#backtest-the-holyrood-model) says how to rerun it."
            ),
            "",
            (
                "The Holyrood model, with today's settings, forecasts three elections that "
                "have already happened: 2016 from the 2011 result, 2021 from 2016, and "
                "2026 from the 2021 result moved to the 2026 boundaries. Each is forecast "
                "twice: from the campaign polls as they stood the day before, and from the "
                "actual votes."
            ),
            "",
            *_summary(backtest),
            "",
            *reading(backtest),
            "",
            *limits(backtest.from_polls[MODEL]),
            *(
                line
                for year in CAMPAIGNS
                for line in ("", *_election(backtest, CAMPAIGNS[year]))
            ),
            "",
            *_faults(backtest),
            "",
            *_method(backtest.from_polls[MODEL]),
            "",
        ]
    )


def _table(header: Sequence[str], rows: Iterable[Sequence[object]]) -> Iterator[str]:
    yield f"| {' | '.join(header)} |"
    yield "|-" * len(header) + "|"
    for row in rows:
        yield f"| {' | '.join(map(str, row))} |"


def _seats(count: int) -> str:
    return f"{count} seat{'' if count == 1 else 's'}"


def _hits(scores: Scores) -> list[bool]:
    return [hit for score in scores.values() for hit in score.range_hits.values()]


def _all_held(scores: Scores) -> str:
    hits = _hits(scores)
    return f"{sum(hits)} of {len(hits)}" if hits else ""


def _total_wrong(scores: Scores) -> int:
    return sum(score.seats_wrong for score in scores.values())


def _total_constituencies(scores: Scores) -> int:
    return sum(score.constituencies_wrong for score in scores.values())


def _score_rows(versions: Mapping[str, Scores], label: str = "") -> Iterator[list[str]]:
    for name, scores in versions.items():
        yield [
            f"{label}{name}",
            *(str(score.seats_wrong) for score in scores.values()),
            f"{_total_wrong(scores)}",
            str(_total_constituencies(scores)),
            _all_held(scores),
        ]


def _summary(backtest: Backtest) -> list[str]:
    seats = sum(sum(e.result.seats.values()) for e in backtest.evidence.values())
    constituencies = sum(len(e.region_by_seat) for e in backtest.evidence.values())
    header = [
        "Forecast",
        *(f"{year}: seats wrong" for year in backtest.evidence),
        f"Seats wrong, of {seats}",
        f"Constituencies wrong, of {constituencies}",
        "90% ranges that held",
    ]
    return [
        "## Scores",
        "",
        *_table(
            header,
            [
                *_score_rows(backtest.from_polls, "From polls: "),
                *_score_rows(backtest.from_votes, "From the votes: "),
            ],
        ),
        "",
        (
            "- **Seats wrong** is half the sum of the differences between the parties' "
            "forecast and actual totals, constituency and list seats together. Each "
            "election has 129."
        ),
        "- **Constituencies wrong** counts those of the 73 given to the wrong party.",
        (
            "- **Ranges** are scored for the parties that won a seat, leaving out "
            '"Others", which is several parties. Only the model\'s own were simulated.'
        ),
        (
            "- **Flat swing** is the model without its "
            "[seat rule](models.md#how-a-holyrood-swing-reaches-the-seats): every "
            "seat moves by the same points."
        ),
        (
            "- **The old poll average** is the model's before it had "
            "[its own poll rule](models.md#which-polls-count-for-holyrood): polls of the "
            f"last year, a {OLD_HALF_LIFE_DAYS:g}-day half-life up to polling day and no "
            "limit on one pollster."
        ),
    ]


def reading(backtest: Backtest) -> list[str]:
    """What the scores show, each claim worked out from them."""
    polls, votes = backtest.from_polls, backtest.from_votes
    missed = [
        f"{party} in {year} ({score.actual[party]} seats, range {_range(score, party)})"
        for year, score in polls[MODEL].items()
        for party, held in score.range_hits.items()
        if not held
    ]
    return [
        "## What it shows",
        "",
        (
            f"- **From the polls the model gets {_total_wrong(polls[MODEL])} seats wrong,** "
            f"against {_total_wrong(polls[FLAT])} for flat swing. From the actual votes it "
            f"is {_total_wrong(votes[MODEL])} against {_total_wrong(votes[FLAT])}. "
            f"{_flat_swing_verdict(polls, votes)}"
        ),
        f"- **{_all_held(polls[MODEL])} ranges held** from the polls. "
        + (f"Missed: {', '.join(missed)}." if missed else "None was missed."),
        f"- {_worst_years(polls[MODEL], votes[MODEL])}",
        f"- {_old_average_verdict(polls[MODEL], polls[OLD_AVERAGE])}",
    ]


def _flat_swing_verdict(
    polls: Mapping[str, Scores], votes: Mapping[str, Scores]
) -> str:
    gap = max(
        abs(score.seats_wrong - versions[FLAT][year].seats_wrong)
        for versions in (polls, votes)
        for year, score in versions[MODEL].items()
    )
    if gap > _NEGLIGIBLE_SEATS:
        return f"In one election they are {gap} seats apart."
    return (
        f"They are never more than {_seats(_NEGLIGIBLE_SEATS)} apart in one election, "
        "too little to tell the seat rule from flat swing."
    )


def _worst_years(polls: Scores, votes: Scores) -> str:
    def worst(scores: Scores) -> tuple[str, int]:
        most = max(score.seats_wrong for score in scores.values())
        years = [str(y) for y, score in scores.items() if score.seats_wrong == most]
        return " and ".join(years), most

    (polls_years, polls_most), (votes_years, votes_most) = worst(polls), worst(votes)
    if polls_years == votes_years:
        verdict = (
            f"**Most seats wrong both ways: {polls_years},** with {polls_most} from the "
            f"polls and {votes_most} from the actual votes."
        )
    else:
        verdict = (
            f"**Most seats wrong from the polls: {polls_years},** with {polls_most}. "
            f"From the actual votes it is {votes_years}, with {votes_most}."
        )
    party_misses = {
        (year, party): score.forecast.get(party, 0) - score.actual.get(party, 0)
        for year, score in polls.items()
        for party in sorted(score.actual.keys() | score.forecast.keys())
    }
    furthest = max(map(abs, party_misses.values()))
    if furthest == 0:
        return verdict
    named = ", ".join(
        f"{party} in {year} ({abs(miss)} too {'many' if miss > 0 else 'few'})"
        for (year, party), miss in party_misses.items()
        if abs(miss) == furthest
    )
    return f"{verdict} Furthest out from the polls: {named}."


def _old_average_verdict(new: Scores, old: Scores) -> str:
    years: dict[str, list[str]] = {"better": [], "worse": [], "the same": []}
    for year, score in new.items():
        now, then = score.seats_wrong, old[year].seats_wrong
        if now == then:
            years["the same"].append(f"{year} ({now} each)")
        else:
            outcome = "better" if now < then else "worse"
            years[outcome].append(f"{year} ({now} against {then})")
    by_year = "; ".join(
        f"{outcome} in {' and '.join(found)}"
        for outcome, found in years.items()
        if found
    )
    return (
        f"**The newer poll average gets {_total_wrong(new)} seats wrong against "
        f"{_total_wrong(old)} for the old one:** {by_year}."
    )


def limits(scores: Scores) -> list[str]:
    """What the model's own *scores* from the polls cannot show.

    Raises:
        BacktestError: So many or so few ranges held that the text would be wrong.
    """
    hits = _hits(scores)
    held, scored = sum(hits), len(hits)
    chance = chance_of_at_least(held, scored, _NARROW_COVERAGE)
    # Holding at most this many is missing at least the rest.
    chance_if_right = chance_of_at_least(scored - held, scored, 1 - _RANGE_COVERAGE)
    if min(chance, chance_if_right) < _UNLIKELY:
        raise BacktestError(
            f"{held} of {scored} ranges held, which now says something about their "
            "width: rewrite the report's section on what three elections can show"
        )
    return [
        "## How little three elections can show",
        "",
        (
            "Three elections are three chances to be wrong, not 387: a polling miss moves "
            "every party's seats at once. The ranges are not separate tests either, since "
            "one party's gain is another's loss."
        ),
        "",
        (
            "Even if they were separate, ranges that are really too narrow, holding only "
            f"{_NARROW_COVERAGE:.0%} of the time, would still hold at least {held} times "
            f"in {scored} with a chance of about {chance:.0%}. So this score does not prove "
            "that the ranges are the right width, and a difference of a few seats does not "
            "rank one method over another."
        ),
        "",
        (
            "The model was also not chosen blind: see "
            "[what a forecast could not have known](#what-a-forecast-could-not-have-known)."
        ),
    ]


def chance_of_at_least(hits: int, trials: int, probability: float) -> float:
    """The chance of *hits* or more in *trials* separate tries."""
    return sum(
        math.comb(trials, n) * probability**n * (1 - probability) ** (trials - n)
        for n in range(hits, trials + 1)
    )


# ── One election ──────────────────────────────────────────────────────────────


def _election(backtest: Backtest, campaign: Campaign) -> list[str]:
    evidence = backtest.evidence[campaign.year]
    from_polls = backtest.from_polls[MODEL][campaign.year]
    from_votes = backtest.from_votes[MODEL][campaign.year]
    assert from_polls.ranges is not None  # The model's own runs are always simulated.
    return [
        f"## {campaign.year}",
        "",
        *_seat_table(from_polls, from_votes),
        "",
        (
            f"From the polls: {from_polls.seats_wrong} seats and "
            f"{from_polls.constituencies_wrong} constituencies wrong. From the votes: "
            f"{from_votes.seats_wrong} and {from_votes.constituencies_wrong}."
        ),
        "",
        "### Polls against votes",
        "",
        *_share_table(evidence, from_polls.ranges),
        "",
        "### Polls used",
        "",
        *_poll_table(evidence, from_polls.ranges),
    ]


def _range(score: Score, party: str) -> str:
    low, high = score.seat_ranges[party]
    return f"{low} to {high}"


def _seat_table(from_polls: Score, from_votes: Score) -> Iterator[str]:
    actual = from_polls.actual

    def forecast(score: Score, party: str) -> list[str]:
        low, high = score.seat_ranges.get(party, (0, 0))
        held = score.range_hits.get(party)
        return [
            str(score.forecast.get(party, 0)),
            f"{low} to {high}",
            "not scored" if held is None else "yes" if held else "**no**",
        ]

    parties = {
        party
        for score in (from_polls, from_votes)
        for party in score.actual.keys() | score.forecast.keys()
    } | {
        party
        for score in (from_polls, from_votes)
        for party, (_low, high) in score.seat_ranges.items()
        if high > 0
    }
    return _table(
        [
            "Party",
            "Seats won",
            "From polls",
            "90% range",
            "Held",
            "From votes",
            "90% range",
            "Held",
        ],
        (
            [
                party,
                str(actual.get(party, 0)),
                *forecast(from_polls, party),
                *forecast(from_votes, party),
            ]
            for party in sorted(parties, key=lambda p: (-actual.get(p, 0), p))
        ),
    )


def _share_table(evidence: Evidence, ranges: HolyroodRanges) -> Iterator[str]:
    assert ranges.list_polls is not None  # Every campaign has list polls.
    ballots = (
        (evidence.baseline.constituencies, evidence.result.constituencies),
        (evidence.baseline.regions, evidence.result.regions),
    )
    shares = [(national_shares(old), national_shares(new)) for old, new in ballots]
    averages = [
        {ranges.party_names[party]: share for party, share in polls.averages.items()}
        for polls in (ranges.constituency_polls, ranges.list_polls)
    ]
    parties = sorted(
        {party for pair in shares for votes in pair for party in votes}
        | {party for average in averages for party in average},
        key=lambda party: (
            party == OTHERS_PARTY_NAME,
            -shares[0][1].get(party, 0),
            -shares[1][1].get(party, 0),
            party,
        ),
    )

    def cells(ballot: int, party: str) -> list[str]:
        before, after = shares[ballot]
        polled, actual = averages[ballot].get(party), after.get(party, 0.0)
        is_excluded = party in evidence.campaign.excluded_parties
        return [
            f"{before.get(party, 0.0):.1f}",
            "none"
            if polled is None
            else f"{polled:.1f}{' (ignored)' if is_excluded else ''}",
            f"{actual:.1f}",
            "" if polled is None or is_excluded else f"{polled - actual:+.1f}",
        ]

    columns = ("before", "polls", "votes", "miss")
    yield "Percent of the vote, on the constituency ballot (C) and the list (L):"
    yield ""
    yield from _table(
        ["Party", *(f"{ballot} {name}" for ballot in "CL" for name in columns)],
        ([party, *cells(0, party), *cells(1, party)] for party in parties),
    )


def _poll_table(evidence: Evidence, ranges: HolyroodRanges) -> Iterator[str]:
    polls = ranges.constituency_polls
    weights = _weights(polls, ranges)
    unsized = sum(
        poll.sample_size is None
        for poll in evidence.polls
        if poll.ballot == "constituency"
    )
    yield (
        f"{len(weights)} surveys, each asking both ballots, from "
        f"[Wikipedia]({evidence.polls_source}) as read on "
        f"{evidence.polls_read_on.isoformat()} "
        f"(`inputs/holyrood/holyrood-{evidence.campaign.year}-polls.json`). "
        + sample_size_note(unsized, ranges.settings.default_sample_size)
    )
    yield ""
    listed = [row for row in weights if row[-1] >= _MIN_LISTED_WEIGHT]
    rest = weights[len(listed) :]
    yield from _table(
        ["Pollster", "Fieldwork", "People", "Weight"],
        (
            [
                pollster,
                f"{start} to {end}",
                "not given" if size is None else f"{size:,}",
                f"{weight:.1f}%",
            ]
            for pollster, start, end, size, weight in listed
        ),
    )
    yield ""
    yield (
        f"The other {len(rest)}, back to {min(row[2] for row in weights)}, have "
        f"{sum(row[-1] for row in rest):.1f}% between them. Weights are for the SNP's "
        "constituency average; a party that some polls leave out has its own."
    )


def sample_size_note(unsized: int, default: int) -> str:
    """Say how many surveys gave no sample size, and what each counts as."""
    if unsized == 0:
        return "All gave a sample size."
    if unsized == 1:
        return f"1 gave no sample size and counts as {default:,} people."
    return f"{unsized} gave no sample size and count as {default:,} people each."


def _weights(
    polls: HolyroodPollAggregation, ranges: HolyroodRanges
) -> list[tuple[str, str, str, int | None, float]]:
    """Each poll's pollster, dates, size and percent of the average, heaviest first."""
    party = next(p for p, name in ranges.party_names.items() if name == _WEIGHTS_PARTY)
    samples = polls.samples[party]
    total = sum(sample.weight for sample in samples)
    return sorted(
        (
            (
                sample.survey[0],
                sample.survey[1].isoformat(),
                sample.survey[2].isoformat(),
                sample.sample_size,
                100 * sample.weight / total,
            )
            for sample in samples
        ),
        key=lambda row: (-row[-1], row[:3]),
    )


# ── Faults and method ─────────────────────────────────────────────────────────


def _faults(backtest: Backtest) -> list[str]:
    model = backtest.from_polls[MODEL]
    versions = {"As scored above": model} | backtest.changed
    header = [
        "From polls",
        *(f"{year}: seats wrong" for year in backtest.evidence),
        "Seats wrong",
        "Constituencies wrong",
        "90% ranges that held",
    ]
    return [
        "## Faults in the inputs",
        "",
        (
            "Three things in the inputs are known to be wrong or missing. The scores above "
            "leave them as they are, for the reasons given with each below. This is what "
            "putting each right does:"
        ),
        "",
        *_table(header, _score_rows(versions)),
        "",
        (
            "The rows count only totals, so a change can move seats and leave its row as "
            "it was. What each one moves in the forecast from the polls:"
        ),
        "",
        *(
            f"- **{name}.** "
            + " ".join(
                f"{f'{year}: ' if len(years) > 1 else ''}"
                f"{what_moves(model[year], backtest.changed[name][year])}"
                for year in years
            )
            for name, (_change, years) in CHANGES.items()
        ),
        "",
        "The faults, and why each is left:",
        "",
        (
            "- **The 2016 constituency polls have no figure for the Greens,** who are "
            'inside "Others" on the source page. The model counts "Others" as published '
            "and gives the Greens no constituency swing. They had no constituency votes in "
            "2011, so they stay on none, and their forecast seats all come from the list, "
            'where the polls do name them. The first change ignores the polls\' "Others"; '
            "the second counts all of it as Greens, the most it could be. The fault is "
            "left because the page gives no Green figure for them. Live forecasts "
            "don't have it: they count only polls begun after the 2026 election."
        ),
        (
            "- **The 2011 list results name the Greens only in Glasgow and Lothian.** "
            'Their votes in the other six regions are inside "Others", so the Greens '
            "start the 2016 forecast too low there and too high a swing is added "
            "everywhere. The third change gives them one share in all six, to reach the "
            f"{GREENS_2011_LIST_SHARE}% they had across Scotland. The fault is "
            "left because that is only an estimate. The database that live runs read has "
            "the same gap, but live forecasts start from the 2026 result, not 2011's."
        ),
        (
            "- **`constituency_regions.json` puts some constituencies in the wrong "
            "region:** two on the boundaries used to 2021 and four on the 2026 ones "
            "(`REGION_CORRECTIONS` in `models/holyrood/backtest.py` lists them). As it "
            "stands, constituency votes in Central Scotland and Lothians West are 45% "
            "above list votes; with the four moved, they match. A constituency win in the "
            "wrong region costs the winner list seats in the wrong place. The last change "
            "moves all six. The fault is left because the live forecast has it too, on the "
            "2026 boundaries, and the scores are for the model as it runs."
        ),
    ]


def what_moves(before: Score, after: Score) -> str:
    """Which forecast seats and range ends differ between two forecasts."""
    seats = [
        f"{seat} goes from {winner} to {after.winners[seat]}"
        for seat, winner in before.winners.items()
        if after.winners[seat] != winner
    ]
    for region in sorted(before.list_seats.keys() | after.list_seats.keys()):
        changes = _seat_changes(
            before.list_seats.get(region, {}), after.list_seats.get(region, {})
        )
        if changes:
            seats.append(f"{region} list seats, {changes}")
    ranges = [
        f"{party} {_range(before, party)} becomes {_range(after, party)}"
        for party in before.seat_ranges
        if before.seat_ranges[party] != after.seat_ranges[party]
    ]
    if not seats and not ranges:
        return "No forecast seat and no national range moves."
    totals = _seat_changes(before.forecast, after.forecast)
    if not seats:
        text = "No forecast seat moves."
    elif totals:
        text = f"Seats: {'; '.join(seats)}. National totals: {totals}."
    else:
        text = f"Seats: {'; '.join(seats)}. National totals stay the same."
    if not ranges:
        return f"{text} No national range moves."
    return f"{text} Ranges: {'; '.join(ranges)}."


def _seat_changes(before: Mapping[str, int], after: Mapping[str, int]) -> str:
    return ", ".join(
        f"{party} {after.get(party, 0) - before.get(party, 0):+d}"
        for party in sorted(before.keys() | after.keys())
        if after.get(party, 0) != before.get(party, 0)
    )


def _method(scores: Scores) -> list[str]:
    any_ranges = next(iter(scores.values())).ranges
    assert any_ranges is not None  # The model's own runs are always simulated.
    config = any_ranges.config
    half_lives = {
        averaging_for(campaign.as_of, campaign_poll_average(campaign))[0]
        for campaign in CAMPAIGNS.values()
    }
    (half_life,) = half_lives
    excluded = ", ".join(
        f"{party} in {campaign.year}"
        for campaign in CAMPAIGNS.values()
        for party in sorted(campaign.excluded_parties)
    )
    return [
        "## How the forecasts are made",
        "",
        (
            "Every forecast goes through the function a live run uses, on a temporary "
            "database built from the files in `inputs/holyrood/`."
        ),
        "",
        "### From the polls",
        "",
        (
            "The forecast is dated the day before polling and counts polls whose fieldwork "
            "began after the previous election and ended in the last year, up to that day. "
            "Each election is its own polling day, which is the only setting changed. The "
            f"half-life has by then fallen to {half_life:.1f} days, so the last fortnight's "
            "polls carry most of the weight. No pollster has a weight of its own based on "
            "its record: all start equal, whatever they did later."
        ),
        "",
        (
            f"The ranges come from {config.simulations:,} simulations with every error: "
            "national, regional, sampling and local, and each party's swing type."
        ),
        "",
        "### From the actual votes",
        "",
        (
            "Scotland's true shares on each ballot replace the poll averages. This tests "
            "only the step from a Scotland-wide swing to seats. The simulation drops two "
            "errors, because nothing is left for them to describe:"
        ),
        "",
        "- the **national** error, since the national shares are known;",
        "- the **sampling** error, since nobody was sampled.",
        "",
        (
            "It keeps the **regional** error, since regions still depart from the "
            "Scotland-wide swing, and the **local** error and swing types within them. So "
            "these ranges are narrower, and test whether those errors are large enough."
        ),
        "",
        "### What a forecast could not have known",
        "",
        (
            "No poll finished after the day before polling is used. The settings and the "
            "data are not so clean:"
        ),
        "",
        (
            "- **The error sizes are Westminster's,** worked out from elections up to 2024, "
            "so later than 2016 and 2021."
        ),
        (
            "- **The seat rule, the half-life and leaving Others out of the list seats** "
            "were chosen after all three results were known, and after trying them on these "
            "elections."
        ),
        (
            "- **Polls are chosen by when fieldwork ended.** The pages do not say when each "
            "was published, so one that ended the day before may have come out later."
        ),
        (
            "- **The pages were read long after the elections,** and may have been "
            "corrected since."
        ),
        (
            f"- **Parties not standing are ignored:** {excluded}, known before polling day. "
            "Alba stood in 2021 and is counted then."
        ),
    ]


if __name__ == "__main__":
    raise SystemExit(main())
