"""How the UK poll averages, Westminster's and Holyrood's, weigh their polls.

- **Age:** a poll's weight halves every half-life. The half-life is constant until a
  known polling day is near, then falls in a straight line, so that the average follows
  late movement. Polls older than a few half-lives are left out.
- **Pollster:** no pollster has more than a set share of an average's weight, so one
  that publishes often cannot set it alone.

Each parliament has its own settings, in the ``poll_average_config.json`` beside its
model. There is no default file: a caller always says whose settings it wants.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta
from pathlib import Path

from models.support.cli import validate_day_count, validate_half_life
from models.support.polling import candidate_since


class PollAverageConfigError(ValueError):
    """The poll average settings are malformed or out of range."""


# ── Configuration ─────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class PollAverageConfig:
    """Settings of the poll average.

    Attributes:
        half_life_days: Days over which a poll's weight halves, away from an election.
        polling_day_half_life_days: The half-life on polling day.
        speed_up_days: Days before polling day at which the half-life starts to fall.
        window_half_lives: Length of the polling window, in half-lives.
        min_window_days: The shortest the window can be.
        max_pollster_share: Largest share of an average's weight one pollster can have.
            1 switches the limit off.
        pollster_share_headroom: With too few pollsters to share the weight under that
            limit, the limit is this divided by their number.
        polling_day: The next election to this parliament, or None while its date is
            not known.
    """

    half_life_days: float
    polling_day_half_life_days: float
    speed_up_days: int
    window_half_lives: float
    min_window_days: int
    max_pollster_share: float
    pollster_share_headroom: float
    polling_day: date | None

    def __post_init__(self) -> None:
        """Reject values outside their documented ranges.

        Raises:
            PollAverageConfigError: A value is non-finite or out of range.
        """
        checks = (
            ("half_life_days", self.half_life_days > 0, "be positive"),
            (
                "polling_day_half_life_days",
                0 < self.polling_day_half_life_days <= self.half_life_days,
                "be positive and at most half_life_days",
            ),
            ("speed_up_days", self.speed_up_days > 0, "be positive"),
            ("window_half_lives", self.window_half_lives > 0, "be positive"),
            ("min_window_days", self.min_window_days >= 0, "be zero or greater"),
            ("max_pollster_share", 0 < self.max_pollster_share <= 1, "be in (0, 1]"),
            ("pollster_share_headroom", self.pollster_share_headroom > 1, "be above 1"),
        )
        for name, is_valid, requirement in checks:
            value = getattr(self, name)
            if not math.isfinite(value) or not is_valid:
                raise PollAverageConfigError(
                    f"{name} must {requirement}, got {value!r}"
                )

    def to_json(self) -> dict[str, object]:
        """Return the settings as JSON data."""
        day = self.polling_day
        return asdict(self) | {"polling_day": None if day is None else day.isoformat()}


def load_poll_average_config(config_path: Path) -> PollAverageConfig:
    """Load one parliament's poll average settings.

    The file must give every :class:`PollAverageConfig` field and nothing else, so that
    the values are written in one place only.

    Args:
        config_path: The parliament's JSON file.

    Raises:
        PollAverageConfigError: The file cannot be read, is not a JSON object with
            exactly those keys, or holds a value of the wrong type or range.
    """
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise PollAverageConfigError(f"cannot read {config_path}: {err}") from err
    if not isinstance(data, dict):
        raise PollAverageConfigError(f"{config_path} must hold a JSON object")
    known = {item.name for item in fields(PollAverageConfig)}
    if data.keys() != known:
        raise PollAverageConfigError(
            f"{config_path} has missing or unknown settings: "
            f"{', '.join(sorted(data.keys() ^ known))}"
        )
    return PollAverageConfig(
        half_life_days=_number(data, "half_life_days"),
        polling_day_half_life_days=_number(data, "polling_day_half_life_days"),
        speed_up_days=_integer(data, "speed_up_days"),
        window_half_lives=_number(data, "window_half_lives"),
        min_window_days=_integer(data, "min_window_days"),
        max_pollster_share=_number(data, "max_pollster_share"),
        pollster_share_headroom=_number(data, "pollster_share_headroom"),
        polling_day=_optional_date(data, "polling_day"),
    )


def _number(data: Mapping[str, object], key: str) -> float:
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise PollAverageConfigError(f"{key} must be a number, got {value!r}")
    try:
        return float(value)
    except OverflowError as err:
        raise PollAverageConfigError(f"{key} is out of range") from err


def _integer(data: Mapping[str, object], key: str) -> int:
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise PollAverageConfigError(f"{key} must be an integer, got {value!r}")
    return value


def _optional_date(data: Mapping[str, object], key: str) -> date | None:
    value = data[key]
    if value is None:
        return None
    try:
        if isinstance(value, str):
            return date.fromisoformat(value)
    except ValueError as err:
        raise PollAverageConfigError(f"{key}: {err}") from err
    raise PollAverageConfigError(f"{key} must be a date or null, got {value!r}")


# ── Age ───────────────────────────────────────────────────────────────────────


def _is_speeding_up(as_of: date, config: PollAverageConfig) -> bool:
    if config.polling_day is None:
        return False
    return 0 <= (config.polling_day - as_of).days < config.speed_up_days


def half_life_for(as_of: date, config: PollAverageConfig) -> float:
    """The half-life in days for a run dated *as_of*.

    A run dated after the configured polling day ignores it.
    """
    if config.polling_day is None or not _is_speeding_up(as_of, config):
        return config.half_life_days
    days_out = (config.polling_day - as_of).days
    fastest = config.polling_day_half_life_days
    return fastest + (config.half_life_days - fastest) * days_out / config.speed_up_days


def window_days_for(half_life_days: float, config: PollAverageConfig) -> int:
    """How many days before a run a poll may end and still count, rounded up.

    At most the whole calendar, so that a huge half-life means "every poll".
    """
    days = min(config.window_half_lives * half_life_days, date.max.toordinal())
    return max(config.min_window_days, math.ceil(days))


def averaging_for(
    as_of: date,
    config: PollAverageConfig,
    *,
    half_life_days: float | None = None,
    window_days: int | None = None,
) -> tuple[float, int]:
    """The half-life and window, in days, for a run dated *as_of*.

    An explicit *half_life_days* or *window_days* wins over the settings. The window
    otherwise follows from the half-life used, explicit or not.
    """
    half_life = (
        half_life_for(as_of, config)
        if half_life_days is None
        else validate_half_life(half_life_days)
    )
    window = (
        window_days_for(half_life, config)
        if window_days is None
        else validate_day_count(window_days, "polling window")
    )
    return half_life, window


def automatic_window_days(
    config: PollAverageConfig, half_life_days: float | None
) -> Callable[[date], int]:
    """The settings' polling window for a date, given any explicit half-life."""
    return lambda as_of: averaging_for(as_of, config, half_life_days=half_life_days)[1]


