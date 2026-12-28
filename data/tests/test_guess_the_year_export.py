"""The clue export for the guess-the-year game (guesstheyear/export.py)."""

import importlib.util
import json
import re
import sqlite3
import sys
from itertools import pairwise
from pathlib import Path
from types import ModuleType

import pytest

GAME_DIR = Path(__file__).resolve().parents[2] / "guesstheyear"


def _load_export() -> ModuleType:
    """Load the script by path: guesstheyear/ isn't on the import path."""
    spec = importlib.util.spec_from_file_location(
        "guess_the_year_export", GAME_DIR / "export.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


export = _load_export()
Target = export.Target


@pytest.mark.parametrize(
    ("year", "era", "entry", "clue"),
    [
        pytest.param(
            788,
            "AD",
            "The earliest recorded tornado in Europe struck Freising in 788.",
            "The earliest recorded tornado in Europe struck Freising.",
            id="year ending a clause",
        ),
        pytest.param(
            1004,
            "AD",
            "Sancho III becomes king of Pamplona, Aragon and Castille (until 1035).",
            "Sancho III becomes king of Pamplona, Aragon and Castille.",
            id="year in an aside",
        ),
        pytest.param(
            408,
            "BC",
            "In 408 BC, the three city-states of the island of Rhodes unite.",
            "The three city-states of the island of Rhodes unite.",
            id="opening date",
        ),
        pytest.param(
            1427,
            "AD",
            "The first tremors are felt of an earthquake that comes on February 2, 1428.",
            "The first tremors are felt of an earthquake that comes on February 2.",
            id="full date",
        ),
        pytest.param(
            2012,
            "AD",
            "June 6 – 2012 Middle East coronavirus outbreak first identified.",
            "June 6 – Middle East coronavirus outbreak first identified.",
            id="year in an event's name",
        ),
        pytest.param(
            650,
            "BC",
            "c. 657 BC—Cypselus becomes the first tyrant of Corinth.",
            "Cypselus becomes the first tyrant of Corinth.",
            id="heading",
        ),
        pytest.param(
            530,
            "AD",
            "12,000 Kutrigurs appear on the banks of the Danube.",
            "12,000 Kutrigurs appear on the banks of the Danube.",
            id="count at the start",
        ),
        pytest.param(
            1065,
            "AD",
            "9-year-old Henry is crowned as the new King of the Germans.",
            "9-year-old Henry is crowned as the new King of the Germans.",
            id="age at the start",
        ),
        pytest.param(
            1793,
            "AD",
            "Louis asks the last of his ministers to retire.Mass killings begin.",
            "Louis asks the last of his ministers to retire.",
            id="two events run together",
        ),
        pytest.param(
            77,
            "BC",
            "Lepidus, with some 21,000 troops, manages to escape to Sardinia.",
            "Lepidus, with some 21,000 troops, manages to escape to Sardinia.",
            id="thousands kept near year 1",
        ),
        pytest.param(
            57,
            "AD",
            "March 29 – Guang Wu dies after a 32-year reign and is succeeded by his son.",
            "March 29 – Guang Wu dies after a 32-year reign and is succeeded by his son.",
            id="day and length of reign kept near year 1",
        ),
        pytest.param(
            1997,
            "AD",
            "The DVD-by-mail rental service Netflix, Inc. is founded. It grows.",
            "The DVD-by-mail rental service Netflix, Inc. is founded.",
            id="first sentence, past an abbreviation",
        ),
        pytest.param(
            788,
            "AD",
            "The great abbey church dedicated to St. Gall is consecrated.",
            "The great abbey church dedicated to St. Gall is consecrated.",
            id="abbreviation before a name",
        ),
        pytest.param(
            788,
            "AD",
            "1200 BC – The city of Troy is destroyed by invaders.",
            "The city of Troy is destroyed by invaders.",
            id="heading with an era, far from the answer",
        ),
        pytest.param(
            546,
            "AD",
            "Pope Vigilius arrives to meet with Emperor Justinian I. He stays for years.",
            "Pope Vigilius arrives to meet with Emperor Justinian I.",
            id="a king's number ends the sentence",
        ),
        pytest.param(
            1913,
            "AD",
            "July 10\nRomania declares war on Bulgaria.\nDeath Valley hits 134 °F.",
            "July 10 – Romania declares war on Bulgaria.",
            id="date with several events",
        ),
        pytest.param(
            89,
            "AD",
            "Aquincum (old Budapest, Óbuda) is founded (approximate date)",
            "Aquincum (old Budapest, Óbuda) is founded.",
            id="approximate date and missing full stop",
        ),
    ],
)
def test_make_clue_reads_properly(year: int, era: str, entry: str, clue: str) -> None:
    timeframe = "decade" if year == 650 else "year"
    assert export.make_clue(entry, Target(year, era, timeframe)) == clue


@pytest.mark.parametrize(
    ("year", "entry"),
    [
        (1793, "The yellow fever epidemic of 1793 hits Philadelphia; 5,000 die."),
        (1620, "Mian Shahul Mouhammed Kalhoro begins his reign and rules until 1657."),
        (1849, "The German revolutions of 1848–49 end in failure for the Assembly."),
        (58, "Agrippina the Younger conspires with senators in late 58 to rebel."),
        (58, "Agrippina the Younger conspires with senators in late 56 to rebel."),
        (141, "The 141 Lycia earthquake affects most of the Roman provinces of Lycia."),
        (
            130,
            "The temple is thought to have been finished in Rome by March 138 or so.",
        ),
        (1837, "A cup of the 19th century is acquired for a collection in Berlin."),
        (529, "The Academy, founded at Athens by Plato in 387 BC, closes its doors."),
        (1905, "Lionel Trilling, American literary critic and teacher (d. 1975)"),
        (257, "The Qin siege of Handan, the capital of the State of Zhao:"),
        (2019, "2019–20 Hong Kong protests draw very large crowds to the streets."),
        (788, "A treaty finally settles the unrest that had begun in 788."),
        (788, "The king leads the army in a campaign that will end in 790."),
        (1680, "The duchy is divided among the sons of Ernest, who had died in 1675."),
        (160, "Liu Bei is born to a family that governed the area in the 140s."),
        (412, "The old town of Aquae (now Baden is founded by settlers."),
        (412, "Clazomenae revolts."),
        (412, ""),
    ],
)
def test_make_clue_passes_over(year: int, entry: str) -> None:
    assert export.make_clue(entry, Target(year, "AD", "year")) is None


def test_make_clue_checks_the_whole_century() -> None:
    entry = "A great fire of 1290 destroys much of the old city."
    assert export.make_clue(entry, Target(1101, "AD", "century")) is None
    assert export.make_clue(entry, Target(1100, "AD", "year")) is not None


def test_unique_clues_counts_a_dated_repeat_once() -> None:
    clues = ["Ankara replaces Istanbul.", None, "May 1 – Ankara replaces Istanbul."]
    assert export.unique_clues([*clues, "Another."]) == [clues[2], "Another."]

    counted = ["August 26 – 60–100 are killed.", "60–100 are killed."]
    assert export.unique_clues(counted) == counted[:1]


def test_pick_clues_keeps_valid_clues_in_place() -> None:
    target = Target(1000, "AD", "year")
    available = ["a", "b", "c", "d", "e", "f", "g"]
    picked = export.pick_clues(target, available, ["c", "gone", "a"])
    assert picked[0] == "c"
    assert picked[2] == "a"
    assert len(set(picked)) == export.MAX_CLUES
    assert set(picked) <= set(available)
    assert export.pick_clues(target, available, picked) == picked


def _entries(name: str, count: int = 3) -> list[str]:
    return [f"{name} wins battle number {word}." for word in "abcde"[:count]]


def test_build_challenges_keeps_the_order_and_adds_only_when_asked() -> None:
    later, earlier = Target(1100, "AD", "year"), Target(900, "AD", "year")
    new, thin = Target(1200, "AD", "year"), Target(1300, "AD", "year")
    entries = {
        earlier: _entries("Alfred the Great"),
        later: _entries("Henry the First"),
        new: _entries("John of England"),
        thin: _entries("Edward the First", 2),
    }
    current = [
        {"y": t.year, "e": t.era, "t": t.timeframe, "f": []} for t in (later, earlier)
    ]
    built = export.build_challenges(entries, {}, current)
    assert [c["y"] for c in built] == [1100, 900]
    assert sorted(built[0]["f"]) == entries[later]

    extended = export.build_challenges(entries, {}, current, add_new=True)
    assert [c["y"] for c in extended] == [1100, 900, 1200]


def test_build_challenges_shuffles_the_puzzles_it_adds() -> None:
    names = _entries("Alfred the Great")
    entries = {Target(y, "AD", "year"): names for y in range(900, 930)}
    built = export.build_challenges(entries, {}, [], add_new=True)
    years = [c["y"] for c in built]
    assert sorted(years) == list(range(900, 930))
    assert years != sorted(years)
    assert export.build_challenges(entries, {}, [], add_new=True) == built


def test_build_challenges_needs_three_clues_or_a_fix() -> None:
    target = Target(87, "AD", "year")
    entries = {target: _entries("Domitian the Emperor", 2)}
    current = [{"y": 87, "e": "AD", "t": "year", "f": []}]
    with pytest.raises(export.ExportError, match=r"87 AD year \(2\)"):
        export.build_challenges(entries, {}, current)

    fixes = {"87 AD year": ["Written by hand."]}
    built = export.build_challenges(entries, fixes, current)
    assert "Written by hand." in built[0]["f"]


def test_read_entries_reads_a_shared_page_once(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    connection = sqlite3.connect(db_path)
    connection.execute(
        "CREATE TABLE events (id INTEGER PRIMARY KEY, year INTEGER, era TEXT,"
        " timeframe_type TEXT, event TEXT)"
    )
    connection.executemany(
        "INSERT INTO events (year, era, timeframe_type, event) VALUES (?, ?, ?, ?)",
        [
            (5, "AD", "year", "x"),
            (5, "BC", "year", "y"),
            (5, "AD", "year", "z"),
            (820, "BC", "decade", "820s"),
            (829, "BC", "decade", "820s"),
            (1790, "BC", "century", "18th"),
            (1800, "BC", "century", "18th"),
            (1801, "BC", "century", "19th"),
            (1900, "BC", "century", "19th"),
        ],
    )
    connection.commit()
    connection.close()
    assert export.read_entries(db_path) == {
        Target(5, "AD", "year"): ["x", "z"],
        Target(5, "BC", "year"): ["y"],
        Target(820, "BC", "decade"): ["820s"],
        Target(1701, "BC", "century"): ["18th"],
        Target(1801, "BC", "century"): ["19th"],
    }


def test_main_rewrites_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    target = Target(87, "AD", "year")
    output, fixes = tmp_path / "challenges.json", tmp_path / "fixes.json"
    output.write_text('[{"y": 87, "e": "AD", "t": "year", "f": ["Old."]}]')
    fixes.write_text("{}")
    monkeypatch.setattr(export, "OUTPUT_PATH", output)
    monkeypatch.setattr(export, "FIXES_PATH", fixes)
    monkeypatch.setattr(
        export, "read_entries", lambda _: {target: _entries("Domitian")}
    )
    monkeypatch.setattr(sys, "argv", ["export.py"])
    export.main()
    assert sorted(json.loads(output.read_text())[0]["f"]) == _entries("Domitian")
    assert "1 changed, 0 added" in capsys.readouterr().out


@pytest.mark.parametrize("part", range(4))
def test_published_puzzles_are_what_an_export_gives(part: int) -> None:
    """Catches a rule or fix changed without re-running the export.

    Split in four so that the parallel run shares out the slowest test here.
    """
    current = json.loads(export.OUTPUT_PATH.read_text(encoding="utf-8"))[part::4]
    fixes = json.loads(export.FIXES_PATH.read_text(encoding="utf-8"))
    entries = export.read_entries(export.DB_PATH)
    assert export.build_challenges(entries, fixes, current) == current


def test_fixes_are_for_published_puzzles_and_do_not_name_the_answer() -> None:
    current = json.loads(export.OUTPUT_PATH.read_text(encoding="utf-8"))
    targets = {str(t): t for t in (Target(c["y"], c["e"], c["t"]) for c in current)}
    fixes = json.loads(export.FIXES_PATH.read_text(encoding="utf-8"))
    for key, clues in fixes.items():
        years = {str(year) for year in targets[key].years}
        for clue in clues:
            assert not years & set(re.findall(r"\d+", clue)), clue
            assert not export.CENTURY.search(clue), clue
            assert not export.NUMBER_WITH_ERA.search(clue), clue


def test_published_puzzles_each_have_their_own_answer() -> None:
    current = json.loads(export.OUTPUT_PATH.read_text(encoding="utf-8"))
    targets = [Target(c["y"], c["e"], c["t"]) for c in current]
    assert len(set(targets)) == len(targets)
    for target in targets:
        if target.timeframe != "year":
            first = 1 if target.timeframe == "century" else 0
            assert target.year % export.SPAN_YEARS[target.timeframe] == first


def test_published_order_does_not_clump() -> None:
    """The game plays the file in order, so it must not be sorted by year.

    In a random order about 7% of neighbours are within a century of each other.
    """
    current = json.loads(export.OUTPUT_PATH.read_text(encoding="utf-8"))
    years = [c["y"] if c["e"] == "AD" else -c["y"] for c in current]
    close = sum(abs(a - b) <= 100 for a, b in pairwise(years))
    assert close / len(years) < 0.09
