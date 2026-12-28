"""Read a Wikipedia ``<table>`` as a grid, with its merged cells resolved.

Wikipedia's polling tables merge cells (``rowspan`` / ``colspan``), so a row's
cells cannot be read by position: a cell merged down from an earlier row is
absent from the row's own markup, and every later figure in the row moves one
column to the left. :func:`expand_table_grid` repeats a merged cell's value at
every position it covers, so a column index means the same thing in every row.

What the columns mean is each importer's own job.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import Tag

from importers.polls.wikipedia_common import clean_text

# Upper bound on a single cell's rowspan/colspan, so hand-edited markup with an
# absurd span can't blow the grid up.
_MAX_SPAN = 64

# Upper bounds on a whole expanded grid. A real polling table is about a dozen
# columns wide and a few hundred rows long; a grid past either bound is markup
# that would cost memory and time to expand, and is never a poll table.
_MAX_GRID_WIDTH = 200
MAX_GRID_CELLS = 100_000

# A footnote marker in a cell's text: "[a]", "[1]", or "[ a ]" as the grid spaces it.
FOOTNOTE_RE = re.compile(r"\[[^\]]*\]")


@dataclass(frozen=True, slots=True)
class Cell:
    """One position in an expanded table grid.

    A cell that spans several rows or columns appears at every position it
    covers: the copies share ``text`` and ``tag`` with the original and carry
    ``is_spanned=True``. Positions no cell reaches (ragged rows, which the grid
    pads to a rectangle) carry ``tag=None``.

    Attributes:
        text: Cell text, whitespace-collapsed, with ``<br>`` rendered as a space.
        is_header: True for a ``<th>``.
        tag: The source ``<td>``/``<th>``, or None for a padding cell. Kept so
            later stages can read a candidate header's ``<a title>`` or a
            pollster cell's link.
        is_spanned: True where this position is covered by a cell declared in an
            earlier row or column.
    """

    text: str
    is_header: bool
    tag: Tag | None = None
    is_spanned: bool = False


_EMPTY_CELL = Cell(text="", is_header=False)


def attr_text(tag: Tag, name: str) -> str | None:
    """Read an attribute as a single string, or None when absent or empty."""
    value = tag.get(name)
    if isinstance(value, list):
        value = " ".join(value)
    return value or None


def _span_value(tag: Tag, name: str, *, zero: int) -> int:
    """Read a rowspan/colspan attribute, defaulting to 1 when it is unusable.

    ``rowspan="0"`` means "to the end of the section" in HTML, so callers pass
    the number of remaining rows as ``zero``. Either way the span is capped at
    :data:`_MAX_SPAN`.
    """
    raw = attr_text(tag, name)
    if raw is None:
        return 1
    try:
        value = int(raw.strip())
    except ValueError:
        return 1
    return min(zero if value <= 0 else value, _MAX_SPAN)


def own_rows(table: Tag) -> list[Tag]:
    """Return a table's ``<tr>`` elements, leaving out those of nested tables."""
    return [
        row
        for row in table.find_all("tr")
        if isinstance(row, Tag) and row.find_parent("table") is table
    ]


def width_limit(row_count: int, max_cells: int) -> int:
    """The widest a grid of ``row_count`` rows may grow within ``max_cells``."""
    return min(_MAX_GRID_WIDTH, max(0, max_cells) // max(1, row_count))


def expand_table_grid(
    table: Tag,
    *,
    max_cells: int = MAX_GRID_CELLS,
) -> list[list[Cell]]:
    """Expand a table into a rectangular grid, resolving rowspan and colspan.

    Reading cells by position is wrong on Wikipedia's polling tables: a pollster
    that asked both a likely-voter and a registered-voter question is written
    once with ``rowspan="2"``, so the second row's first physical cell is the
    sample size, not the pollster. (Michigan's Senate nominee table has 25 such
    cells.) Here a spanning cell's value is repeated into every row and column
    it covers, so ``grid[row][column]`` always means the same thing.

    Rows of nested tables are ignored, and short rows are padded with empty
    cells so every row has the same length.

    The grid is bounded: a table wider than :data:`_MAX_GRID_WIDTH` columns, or
    whose rows × width would pass ``max_cells``, is abandoned as soon as a cell
    crosses the bound, so hostile markup costs no more than a real table.
    Callers tell that apart from a table with no rows at all by
    :func:`own_rows` being non-empty.

    Args:
        table: The ``<table>`` element.
        max_cells: The most cells the grid may hold. Defaults to the per-table
            bound; a caller with a budget for the whole page passes less
            once that is running out.

    Returns:
        One list of :class:`Cell` per ``<tr>``, all of the same length, or an
        empty list when the table has no rows or is too large to expand.
    """
    rows = own_rows(table)
    placed: list[dict[int, Cell]] = [{} for _ in rows]
    max_width = width_limit(len(rows), max_cells)

    for row_index, row in enumerate(rows):
        column = 0
        for tag in row.find_all(["td", "th"], recursive=False):
            if not isinstance(tag, Tag):
                continue
            while column in placed[row_index]:
                column += 1
            row_span = _span_value(tag, "rowspan", zero=len(rows) - row_index)
            col_span = _span_value(tag, "colspan", zero=1)
            if column + col_span > max_width:
                return []
            text = clean_text(tag.get_text(" ", strip=True))
            is_header = tag.name == "th"
            for row_offset in range(row_span):
                target_row = row_index + row_offset
                if target_row >= len(rows):
                    break
                for col_offset in range(col_span):
                    placed[target_row][column + col_offset] = Cell(
                        text=text,
                        is_header=is_header,
                        tag=tag,
                        is_spanned=row_offset > 0 or col_offset > 0,
                    )
            column += col_span

    width = max((max(cells) + 1 for cells in placed if cells), default=0)
    return [
        [cells.get(index, _EMPTY_CELL) for index in range(width)] for cells in placed
    ]