@dataclass(frozen=True, slots=True)
class PollAveraging:
    """The settings and dates one poll average was made with.

    Attributes:
        config: The settings.
        since: First day a poll could end on.
        as_of: Last day a poll could end on, which weights are measured from.
        half_life_days: The half-life used, from the settings or given for the run.
        is_half_life_explicit: Whether it was given for the run.
        is_window_explicit: Whether the window was given for the run.
    """

    config: PollAverageConfig
    since: date
    as_of: date
    half_life_days: float
    is_half_life_explicit: bool
    is_window_explicit: bool

    @classmethod
    def for_run(
        cls,
        as_of: date,
        config: PollAverageConfig,
        *,
        half_life_days: float | None = None,
        window_days: int | None = None,
    ) -> PollAveraging:
        """How a run dated *as_of* would weigh polls, given what was asked for.

        None takes the settings' own half-life or window, as in :func:`averaging_for`.
        """
        half_life, window = averaging_for(
            as_of, config, half_life_days=half_life_days, window_days=window_days
        )
        return cls(
            config,
            candidate_since(as_of, timedelta(days=window)),
            as_of,
            half_life,
            is_half_life_explicit=half_life_days is not None,
            is_window_explicit=window_days is not None,
        )

    @property
    def identity(self) -> str:
        """A fingerprint shared by runs that weigh polls by the same rule.

        The polling day and the settings that go with it count only while they shorten
        this run's half-life, which they never do to an explicit one. An explicit
        half-life counts if it is not the usual one. An explicit window counts if it
        is not the automatic one, or if the automatic one is changing day by day.
        """
        rule = self.config.to_json()
        is_shortened = not self.is_half_life_explicit and _is_speeding_up(
            self.as_of, self.config
        )
        if not is_shortened:
            for name in ("polling_day", "polling_day_half_life_days", "speed_up_days"):
                del rule[name]
        if self.is_half_life_explicit and (
            self.half_life_days != self.config.half_life_days
        ):
            rule["explicit_half_life_days"] = self.half_life_days
        window = (self.as_of - self.since).days
        if self.is_window_explicit and (
            is_shortened or window != window_days_for(self.half_life_days, self.config)
        ):
            rule["explicit_window_days"] = window
        serialised = json.dumps(rule, sort_keys=True)
        return hashlib.sha256(serialised.encode("utf-8")).hexdigest()[:16]

    def to_json(self) -> dict[str, object]:
        """Return what was used, and the settings, as JSON data."""
        return {
            "identity": self.identity,
            "half_life_days": self.half_life_days,
            "is_half_life_explicit": self.is_half_life_explicit,
            "is_window_explicit": self.is_window_explicit,
            "window_days": (self.as_of - self.since).days,
            "since": self.since.isoformat(),
            "as_of": self.as_of.isoformat(),
            "settings": self.config.to_json(),
        }


