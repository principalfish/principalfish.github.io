"""Build challenges.json, the clues the game shows, from wikipedia_history.db.

A clue is the first sentence of a Wikipedia entry, with nothing in it that gives the
answer away. A year is only taken out where the sentence still reads properly without
it; any other entry that names a nearby year is passed over for a different one from
the same puzzle.

The daily game plays the puzzles in the order of the file, which is shuffled so that
neighbouring days aren't neighbouring years. An export keeps that order, along with every
clue that is still valid.
"""

import argparse
import json
import random
import re
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple, TypedDict

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "wikipedia_history.db"
FIXES_PATH = HERE / "clue-fixes.json"
OUTPUT_PATH = HERE / "challenges.json"

MIN_CLUES = 3
MAX_CLUES = 5
MIN_CLUE_LENGTH = 30
MIN_CLUE_WORDS = 5

# A number this close to the answer is taken to be a year that gives it away.
GIVEAWAY_YEARS = 100
# Up to this year, days, ages and head counts look just like years, so a number has to
# be used as a year to count as one.
SMALL_YEAR = 200

SPAN_YEARS = {"year": 1, "decade": 10, "century": 100}

MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October"
    r"|November|December)"
)
ERA = r"(?:BCE|BC|CE|AD)"
YEAR = rf"(?:AD\s*)?\d{{1,4}}(?:\s*{ERA}\b)?"

# "April 14", "April 18–April 21", "August 10 or 12", with nothing else on the line.
BARE_DATE = re.compile(
    rf"{MONTH}(?:\s+[0-3]?\d)?(?:\s*(?:–|-|or|and|to|/)\s*(?:{MONTH}\s*)?(?:[0-3]?\d)?)?"
)
DATE_PREFIX = re.compile(rf"^{BARE_DATE.pattern}\s*[–—:-]\s*")

# A full stop after one of these doesn't end the sentence. I, V and X are left out of
# the initials because they are nearly always the number of a king or pope.
ABBREVIATION = re.compile(
    r"(?:\b(?:St|Ste|Mt|Ft|Dr|Mr|Mrs|Messrs|Gen|Col|Lt|Capt|Cpt|Sgt|Maj|Cmdr|Adm|Rev"
    r"|Hon|Msgr|Prof|Gov|Sen|Rep|Sr|Jr|Bros|Inc|Co|Corp|Ltd|No|Nos|vs|v|c|ca|r|b|d|fl"
    r"|approx)|\b[A-HJ-UWYZ]|\b[A-Z]\.[A-Z])\.$"
)
SENTENCE_BREAK = re.compile(r"(?<=[.!?])(\s+)(?=[\"“‘]*[^\W_a-z]|[(\[])")

NUMBER = re.compile(r"(?<![\d,.])\d{1,4}(?=s?\b)(?!\d|,\d{3}|\.\d)")
CENTURY = re.compile(
    r"(?:\d(?:st|nd|rd|th)|\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth"
    r"|ninth|(?:thir|four|fif|six|seven|eigh|nine)teenth|tenth|eleventh|twelfth|twentieth|twenty-first))"
    r"[\s-]+(?:century|centuries|millennium)\b",
    re.IGNORECASE,
)
NUMBER_WITH_ERA = re.compile(rf"\d\s*{ERA}\b|\bAD\s*\d")

