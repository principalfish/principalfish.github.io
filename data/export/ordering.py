"""Election manifest positioning rules, independent of payload and file handling."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

# US chambers whose result elections are listed newest first by rule, not by curated
# order. The value is the id of a snapshot entry pinned directly after the newest
# result (the Senate's "Current Senate"), or None when the chamber has none.
# us_presidential is not listed: its order stays curated.
NEWEST_FIRST_PARLIAMENTS: dict[str, str | None] = {
    "us_house": None,
    "us_senate": "current-senate",
}

_LEADING_YEAR = re.compile(r"^(\d{4})(?!\d)")
_TRAILING_YEAR = re.compile(r"-(\d{4})$")


def _supplemental_insert_index(
    manifest_entries: list[dict[str, Any]],
    supplemental: dict[str, Any],
) -> int:
    """Prefer a before-anchor; append when the selected anchor is absent."""
    before_id = supplemental.get("insertBeforeId")
    if before_id is not None:
        return next(
            (
                index
                for index, entry in enumerate(manifest_entries)
                if entry.get("id") == before_id
            ),
            len(manifest_entries),
        )
    after_id = supplemental.get("insertAfterId")
    return next(
        (
            index + 1
            for index, entry in enumerate(manifest_entries)
            if entry.get("id") == after_id
        ),
        len(manifest_entries),
    )


def register_supplemental_entry(
    manifest_entries: list[dict[str, Any]],
    entry: dict[str, Any],
    supplemental: dict[str, Any],
) -> None:
    """Replace an existing ID in place, or insert a new entry at its anchor.

    Unlike final supplemental repositioning, replacement preserves the current
    position so the initial comparison and default stages see the same order.
    """
    existing_index = next(
        (
            index
            for index, existing_entry in enumerate(manifest_entries)
            if existing_entry.get("id") == supplemental["id"]
        ),
        None,
    )
    if existing_index is not None:
        manifest_entries[existing_index] = entry
        return
    manifest_entries.insert(
        _supplemental_insert_index(manifest_entries, supplemental),
        entry,
    )


def insert_current_parliament_entry(
    manifest_entries: list[dict[str, Any]],
    entry: dict[str, Any],
) -> None:
    """Initially place Current Parliament after prediction, or first if absent.

    Remembered manifest order can override this position in the final stage.
    """
    prediction_index = next(
        (
            index
            for index, existing_entry in enumerate(manifest_entries)
            if existing_entry.get("id") == "current-prediction"
        ),
        -1,
    )
    manifest_entries.insert(prediction_index + 1, entry)


def insert_preserved_entry(
    manifest_entries: list[dict[str, Any]],
    entry: dict[str, Any],
) -> None:
    """Initially place restored models first, other restored entries by Holyrood.

    Non-Westminster-model entries go before the first Holyrood entry, or append
    if none exists. Eligibility and file references belong to the caller.
    """
    if entry.get("type") == "model_uns":
        insert_at = 0
    else:
        insert_at = next(
            (
                index
                for index, existing_entry in enumerate(manifest_entries)
                if existing_entry.get("parliament") == "holyrood"
            ),
            len(manifest_entries),
        )
    manifest_entries.insert(insert_at, entry)


def _anchor_comparison(entry: dict[str, Any]) -> str | None:
    """Return the comparison id that may place an entry, or ``None``."""
    if entry.get("comparisonTotalsOnly"):
        return None
    return entry.get("comparisonElectionId")


def reorder_manifest_entries(
    entries: list[dict[str, Any]],
    existing_order: Sequence[str],
) -> list[dict[str, Any]]:
    """Reorder freshly-built manifest entries to match the curated manifest order.

    The export builds entries in DB/insertion order, which differs from the
    hand-curated order of the existing ``map-modes.json``.  To keep regen diffs
    minimal and the UI election selector stable, entries already present in
    ``existing_order`` keep that order.  A new entry (not in the existing
    manifest, e.g. a freshly-added election) is slotted immediately after the
    existing entry that names it as its ``comparisonElectionId`` (its "newer"
    neighbour); failing that, immediately before the existing entry it itself
    compares against; otherwise appended at the end. A ``comparisonTotalsOnly`` pair is
    no anchor: its two elections are on different maps, and a year on a new map joins the
    end of the list.

    When ``existing_order`` is empty (no prior manifest), the built order is
    returned unchanged.

    Args:
        entries: Manifest entry dicts in their freshly-built order.
        existing_order: Election ids in the order of the existing manifest.

    Returns:
        A new list of the same entries reordered to follow ``existing_order``.
    """
    if not existing_order:
        return list(entries)

    existing_index = {eid: i for i, eid in enumerate(existing_order)}
    end = len(existing_order)

    # id -> id of the first entry that compares against it (its newer neighbour)
    compared_by: dict[str, str] = {}
    for entry in entries:
        comp = _anchor_comparison(entry)
        if comp:
            compared_by.setdefault(comp, entry["id"])

    def sort_key(item: tuple[int, dict[str, Any]]) -> tuple[float, int, int]:
        built_pos, entry = item
        eid = entry["id"]
        if eid in existing_index:
            return (existing_index[eid], 0, built_pos)
        anchor = compared_by.get(eid)
        if anchor in existing_index:
            # right after the existing entry that compares against this one
            return (existing_index[anchor], 1, built_pos)
        comp = _anchor_comparison(entry)
        if comp in existing_index:
            # right before the existing entry this one compares against
            return (existing_index[comp] - 1, 2, built_pos)
        return (end, 0, built_pos)

    return [entry for _, entry in sorted(enumerate(entries), key=sort_key)]


def float_model_entries_first(manifest_entries: list[dict[str, Any]]) -> None:
    """Move truthy-model entries before their parliament's first occurrence.

    The election selector lists a parliament's entries in manifest order, and the
    UI convention (established by Westminster's ``current-prediction`` and
    Holyrood's prediction entry) is that the live forecast leads, with the
    Predict / Poll-tracker links anchored right after it. ``reorder_manifest_entries``
    keeps whatever position an entry held in the previous manifest, so a forecast
    that first shipped at the bottom of its block would stay there forever — this
    pass pins forecasts to the front of their parliament's block regardless.

    Preserves the relative order of the forecasts themselves and all other
    entries without regrouping interleaved parliaments. In-place; a no-op
    when forecasts already lead (UK pages).

    Args:
        manifest_entries: Manifest election list to modify in-place.
    """
    models_by_parliament: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in manifest_entries:
        if entry.get("model"):
            models_by_parliament[str(entry.get("parliament"))].append(entry)
    if not models_by_parliament:
        return

    first_index_by_parliament: dict[str, int] = {}
    for index, entry in enumerate(manifest_entries):
        first_index_by_parliament.setdefault(str(entry.get("parliament")), index)

    result: list[dict[str, Any]] = []
    emitted: set[int] = set()
    for index, entry in enumerate(manifest_entries):
        parliament = str(entry.get("parliament"))
        if first_index_by_parliament.get(parliament) == index:
            for model_entry in models_by_parliament.get(parliament, []):
                result.append(model_entry)
                emitted.add(id(model_entry))
        if id(entry) not in emitted:
            result.append(entry)
    manifest_entries[:] = result


def _id_year(entry: dict[str, Any]) -> int:
    """Return the four-digit year an entry id starts with, or -1 when it has none."""
    match = _LEADING_YEAR.match(str(entry.get("id", "")))
    return int(match.group(1)) if match else -1


def sort_us_chamber_entries(manifest_entries: list[dict[str, Any]]) -> None:
    """List each US chamber's result elections newest first, in place.

    For every parliament in :data:`NEWEST_FIRST_PARLIAMENTS`: the newest result
    election first, then the chamber's pinned snapshot entry (Senate:
    ``current-senate``), then the older results newest first. Newness is the
    four-digit year an election id starts with (``2024-us-house``), so a newly
    imported year (a future 2028 result, or an older 2016 one) lands in place
    with no curation. Ids with no leading year sort last, and ties keep their
    previous relative order.

    Forecast (``model``) entries and other parliaments are left untouched: only
    the slots the sorted entries already occupy are refilled, so interleaved
    parliaments are not regrouped. The Predict / Poll tracker links are not
    manifest entries; the front end places them after the newest result (and
    after the pinned snapshot that follows it).

    Args:
        manifest_entries: Manifest election list to modify in-place.
    """
    for parliament, pinned_id in NEWEST_FIRST_PARLIAMENTS.items():
        slots = [
            index
            for index, entry in enumerate(manifest_entries)
            if entry.get("parliament") == parliament and not entry.get("model")
        ]
        pinned = [
            manifest_entries[i]
            for i in slots
            if pinned_id is not None and manifest_entries[i].get("id") == pinned_id
        ]
        pinned_ids = {id(entry) for entry in pinned}
        results = [
            manifest_entries[i]
            for i in slots
            if id(manifest_entries[i]) not in pinned_ids
        ]
        results.sort(key=_id_year, reverse=True)  # stable: ties keep their order
        ordered = [*results[:1], *pinned, *results[1:]]
        for index, entry in zip(slots, ordered):
            manifest_entries[index] = entry


def sort_westminster_entries(manifest_entries: list[dict[str, Any]]) -> None:
    """List Westminster's dated elections and referendums newest first, in place.

    The year is the one an id starts with (``2017-general``) or ends with
    (``eu-referendum-2016``), so a newly imported older election and a referendum kept
    from the previous manifest both land in place. Two entries of one year keep their
    relative order.

    Forecasts, entries with no year in their id (``current-parliament``) and other
    parliaments stay where they are: only the slots the sorted entries already occupy
    are refilled.

    Args:
        manifest_entries: Manifest election list to modify in-place.
    """
    dated: list[tuple[int, dict[str, Any]]] = []
    slots: list[int] = []
    for index, entry in enumerate(manifest_entries):
        if entry.get("parliament") != "westminster" or entry.get("model"):
            continue
        entry_id = str(entry.get("id", ""))
        match = _LEADING_YEAR.match(entry_id) or _TRAILING_YEAR.search(entry_id)
        if match:
            dated.append((int(match.group(1)), entry))
            slots.append(index)
    # Stable: elections of one year keep their order.
    dated.sort(key=lambda item: item[0], reverse=True)
    for index, (_year, entry) in zip(slots, dated):
        manifest_entries[index] = entry


def reposition_supplemental_entries(
    manifest_entries: list[dict[str, Any]],
    supplemental_entries: Sequence[dict[str, Any]],
    *,
    parliaments: set[str] | None = None,
) -> None:
    """Re-apply each supplemental's before/after anchor position in-place.

    ``reorder_manifest_entries`` sorts entries by the previous manifest's order,
    which can override the position ``apply_supplemental_legacy_elections`` gave
    a supplemental (e.g. a newly-promoted "Current Senate" that should lead its
    parliament). Running this after the reorder restores the configured
    ``insertBeforeId`` / ``insertAfterId`` position. Idempotent. A chamber's pinned
    snapshot (see :data:`NEWEST_FIRST_PARLIAMENTS`) has no anchor in its descriptor:
    the newest-first sort places it.

    Args:
        manifest_entries: Manifest election list to reorder in-place.
        supplemental_entries: Supplemental descriptors containing placement anchors.
        parliaments: Restrict placement to these parliaments, or include all.
    """
    by_id = {entry.get("id"): entry for entry in manifest_entries}
    for supplemental in supplemental_entries:
        if (
            parliaments is not None
            and supplemental.get("parliament", "westminster") not in parliaments
        ):
            continue
        before_id = supplemental.get("insertBeforeId")
        after_id = supplemental.get("insertAfterId")
        entry = by_id.get(supplemental["id"])
        if entry is None or (before_id is None and after_id is None):
            continue
        manifest_entries.remove(entry)
        manifest_entries.insert(
            _supplemental_insert_index(manifest_entries, supplemental),
            entry,
        )


def finalize_manifest_order(
    entries: list[dict[str, Any]],
    existing_order: Sequence[str],
    supplemental_entries: Sequence[dict[str, Any]],
    *,
    parliaments: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Return the final manifest order for one page's entries.

    Applies, in sequence: remembered positions, the Westminster newest-first sort,
    supplemental anchors, the US chamber newest-first sort, then forecasts first.
    Westminster is sorted before the anchors so that a re-cast result
    (``2019-general-changed-boundaries``) always ends up at its anchor, not at a place
    among elections of its year that the next export would change. Idempotent.

    The supplied list is unchanged; the returned list contains the same entry
    dictionaries. Comparison assignment and default selection remain independent
    export stages.
    """
    ordered_entries = reorder_manifest_entries(entries, existing_order)
    sort_westminster_entries(ordered_entries)
    reposition_supplemental_entries(
        ordered_entries,
        supplemental_entries,
        parliaments=parliaments,
    )
    sort_us_chamber_entries(ordered_entries)
    float_model_entries_first(ordered_entries)
    return ordered_entries