# ── Pollster ──────────────────────────────────────────────────────────────────


def cap_pollster_weights[PollsterKey: Hashable](
    weights: Mapping[PollsterKey, float], config: PollAverageConfig
) -> dict[PollsterKey, float]:
    """Limit each pollster's share of an average's weight, keeping the total.

    What a pollster has above the limit goes to the others in proportion to their
    weights. That can push another over, which is then limited in turn.

    Args:
        weights: Each pollster's positive weight, summed over its polls.
        config: The settings that hold the limit.

    Returns:
        The new weights, identical to the old if no pollster is over the limit.
    """
    capped = dict(weights)
    if not capped:
        return capped
    total = sum(weights.values())
    limit = total * max(
        config.max_pollster_share, config.pollster_share_headroom / len(weights)
    )
    at_limit: set[PollsterKey] = set()
    # The limit times the number of pollsters is above the total, so some pollster
    # always stays below it and can take the excess.
    while over := {
        key for key, weight in capped.items() if key not in at_limit and weight > limit
    }:
        at_limit |= over
        rest = {key: w for key, w in weights.items() if key not in at_limit}
        scale = (total - limit * len(at_limit)) / sum(rest.values())
        capped = dict.fromkeys(weights, limit) | {
            key: weight * scale for key, weight in rest.items()
        }
    return capped


def limited_poll_weights[PollsterKey: Hashable](
    polls: Sequence[tuple[PollsterKey, float]], config: PollAverageConfig
) -> list[float]:
    """Each poll's weight in an average once no pollster is over the limit.

    A pollster's polls keep their weights relative to each other.

    Args:
        polls: Each poll's pollster and positive weight.
        config: The settings that hold the limit.
    """
    by_pollster: dict[PollsterKey, float] = defaultdict(float)
    for pollster, weight in polls:
        by_pollster[pollster] += weight
    limited = cap_pollster_weights(by_pollster, config)
    return [
        weight * (limited[pollster] / by_pollster[pollster])
        for pollster, weight in polls
    ]