# A year or range of years set off from the event it heads. The mark after it can't join
# it to what follows, as in "12,000 men", "2019–20 protests" or "9-year-old Henry".
YEAR_HEADING = re.compile(
    rf"^(?:{YEAR}\s*[–/-]\s*)?(?:AD\s*)?\d{{1,4}}(?P<era>\s*{ERA}\b)?\??"
    rf"(?:\s*[–—:]|\s*-(?=\s|[^\W\d_a-z])|,(?=\s))(?!\d)\s*"
)
# Words that leave a sentence unfinished if the year after them goes: "as it did in 788".
NEEDS_YEAR = re.compile(
    r"\b(?:as|than|that|which|who|is|are|was|were|be|been|do|does|did|has|have|had"
    r"|begin|begins|began|begun|start|starts|started|end|ends|ended|finished|completed"
    r"|ready|ordered|held|renamed|who had died)$"
)
# Words that make the number after them a year, whatever follows it.
ALWAYS_YEAR_BEFORE = re.compile(
    r"\b(?:in|until|till|since|year|early|late|mid|spring|summer|autumn|winter)[\s-]+$",
    re.IGNORECASE,
)
# What comes just before and after any other number that is used as a year.
YEAR_BEFORE = re.compile(
    r"(?:\b(?:by|from|after|before|around|circa|c\.|ca\.|to|and|of|as)|[(–—/-]|^\W*)\s*$",
    re.IGNORECASE,
)
YEAR_AFTER = re.compile(
    r"\s*(?:$|[.,;:)/–—-](?!\s*(?:year|month|day|hour|mile|kilo|foot|feet|man|metre|meter)))"
)


class Challenge(TypedDict):
    """One puzzle, in the short-keyed form the page reads."""

    y: int
    e: str
    t: str
    f: list[str]


class Target(NamedTuple):
    """The answer to a puzzle: the first year of a year, decade or century."""

    year: int
    era: str
    timeframe: str

    def __str__(self) -> str:
        """Return the form used as a key in clue-fixes.json, e.g. ``87 AD year``."""
        return f"{self.year} {self.era} {self.timeframe}"

    @property
    def years(self) -> range:
        """Every year that counts as a right answer."""
        return range(self.year, self.year + SPAN_YEARS[self.timeframe])


class ExportError(Exception):
    """The database can't supply enough clues for a puzzle."""


def is_long_enough(text: str) -> bool:
    """Whether the text says enough to be a clue."""
    return len(text) >= MIN_CLUE_LENGTH and len(text.split()) >= MIN_CLUE_WORDS


def first_sentence(text: str) -> str:
    """Return the first sentence, or more if that alone is too short to be a clue."""
    sentence = ""
    for part in SENTENCE_BREAK.split(text):
        sentence += part
        if is_long_enough(sentence) and not ABBREVIATION.search(sentence.strip()):
            break
    return sentence.strip()


def is_used_as_year(number: int, before: str, after: str, target: Target) -> bool:
    """Tell a small number that is a year from a day, an age or a head count."""
    is_day = number <= 31 and (
        re.search(rf"{MONTH}\s+(?:\d+\s*(?:or|and|to|[–/-])\s*)?$", before)
        or re.match(rf"\s+(?:{MONTH}|of\s+{MONTH})\b", after)
    )
    if is_day:
        return False
    # The answer itself is a giveaway even as a head count.
    if number in target.years:
        return True
    if re.search(rf"{MONTH}(?:\s+\d+,)?\s*$", before):
        return True
    is_decade = number % 10 == 0 and after.startswith("s")
    if is_decade or ALWAYS_YEAR_BEFORE.search(before):
        return True
    return bool(YEAR_BEFORE.search(before) and YEAR_AFTER.match(after))


def names_a_nearby_year(text: str, target: Target) -> bool:
    """Whether the text has a year close enough to give the answer away."""
    nearby = range(
        target.years.start - GIVEAWAY_YEARS, target.years.stop + GIVEAWAY_YEARS
    )
    for match in NUMBER.finditer(text):
        number = int(match.group())
        if number not in nearby:
            continue
        is_ambiguous = target.year <= SMALL_YEAR and number <= SMALL_YEAR
        before, after = text[: match.start()], text[match.end() :]
        if not is_ambiguous or is_used_as_year(number, before, after, target):
            return True
    return False


