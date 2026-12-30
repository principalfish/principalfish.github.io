"""Tests for export.naming — party-key resolution, slugs, and election naming.

Pure functions; no DB needed.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.schema import Election, ElectionType, Map, Party, Vote
from export.naming import (
    choose_map_template_filename,
    file_stem_for_election,
    is_folded_senate_special,
    legacy_party_key_for_vote,
    manifest_id_for_election,
    manifest_name_for_election,
    normalize_region_name,
    normalize_token,
    normalize_vote_total_value,
    party_key_for_party,
    slugify,
)
from importers.results.westminster.import_general_elections import (
    MAP_GROUPS,
    PARTY_KEY_TO_NAME,
)
from importers.results.westminster.import_topojson import WESTMINSTER_MAPS
from importers.seed.import_parties import PARTY_DEFINITIONS, generate_short_name


class _FakeParty:
    """Minimal stand-in for a Party row (only the fields the helpers read)."""

    def __init__(self, name: str, short_name: str | None = None) -> None:
        self.name = name
        self.short_name = short_name


def _party(*args: Any, **kwargs: Any) -> Party:
    """Build the stand-in, typed as the real row the helpers are annotated to take."""
    return cast(Party, _FakeParty(*args, **kwargs))


class _FakeVote:
    """Minimal stand-in for a Vote row (only ``.party``)."""

    def __init__(self, party: Party | None) -> None:
        self.party = party


def _vote(*args: Any, **kwargs: Any) -> Vote:
    """Build the stand-in, typed as the real row the helpers are annotated to take."""
    return cast(Vote, _FakeVote(*args, **kwargs))


class _FakeElection:
    """Minimal stand-in for an Election row (type / name / year / parent)."""

    def __init__(
        self,
        name: str,
        type: ElectionType,
        year: int = 2024,
        parent_election_id: int | None = None,
    ) -> None:
        self.name = name
        self.type = type
        self.year = year
        self.parent_election_id = parent_election_id


def _election(*args: Any, **kwargs: Any) -> Election:
    """Build the stand-in, typed as the real row the helpers are annotated to take."""
    return cast(Election, _FakeElection(*args, **kwargs))


class TestLegacyPartyKeyForVote:
    """Resolves the legacy party key, with the Reform-UK / UKIP year split."""

    def test_no_party_is_others(self) -> None:
        assert legacy_party_key_for_vote(_vote(None)) == "others"

    def test_reform_short_name_2024_plus_is_reform(self) -> None:
        vote = _vote(_party("Reform UK", short_name="Reform UK"))
        assert legacy_party_key_for_vote(vote, election_year=2024) == "reform"

    def test_reform_short_name_pre_2024_is_ukip(self) -> None:
        vote = _vote(_party("Reform UK", short_name="Reform UK"))
        assert legacy_party_key_for_vote(vote, election_year=2019) == "ukip"

    def test_reform_unknown_year_is_ukip(self) -> None:
        vote = _vote(_party("Reform UK", short_name="Reform UK"))
        assert legacy_party_key_for_vote(vote, election_year=None) == "ukip"

    def test_reform_via_name_when_no_short_name(self) -> None:
        vote = _vote(_party("Reform UK"))
        assert legacy_party_key_for_vote(vote, election_year=2024) == "reform"

    def test_short_name_takes_precedence_and_is_mapped(self) -> None:
        # short_name normalises to a mapped key, so the name is never consulted.
        vote = _vote(_party("Scottish National Party", short_name="SNP"))
        assert legacy_party_key_for_vote(vote, election_year=2024) == "snp"

    def test_falls_back_to_name_mapping(self) -> None:
        vote = _vote(_party("Liberal Democrats"))
        assert legacy_party_key_for_vote(vote, election_year=2024) == "libdems"

    def test_unmapped_name_passes_through_normalised(self) -> None:
        vote = _vote(_party("Monster Raving Loony"))
        assert (
            legacy_party_key_for_vote(vote, election_year=2024) == "monsterravingloony"
        )


class TestPartyKeyForParty:
    """Canonical party key from a Party row (no year context)."""

    def test_reform_short_name(self) -> None:
        assert (
            party_key_for_party(_party("Reform UK", short_name="Reform UK")) == "reform"
        )

    def test_ukip_short_name(self) -> None:
        assert (
            party_key_for_party(_party("UK Independence Party", short_name="UKIP"))
            == "ukip"
        )

    def test_ukip_via_name(self) -> None:
        assert party_key_for_party(_party("UK Independence Party")) == "ukip"

    def test_reform_via_name(self) -> None:
        assert party_key_for_party(_party("Reform UK")) == "reform"

    def test_mapped_name(self) -> None:
        assert party_key_for_party(_party("Scottish National Party")) == "snp"

    def test_us_democratic_maps_to_democrat(self) -> None:
        assert (
            party_key_for_party(_party("Democratic", short_name="democratic"))
            == "democrat"
        )

    def test_us_democratic_via_name(self) -> None:
        assert party_key_for_party(_party("Democratic")) == "democrat"

    def test_us_republican(self) -> None:
        assert (
            party_key_for_party(_party("Republican", short_name="republican"))
            == "republican"
        )

    def test_us_green_maps_to_usgreen(self) -> None:
        assert (
            party_key_for_party(_party("US Green", short_name="usgreen")) == "usgreen"
        )

    def test_unmapped_name_passes_through(self) -> None:
        assert party_key_for_party(_party("Foo Bar")) == "foobar"


class TestImportedPartyKeys:
    """A key the election importer reads is the key the export writes."""

    @pytest.mark.parametrize("key", PARTY_KEY_TO_NAME)
    def test_round_trip(self, key: str) -> None:
        name = PARTY_KEY_TO_NAME[key]
        party = _party(name, generate_short_name(name))
        assert party_key_for_party(party) == key
        assert legacy_party_key_for_vote(_vote(party), election_year=2024) == key

    @pytest.mark.parametrize(
        "key",
        [
            "healthconcern",
            "referendum",
            "respect",
            "ukip",
            "ukunionist",
            "ulsterpopularunionist",
        ],
    )
    def test_round_trip_without_a_short_name(self, key: str) -> None:
        # The election importer adds a party that was never seeded by name alone.
        party = _party(PARTY_KEY_TO_NAME[key])
        assert party_key_for_party(party) == key
        assert legacy_party_key_for_vote(_vote(party), election_year=2024) == key

    def test_seeded_parties_have_distinct_keys(self) -> None:
        keys = [
            party_key_for_party(
                _party(party["name"], generate_short_name(party["name"]))
            )
            for party in PARTY_DEFINITIONS
        ]
        assert len(keys) == len(set(keys))
        assert {"alliance", "other", "others", "uu", "ukip"} <= set(keys)


class TestChooseMapTemplateFilename:
    """Each Westminster map name has its own boundary file."""

    @staticmethod
    def _choose(name: str) -> str:
        return choose_map_template_filename(cast(Map, SimpleNamespace(name=name)))

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("UK Constituencies pre 2019", "650map.json"),
            ("UK Constituencies pre-2019", "650map.json"),
            ("UK Constituencies post 2022", "650map_new.json"),
            ("uk constituencies POST 2022", "650map_new.json"),
            ("UK 2024 Constituencies", "650map_new.json"),
            ("UK Constituencies 1992", "constituencies-1992.json"),
            ("UK Constituencies 1997", "constituencies-1997.json"),
            ("UK Constituencies 2005", "constituencies-2005.json"),
        ],
    )
    def test_known_names(self, name: str, expected: str) -> None:
        assert self._choose(name) == expected

    @pytest.mark.parametrize("name", ["UK Constituencies 1974", "Westminster", ""])
    def test_unknown_name_raises(self, name: str) -> None:
        with pytest.raises(ValueError, match="No map template for Westminster map"):
            self._choose(name)

    def test_agrees_with_the_importers(self) -> None:
        for filename, name in WESTMINSTER_MAPS:
            assert self._choose(name) == filename
        for names, _label in MAP_GROUPS.values():
            assert len({self._choose(name) for name in names}) == 1


class TestSlugAndTokenHelpers:
    """slugify / normalize_token / normalize_region_name."""

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("2024 General Election", "2024-general-election"),
            ("  Hello  World  ", "hello-world"),
            ("!!!", "election"),
            ("", "election"),
        ],
    )
    def test_slugify(self, value: str, expected: str) -> None:
        assert slugify(value) == expected

    def test_normalize_token_strips_non_alnum(self) -> None:
        assert normalize_token("Reform UK!") == "reformuk"

    @pytest.mark.parametrize(
        "value, expected",
        [
            (None, "unknown"),
            ("", "unknown"),
            ("East Midlands", "eastmidlands"),
            ("South-West", "southwest"),
        ],
    )
    def test_normalize_region_name(self, value: str | None, expected: str) -> None:
        assert normalize_region_name(value) == expected


class TestNormalizeVoteTotalValue:
    """Whole numbers collapse to int; fractions round to two places."""

    def test_whole_number_returns_int(self) -> None:
        result = normalize_vote_total_value(100.0)
        assert result == 100
        assert isinstance(result, int)

    def test_rounds_to_whole_returns_int(self) -> None:
        result = normalize_vote_total_value(100.004)
        assert result == 100
        assert isinstance(result, int)

    def test_fractional_returns_rounded_float(self) -> None:
        result = normalize_vote_total_value(100.456)
        assert result == 100.46
        assert isinstance(result, float)


class TestFileStemForElection:
    """Output JSON filename stem per election type/name."""

    def test_model_uns_is_prediction_simulation(self) -> None:
        assert (
            file_stem_for_election(_election("anything", ElectionType.model_uns))
            == "prediction-simulation"
        )

    def test_uk_general(self) -> None:
        assert (
            file_stem_for_election(
                _election("2024 General Election", ElectionType.uk_general)
            )
            == "uk-general-2024"
        )

    def test_holyrood_general(self) -> None:
        election = _election(
            "2021 Scottish Parliament Election", ElectionType.holyrood_general
        )
        assert file_stem_for_election(election) == "holyrood-general-2021"

    def test_holyrood_general_changed_boundaries(self) -> None:
        election = _election(
            "2021 Scottish Parliament Election (2026 Boundaries)",
            ElectionType.holyrood_general,
        )
        assert (
            file_stem_for_election(election)
            == "holyrood-general-2021-changed-boundaries"
        )

    def test_us_house(self) -> None:
        election = _election("2024 US House Election", ElectionType.us_house, year=2024)
        assert file_stem_for_election(election) == "us-house-2024"

    def test_us_president(self) -> None:
        election = _election(
            "2024 US Presidential Election", ElectionType.us_presidential, year=2024
        )
        assert file_stem_for_election(election) == "us-president-2024"

    def test_us_senate(self) -> None:
        election = _election(
            "2024 US Senate Election", ElectionType.us_senate, year=2024
        )
        assert file_stem_for_election(election) == "us-senate-2024"

    def test_us_house_model_is_fixed_forecast_stem(self) -> None:
        election = _election(
            "US House UNS 2026-06-01", ElectionType.us_house_model, year=2026
        )
        assert file_stem_for_election(election) == "us-house-forecast"

    def test_us_presidential_model_is_fixed_forecast_stem(self) -> None:
        election = _election(
            "US President UNS 2028-06-01", ElectionType.us_presidential_model, year=2028
        )
        assert file_stem_for_election(election) == "us-president-forecast"

    def test_us_senate_model_is_fixed_forecast_stem(self) -> None:
        election = _election(
            "US Senate UNS 2026-06-01", ElectionType.us_senate_model, year=2026
        )
        assert file_stem_for_election(election) == "us-senate-forecast"

    def test_fallback_slugifies_type_year_name(self) -> None:
        election = _election("Some By-Election", ElectionType.by_election, year=2025)
        assert file_stem_for_election(election) == "by-election-2025-some-by-election"


class TestManifestIdForElection:
    """Stable manifest id per election type/name."""

    def test_model_uns_is_current_prediction(self) -> None:
        assert (
            manifest_id_for_election(_election("anything", ElectionType.model_uns))
            == "current-prediction"
        )

    def test_uk_general(self) -> None:
        assert (
            manifest_id_for_election(
                _election("2024 General Election", ElectionType.uk_general)
            )
            == "2024-general"
        )

    def test_holyrood_general(self) -> None:
        election = _election(
            "2021 Scottish Parliament Election", ElectionType.holyrood_general
        )
        assert manifest_id_for_election(election) == "2021-holyrood"

    def test_us_house(self) -> None:
        election = _election("2024 US House Election", ElectionType.us_house, year=2024)
        assert manifest_id_for_election(election) == "2024-us-house"

    def test_us_president(self) -> None:
        election = _election(
            "2024 US Presidential Election", ElectionType.us_presidential, year=2024
        )
        assert manifest_id_for_election(election) == "2024-us-president"

    def test_us_senate(self) -> None:
        election = _election(
            "2024 US Senate Election", ElectionType.us_senate, year=2024
        )
        assert manifest_id_for_election(election) == "2024-us-senate"

    def test_us_house_model_is_current_anchor(self) -> None:
        election = _election(
            "US House UNS 2026-06-01", ElectionType.us_house_model, year=2026
        )
        assert manifest_id_for_election(election) == "current-us-house"

    def test_us_presidential_model_is_current_anchor(self) -> None:
        election = _election(
            "US President UNS 2028-06-01", ElectionType.us_presidential_model, year=2028
        )
        assert manifest_id_for_election(election) == "current-us-president"

    def test_us_senate_model_is_current_anchor(self) -> None:
        election = _election(
            "US Senate UNS 2026-06-01", ElectionType.us_senate_model, year=2026
        )
        assert manifest_id_for_election(election) == "current-us-senate"

    def test_fallback_slugifies_year_name(self) -> None:
        election = _election("Some By-Election", ElectionType.by_election, year=2025)
        assert manifest_id_for_election(election) == "2025-some-by-election"


class TestFoldedSenateSpecial:
    """A same-day Senate special (a child us_senate election) never shares its parent's names."""

    _PARENT = _election("2020 US Senate Election", ElectionType.us_senate, year=2020)
    _SPECIAL = _election(
        "2020 US Senate Special Election",
        ElectionType.us_senate,
        year=2020,
        parent_election_id=1,
    )

    def test_only_a_us_senate_child_is_folded(self) -> None:
        assert is_folded_senate_special(self._SPECIAL)
        assert not is_folded_senate_special(self._PARENT)
        # A by-election also has a parent, but is folded by a different path.
        by_election = _election(
            "Some By-Election", ElectionType.by_election, parent_election_id=1
        )
        assert not is_folded_senate_special(by_election)

    def test_special_stem_differs_from_parent(self) -> None:
        assert file_stem_for_election(self._PARENT) == "us-senate-2020"
        assert file_stem_for_election(self._SPECIAL) == "us-senate-2020-special"

    def test_special_manifest_id_differs_from_parent(self) -> None:
        assert manifest_id_for_election(self._PARENT) == "2020-us-senate"
        assert manifest_id_for_election(self._SPECIAL) == "2020-us-senate-special"


class TestManifestNameForElection:
    """Human-readable manifest display names, including the US forecast anchors."""

    def test_us_house_model(self) -> None:
        election = _election(
            "US House UNS 2026-06-01", ElectionType.us_house_model, year=2026
        )
        assert manifest_name_for_election(election) == "2026 Prediction"

    def test_us_presidential_model(self) -> None:
        election = _election(
            "US President UNS 2028-06-01", ElectionType.us_presidential_model, year=2028
        )
        assert manifest_name_for_election(election) == "2028 Prediction"

    def test_us_senate_model(self) -> None:
        election = _election(
            "US Senate UNS 2026-06-01", ElectionType.us_senate_model, year=2026
        )
        assert manifest_name_for_election(election) == "2026 Prediction"

    def test_us_house_result_is_year_election(self) -> None:
        election = _election("2024 US House Election", ElectionType.us_house, year=2024)
        assert manifest_name_for_election(election) == "2024 Election"
