#!/usr/bin/env python3
"""Backtest the Westminster model on past elections and compare it with the baseline.

Reads committed fixtures and, when present, a local file of four older election pairs.
Never opens the elections database; writes nothing unless ``--json`` is given.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from models.westminster.backtest import (
    ALL_PAIRS,
    BASELINE_PATH,
    CAMPAIGNS,
    EXTRA_PAIRS,
    EXTRA_PAIRS_PATH,
    BacktestError,
    BacktestSettings,
    Score,
    build_report,
    choose_spread_version,
    load_campaign_polls,
    load_pairs,
    score_end_to_end,
    score_given_votes,
    score_spread_versions,
)

Report = Mapping[str, Any]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--extra-pairs",
        type=Path,
        default=EXTRA_PAIRS_PATH,
        help="Local file of the four pairs not in the repository (default: %(default)s)",
    )
    parser.add_argument(
        "--baseline", type=Path, default=BASELINE_PATH, help="Scores to compare with"
    )
    parser.add_argument("--json", type=Path, help="Also write the scores to this file")
    parser.add_argument(
        "--regional-spread",
        action="store_true",
        help="Only compare ways of treating the English regions' differences in the "
        "campaign polls",
    )
    args = parser.parse_args(argv)
    if args.regional_spread and args.json:
        parser.error("--json does not apply to --regional-spread")
    try:
        if args.regional_spread:
            print(compare_spread_versions(BacktestSettings.current()))
            return 0
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        report = run(args.extra_pairs, BacktestSettings.current())
    except (OSError, ValueError) as err:
        print(f"Backtest failed: {err}", file=sys.stderr)
        return 1
    print(render(report, baseline))
    if args.json:
        args.json.write_text(
            json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return 0


def run(extra_pairs: Path, settings: BacktestSettings) -> dict[str, Any]:
    """Score every available pair and the three campaigns."""
    pairs = load_pairs()
    if extra_pairs.exists():
        extra = load_pairs(extra_pairs)
        if extra.keys() != set(EXTRA_PAIRS):
            raise BacktestError(f"{extra_pairs} must hold {', '.join(EXTRA_PAIRS)}")
        pairs |= extra
    else:
        print(
            f"Not scored: {', '.join(EXTRA_PAIRS)}. {extra_pairs} does not exist; the "
            "file is kept out of the repository because its source gives no terms for "
            "reuse."
        )
    return build_report(
        {
            label: score_given_votes(pairs[label], settings)
            for label in ALL_PAIRS
            if label in pairs
        },
        {
            str(year): score_end_to_end(
                year, pairs[label], load_campaign_polls(year), settings
            )
            for year, (_day, label) in CAMPAIGNS.items()
        },
        settings,
    )


def compare_spread_versions(settings: BacktestSettings) -> str:
    """The versions' campaign scores, and the one the production averaging chooses."""
    pairs = load_pairs()
    scores = score_spread_versions(pairs, settings)
    chosen = choose_spread_version(
        {
            version: sum(score.misallocated for score in campaigns)
            for version, campaigns in scores.items()
        }
    )
    return "\n".join(
        [
            *_spread_table("Each region of an area given the area's swing", scores),
            f"Chosen: {chosen}",
            "",
            *_spread_table(
                "Each region of an area given the area's own percentages",
                score_spread_versions(pairs, settings, copy_areas=True),
            ),
        ]
    )


def _spread_table(title: str, scores: Mapping[str, Sequence[Score]]) -> list[str]:
    years = "".join(f"{year:>6}" for year in CAMPAIGNS)
    lines = [title, f"{'':<22}{years}{'total':>8}{'without 2024':>14}{'ranges':>9}"]
    for version, campaigns in scores.items():
        missed = [score.misallocated for score in campaigns]
        earlier = sum(s.misallocated for s in campaigns if s.label != "2024")
        hits = sum(score.hits for score in campaigns)
        ranges = sum(len(score.ranges) for score in campaigns)
        lines.append(
            f"{version:<22}{''.join(f'{count:>6}' for count in missed)}"
            f"{sum(missed):>8}{earlier:>14}{f'{hits}/{ranges}':>9}"
        )
    return lines


def render(report: Report, baseline: Report) -> str:
    """The scores as text, each beside the baseline's."""
    lines = ["Settings changed from the baseline:"]
    changes = _setting_changes(report["settings"], baseline["settings"])
    lines += changes or ["  none"]
    for test, title in (
        ("given_votes", "Given the actual votes"),
        ("end_to_end", "End to end, from campaign polls"),
    ):
        current, before = report[test], baseline[test]
        total = sum(e["misallocated"] for e in current["elections"].values())
        lines += [
            "",
            f"{title}: net seats misallocated, and ranges holding the result",
            f"{'':<26}{'now':>8}{'baseline':>10}{'ranges':>9}{'baseline':>10}{'total without it':>18}",
        ]
        for label, score in current["elections"].items():
            old = before["elections"][label]
            lines.append(
                f"{label:<26}{score['misallocated']:>8}{old['misallocated']:>10}"
                f"{_hits(score):>9}{_hits(old):>10}"
                f"{total - score['misallocated']:>18}"
            )
        lines += [
            f"{name.replace('_', ' '):<26}{value:>8}{before['totals'].get(name, '-'):>10}"
            for name, value in current["totals"].items()
        ]
    lines += ["", "Seats: result, projection and range (baseline's in brackets)"]
    for test in ("given_votes", "end_to_end"):
        for label, score in report[test]["elections"].items():
            old = baseline[test]["elections"][label]
            lines.append(f"{label} {test.replace('_', ' ')}")
            lines += [
                f"  {party:<8}{score['actual'][party]:>4}  "
                f"{_seats(score, party)}  ({_seats(old, party)})"
                for party in score["ranges"]
            ]
    return "\n".join(lines)


def _setting_changes(current: Report, baseline: Report) -> list[str]:
    def flat(settings: Report) -> dict[str, object]:
        groups = ("uncertainty", "poll_average")
        values = {name: v for name, v in settings.items() if name not in groups}
        for group in groups:
            values |= settings.get(group, {})
        return values

    now, before = flat(current), flat(baseline)
    return [
        f"  {name}: {before.get(name, 'absent')} -> {now.get(name, 'absent')}"
        for name in sorted(now.keys() | before.keys())
        if now.get(name) != before.get(name)
    ]


def _hits(score: Report) -> str:
    return f"{score['ranges_hit']}/{len(score['ranges'])}"


def _seats(score: Report, party: str) -> str:
    low, _median, high = score["ranges"][party]
    return f"{score['projected'].get(party, 0):>3} [{low}-{high}]"


if __name__ == "__main__":
    raise SystemExit(main())