def strip_removable_years(text: str, target: Target) -> str:
    """Take out the years a sentence reads properly without."""

    def drop_if_nearby(match: re.Match[str]) -> str:
        is_giveaway = names_a_nearby_year(match.group(), target)
        return "" if is_giveaway else match.group()

    def drop_if_answer(match: re.Match[str]) -> str:
        return "" if int(match["year"]) in target.years else match.group()

    # A heading before the event: "1240 – Votia campaign begins".
    text = YEAR_HEADING.sub(
        lambda match: "" if match["era"] else drop_if_nearby(match), text
    )
    text = re.sub(r"^[\s–—:-]+", "", text)
    # An aside: "becomes king of Pamplona (until 1035)".
    text = re.sub(r" ?\([^()]*\)", drop_if_nearby, text)
    # An opening date: "In 408 BC, the three city-states of Rhodes unite".
    text = re.sub(rf"^In (?:the year )?{YEAR},\s*", drop_if_nearby, text)
    # An event's name: "June 6 – 2012 Middle East coronavirus outbreak". Only the
    # answer's own year goes, because "200 Romans" near it is more likely a head count.
    text = re.sub(
        rf"(?:^|(?<=[–—:] ))(?P<year>\d{{1,4}}) (?!{ERA}\b)(?=[^\W\d_a-z])",
        drop_if_answer,
        text,
    )
    # The end of a full date: "less than a year later, on February 2, 1428."
    text = re.sub(
        rf"(?<=\d),? {YEAR}(?=[.,;]|$)",
        lambda match: (
            drop_if_nearby(match)
            if re.search(rf"{MONTH} \d{{1,2}}$", text[: match.start()])
            else match.group()
        ),
        text,
    )
    # The end of a clause: "struck Freising in 788."
    return re.sub(
        rf" in {YEAR}(?=[.;]|, (?!\d)|$)",
        lambda match: (
            match.group()
            if NEEDS_YEAR.search(text[: match.start()])
            else drop_if_nearby(match)
        ),
        text,
    )


def event_text(entry: str) -> str:
    """Reduce a scraped list item to the event it describes, on one line.

    A date with several events is scraped as one item, with the date on the first line
    and an event on each of the others.
    """
    lines = [line.strip() for line in entry.split("\n") if line.strip()]
    if not lines:
        return ""
    if len(lines) > 1 and BARE_DATE.fullmatch(lines[0]):
        return f"{lines[0]} – {lines[1].lstrip('–— ')}"
    return lines[0]


def make_clue(entry: str, target: Target) -> str | None:
    """Turn a scraped entry into a clue, or None if it can't be used.

    Args:
        entry: The entry's full text, as scraped.
        target: The puzzle the clue is for.

    Returns:
        One sentence that reads properly and doesn't name a year near the answer.
    """
    text = " ".join(event_text(entry).split()).rstrip("< ")
    text = re.sub(r" ?\[(?:\d+|edit|[a-z]{2})\]", "", text)
    # Two events run together: "asked to retire.Mass killings begin".
    text = re.sub(r"(?<=[a-z]\.)(?=[A-Z][a-z])", " ", text)
    text = re.sub(rf"(?<=\d),(?= {ERA}\b)", "", text)
    text = re.sub(r" ?\(approximate date\)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^(?:c\.|ca\.|circa)\s*", "", text, flags=re.IGNORECASE)
    # A name with a year of birth or death is an entry about a person, not an event.
    if re.search(r"\((?:b|d)\. [^)]*\)\W*$", text):
        return None

    text = strip_removable_years(first_sentence(text), target).strip()
    text = re.sub(r" (?=[,.;](?: |$))", "", text)
    text = text.replace("– –", "–")
    text = re.sub(r"(?:,|(?<!\.)\.)\.$", ".", text)
    if (
        names_a_nearby_year(text, target)
        or CENTURY.search(text)
        or NUMBER_WITH_ERA.search(text)
    ):
        return None
    if (
        not is_long_enough(text)
        or text.endswith(":")
        or text.count("(") != text.count(")")
    ):
        return None

    text = text[0].upper() + text[1:]
    return text if re.search(r"[.!?][\"”’')]*$", text) else f"{text.rstrip(',; –—')}."


def unique_clues(clues: Iterable[str | None]) -> list[str]:
    """Drop the empty and repeated clues.

    An event scraped both with and without its date counts once, as the dated clue.
    """
    by_event: dict[str, str] = {}
    for clue in clues:
        if not clue:
            continue
        event = DATE_PREFIX.sub("", clue)
        if event not in by_event or clue != event:
            by_event[event] = clue
    return list(by_event.values())


