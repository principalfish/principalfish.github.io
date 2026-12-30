"""Naming, slug and value-normalisation helpers for the election export."""

from __future__ import annotations

import re

from core.schema import Election, ElectionType, Map, Party, Vote

PARTY_NAME_TO_KEY = {
    "alba": "alba",
    "albaparty": "alba",
    "alliance": "alliance",
    "conservative": "conservative",
    "democraticunionistparty": "dup",
    "green": "green",
    "labour": "labour",
    "liberaldemocrats": "libdems",
    "plaidcymru": "plaidcymru",
    "reformuk": "reform",
    "scottishgreens": "scottishgreens",
    "scottishgreensscottishgreens": "scottishgreens",
    "sdlp": "sdlp",
    "sinnfein": "sinnfein",
    "scottishnationalparty": "snp",
    "ulsterunionistparty": "uu",
    "healthconcern": "healthconcern",
    "referendumparty": "referendum",
    "respect": "respect",
    "ukindependenceparty": "ukip",
    "ukip": "ukip",
    "ukunionistparty": "ukunionist",
    "ulsterpopularunionistparty": "ulsterpopularunionist",
    "democratic": "democrat",
    "republican": "republican",
    "independent": "independent",
    "libertarian": "libertarian",
    "usgreen": "usgreen",
    "other": "other",
    "others": "others",
}

# Westminster map name (as ``normalize_token`` gives it) -> its boundary file.
WESTMINSTER_MAP_TEMPLATES = {
    "ukconstituencies1992": "constituencies-1992.json",
    "ukconstituencies1997": "constituencies-1997.json",
    "ukconstituencies2005": "constituencies-2005.json",
    "ukconstituenciespre2019": "650map.json",
    "ukconstituenciespost2022": "650map_new.json",
    "uk2024constituencies": "650map_new.json",
}


def normalize_token(value: str) -> str:
    """Strip all non-alphanumeric characters and lowercase the result.

    Args:
        value: Arbitrary string to normalise.

    Returns:
        Lowercased string containing only ASCII letters and digits.
    """
    return re.sub(r"[^a-z0-9]", "", value.lower())