def pick_clues(target: Target, available: list[str], current: list[str]) -> list[str]:
    """Choose a puzzle's clues, keeping each current one that is still available.

    The rest are drawn at random, seeded by the puzzle so that every run agrees.
    """
    rng = random.Random(str(target))
    spare = [clue for clue in available if clue not in current]
    rng.shuffle(spare)
    picked: list[str] = []
    for clue in current[:MAX_CLUES]:
        if clue in available:
            picked.append(clue)
        elif spare:
            picked.append(spare.pop())
    while spare and len(picked) < MAX_CLUES:
        picked.append(spare.pop())
    return picked


def read_entries(db_path: Path) -> dict[Target, list[str]]:
    """Read the scraped entries for each puzzle, in the order they were scraped.

    A decade or century page is stored once for every year it covers, so only the
    first of those years is read.
    """
    connection = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT year, era, timeframe_type, event FROM events"
            " ORDER BY year, era, timeframe_type, id"
        ).fetchall()
    finally:
        connection.close()

    entries: dict[Target, list[str]] = {}
    first_years: dict[Target, int] = {}
    for year, era, timeframe, event in rows:
        span = SPAN_YEARS[timeframe]
        # The 1800s BC are 1800 to 1809, but the 19th century BC is 1801 to 1900.
        offset = 1 if timeframe == "century" else 0
        start = (year - offset) // span * span + offset
        target = Target(start, era, timeframe)
        if first_years.setdefault(target, year) == year:
            entries.setdefault(target, []).append(event)
    return entries


def build_challenges(
    entries: dict[Target, list[str]],
    fixes: dict[str, list[str]],
    current: list[Challenge],
    *,
    add_new: bool = False,
) -> list[Challenge]:
    """Build every puzzle, in the order of the current file.

    Args:
        entries: Scraped entries for each puzzle.
        fixes: Hand-written clues, keyed by ``str(target)``, for the puzzles whose
            entries can't supply enough.
        current: The puzzles already published.
        add_new: Also add puzzles that aren't in ``current``, shuffled, at the end.

    Raises:
        ExportError: If a published puzzle has fewer than ``MIN_CLUES`` clues.
    """
    current_clues = {Target(c["y"], c["e"], c["t"]): c["f"] for c in current}
    new_targets = [t for t in entries if t not in current_clues] if add_new else []
    random.Random(len(current)).shuffle(new_targets)

    challenges: list[Challenge] = []
    too_few: list[str] = []
    for target in [*current_clues, *new_targets]:
        clues = [make_clue(entry, target) for entry in entries.get(target, [])]
        # The fixes are used as written, so a harmless number near the answer is fine.
        available = unique_clues([*fixes.get(str(target), []), *clues])
        picked = pick_clues(target, available, current_clues.get(target, []))
        if len(picked) >= MIN_CLUES:
            challenges.append(
                {"y": target.year, "e": target.era, "t": target.timeframe, "f": picked}
            )
        elif target in current_clues:
            too_few.append(f"{target} ({len(picked)})")
    if too_few:
        raise ExportError(
            f"Fewer than {MIN_CLUES} clues; add some to {FIXES_PATH.name}: "
            + ", ".join(too_few)
        )
    return challenges


def main() -> None:
    """Rewrite challenges.json and print what changed."""
    parser = argparse.ArgumentParser(description="Build challenges.json.")
    parser.add_argument(
        "--add-new",
        action="store_true",
        help="also add puzzles that aren't in the file yet, after the others",
    )
    args = parser.parse_args()

    current: list[Challenge] = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
    fixes: dict[str, list[str]] = json.loads(FIXES_PATH.read_text(encoding="utf-8"))
    challenges = build_challenges(
        read_entries(DB_PATH), fixes, current, add_new=args.add_new
    )
    OUTPUT_PATH.write_text(json.dumps(challenges, indent=2), encoding="utf-8")

    changed = sum(new != old for new, old in zip(challenges, current, strict=False))
    added = len(challenges) - len(current)
    print(f"{len(challenges)} puzzles: {changed} changed, {added} added.")


if __name__ == "__main__":
    main()