def slugify(value: str) -> str:
    """Convert a string to a URL-safe slug using hyphens as separators.

    Args:
        value: Arbitrary string to slugify.

    Returns:
        Lowercased hyphen-separated slug. Falls back to ``"election"`` if the
        input contains no alphanumeric characters.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "election"


def legacy_party_key_for_vote(vote: Vote, election_year: int | None = None) -> str:
    """Resolve the legacy party key string for a vote row.

    Checks ``vote.party.short_name`` first, then falls back to
    ``vote.party.name``.  Handles the Reform UK / UKIP split: the same party
    is keyed as ``"reform"`` for 2024+ elections and ``"ukip"`` for earlier
    ones.

    Args:
        vote: Vote ORM row, with ``party`` relationship eagerly loaded.
        election_year: Four-digit year of the parent election, used to
            distinguish Reform UK from UKIP.  Pass ``None`` when unknown.

    Returns:
        Normalised party key string (e.g. ``"labour"``, ``"reform"``).
        Falls back to the normalised party name if no mapping is found.
        Returns ``"others"`` when ``vote.party`` is ``None``.
    """
    if vote.party is None:
        return "others"

    short_name = (vote.party.short_name or "").strip()
    if short_name:
        normalized_short = normalize_token(short_name)
        if normalized_short == "reformuk":
            return (
                "reform"
                if (election_year is not None and election_year >= 2024)
                else "ukip"
            )
        if normalized_short in PARTY_NAME_TO_KEY:
            return PARTY_NAME_TO_KEY[normalized_short]

    normalized_name = normalize_token(vote.party.name)
    if normalized_name == "reformuk":
        return (
            "reform"
            if (election_year is not None and election_year >= 2024)
            else "ukip"
        )
    return PARTY_NAME_TO_KEY.get(normalized_name, normalized_name)


def normalize_region_name(value: str | None) -> str:
    """Convert a region display name to a compact lowercase key.

    Slugifies the value and removes all hyphens, producing a single lowercase
    word suitable for use as a dict key (e.g. ``"East Midlands"`` →
    ``"eastmidlands"``).

    Args:
        value: Raw region name string, or ``None``.

    Returns:
        Compact lowercase key string.  Returns ``"unknown"`` when ``value``
        is ``None`` or empty.
    """
    if not value:
        return "unknown"
    return slugify(value).replace("-", "")


def normalize_vote_total_value(value: float) -> int | float:
    """Round a vote total and collapse whole numbers to ``int``.

    Rounds to two decimal places; if the result is a whole number it is
    returned as ``int`` to keep JSON output compact.

    Args:
        value: Raw vote total (may be a float from the DB or a calculation).

    Returns:
        ``int`` when the rounded value has no fractional part, otherwise a
        ``float`` rounded to two decimal places.
    """
    rounded = round(float(value), 2)
    if rounded == int(rounded):
        return int(rounded)
    return rounded


def choose_map_template_filename(map_row: Map) -> str:
    """Return the map template filename for a Westminster map row.

    Looks the map's name up in :data:`WESTMINSTER_MAP_TEMPLATES`, ignoring case,
    spaces and punctuation (``"pre 2019"`` and ``"pre-2019"`` are the same map).

    Args:
        map_row: Map ORM row whose ``name`` is looked up.

    Returns:
        Filename string (without directory prefix) of the template to use.

    Raises:
        ValueError: If the name is not a known Westminster map. Guessing would
            publish the election on another map's shapes.
    """
    template = WESTMINSTER_MAP_TEMPLATES.get(normalize_token(map_row.name))
    if template is None:
        raise ValueError(
            f"No map template for Westminster map {map_row.name!r}; "
            "add it to WESTMINSTER_MAP_TEMPLATES in export/naming.py"
        )
    return template


def map_filename_for_map_id(map_id: int) -> str:
    """Return the TopoJSON output filename for the given map primary key.

    Args:
        map_id: Primary key of the Map row.

    Returns:
        Filename string of the form ``"map-{map_id}.topo.json"``.
    """
    return f"map-{map_id}.topo.json"


def is_folded_senate_special(election: Election) -> bool:
    """True for a Senate special stored as a child of that year's regular election.

    A special held the same day as the state's regular race is its own ``us_senate``
    election with ``parent_election_id`` set. The export folds it into the parent's
    payload as ``specials`` and gives it no result file or manifest entry of its own.
    A standalone special is an ordinary seat of the regular election, not a child.
    """
    return (
        election.type == ElectionType.us_senate
        and election.parent_election_id is not None
    )


def file_stem_for_election(election: Election) -> str:
    """Derive the output JSON filename stem for an election.

    Special cases:
    - ``model_uns`` elections → ``"prediction-simulation"``
    - ``us_{house,presidential,senate}_model`` elections → the type's fixed
      forecast stem (``"us-house-forecast"`` etc.).
    - US results elections → ``"us-{chamber}-{year}"``; a folded Senate special
      (see :func:`is_folded_senate_special`) → ``"us-senate-{year}-special"``, so
      it never shares its parent's stem.
    - UK general elections matching ``"{year} General Election"`` →
      ``"uk-general-{year}"``
    - All others → ``"{type}-{year}-{name}"`` slugified.

    Args:
        election: Election ORM row with ``type``, ``name``, and ``year``
            populated.

    Returns:
        Filename stem string (no extension) used to construct the results
        JSON path under ``electionmaps/data/results/``.
    """
    if election.type == ElectionType.model_uns:
        return "prediction-simulation"

    if election.type == ElectionType.us_house_model:
        return "us-house-forecast"

    if election.type == ElectionType.us_presidential_model:
        return "us-president-forecast"

    if election.type == ElectionType.us_senate_model:
        return "us-senate-forecast"

    if election.type == ElectionType.us_house:
        return f"us-house-{election.year}"

    if election.type == ElectionType.us_presidential:
        return f"us-president-{election.year}"

    if is_folded_senate_special(election):
        return f"us-senate-{election.year}-special"

    if election.type == ElectionType.us_senate:
        return f"us-senate-{election.year}"

    general_match = re.fullmatch(r"(\d{4})\s+General\s+Election", election.name)
    if election.type == ElectionType.uk_general and general_match:
        year = general_match.group(1)
        return f"uk-general-{year}"

    holyrood_match = re.fullmatch(
        r"(\d{4})\s+Scottish Parliament Election", election.name
    )
    if election.type == ElectionType.holyrood_general and holyrood_match:
        return f"holyrood-general-{holyrood_match.group(1)}"

    holyrood_boundaries_match = re.fullmatch(
        r"(\d{4})\s+Scottish Parliament Election \(\d{4} Boundaries\)", election.name
    )
    if election.type == ElectionType.holyrood_general and holyrood_boundaries_match:
        return (
            f"holyrood-general-{holyrood_boundaries_match.group(1)}-changed-boundaries"
        )

    return slugify(f"{election.type.value}-{election.year}-{election.name}")


def manifest_id_for_election(election: Election) -> str:
    """Derive the stable manifest ``id`` string for an election.

    Special cases:
    - ``model_uns`` elections → ``"current-prediction"``
    - ``us_{house,presidential,senate}_model`` elections → the type's fixed
      forecast anchor id (``"current-us-house"`` etc.).
    - US results elections → ``"{year}-us-{chamber}"``; a folded Senate special
      → ``"{year}-us-senate-special"``, so resolving an id over the Senate map's
      elections never picks the special in place of its parent.
    - UK general elections matching ``"{year} General Election"`` →
      ``"{year}-general"``
    - All others → ``"{year}-{name}"`` slugified.

    Args:
        election: Election ORM row with ``type``, ``name``, and ``year``
            populated.

    Returns:
        Stable string identifier used as the ``id`` field in
        ``map-modes.json``.
    """
    if election.type == ElectionType.model_uns:
        return "current-prediction"

    if election.type == ElectionType.us_house_model:
        return "current-us-house"

    if election.type == ElectionType.us_presidential_model:
        return "current-us-president"

    if election.type == ElectionType.us_senate_model:
        return "current-us-senate"

    if election.type == ElectionType.us_house:
        return f"{election.year}-us-house"

    if election.type == ElectionType.us_presidential:
        return f"{election.year}-us-president"

    if is_folded_senate_special(election):
        return f"{election.year}-us-senate-special"

    if election.type == ElectionType.us_senate:
        return f"{election.year}-us-senate"

    general_match = re.fullmatch(r"(\d{4})\s+General\s+Election", election.name)
    if election.type == ElectionType.uk_general and general_match:
        return f"{general_match.group(1)}-general"

    holyrood_match = re.fullmatch(
        r"(\d{4})\s+Scottish Parliament Election", election.name
    )
    if election.type == ElectionType.holyrood_general and holyrood_match:
        return f"{holyrood_match.group(1)}-holyrood"

    return slugify(f"{election.year}-{election.name}")


def manifest_name_for_election(election: Election) -> str:
    """Return the human-readable display name for an election in the manifest.

    Shortens the verbose DB names to the curated forms used in the front-end:

    - ``model_uns`` → ``"Current prediction"``
    - ``us_{house,presidential,senate}_model`` → ``"2026 Prediction"`` /
      ``"2028 Prediction"`` (the projected cycle)
    - ``uk_general`` ``"{year} General Election"`` → ``"{year} Election"``
    - ``holyrood_general`` ``"{year} Scottish Parliament Election"`` →
      ``"{year} Election"``
    - ``holyrood_general`` ``"{year} Scottish Parliament Election ({yyyy} Boundaries)"``
      → ``"{year} Election ({yyyy} boundaries)"``
    - anything else → the ``name`` field verbatim.

    Args:
        election: Election ORM row.

    Returns:
        The display name string used in ``map-modes.json``.
    """
    if election.type == ElectionType.model_uns:
        return "Current prediction"

    # US forecasts are labelled by the cycle they project (mirrors the shell's
    # nextElectionYear). Bump when the cycles roll.
    if election.type == ElectionType.us_house_model:
        return "2026 Prediction"

    if election.type == ElectionType.us_presidential_model:
        return "2028 Prediction"

    if election.type == ElectionType.us_senate_model:
        return "2026 Prediction"

    if election.type in (
        ElectionType.us_house,
        ElectionType.us_presidential,
        ElectionType.us_senate,
    ):
        return f"{election.year} Election"

    general_match = re.fullmatch(r"(\d{4})\s+General\s+Election", election.name)
    if election.type == ElectionType.uk_general and general_match:
        return f"{general_match.group(1)} Election"

    if election.type == ElectionType.holyrood_general:
        boundaries_match = re.fullmatch(
            r"(\d{4})\s+Scottish Parliament Election \((\d{4}) Boundaries\)",
            election.name,
        )
        if boundaries_match:
            return f"{boundaries_match.group(1)} Election ({boundaries_match.group(2)} boundaries)"

        holyrood_match = re.fullmatch(
            r"(\d{4})\s+Scottish Parliament Election", election.name
        )
        if holyrood_match:
            return f"{holyrood_match.group(1)} Election"

    return election.name


def party_key_for_party(party: Party) -> str:
    """Resolve the canonical party key string for a Party row.

    Checks ``party.short_name`` first (preferred), then falls back to
    ``party.name``.  Handles UKIP / Reform UK disambiguation (always maps
    to ``"ukip"`` or ``"reform"`` based on the normalised name, without
    year context).

    Args:
        party: Party ORM row with ``short_name`` and ``name`` populated.

    Returns:
        Canonical party key string (e.g. ``"labour"``, ``"reform"``).
        Falls back to the normalised party name when no explicit mapping
        exists.
    """
    short_name = (party.short_name or "").strip()
    if short_name:
        normalized_short = normalize_token(short_name)
        if normalized_short == "reformuk":
            return "reform"
        if normalized_short == "ukip":
            return "ukip"
        if normalized_short in PARTY_NAME_TO_KEY:
            return PARTY_NAME_TO_KEY[normalized_short]

    normalized_name = normalize_token(party.name)
    if normalized_name in {"ukip", "ukindependenceparty"}:
        return "ukip"
    if normalized_name == "reformuk":
        return "reform"
    return PARTY_NAME_TO_KEY.get(normalized_name, normalized_name)
