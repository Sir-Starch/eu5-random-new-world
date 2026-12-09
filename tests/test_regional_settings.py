"""Independent continent choices survive canonical settings and world-code round trips."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from itertools import combinations

import pytest

from rnw import epoch
from rnw.app.worldcode import WorldCode, decode, encode, format_of, new_code
from rnw.settings import (
    MoroccoPolicy,
    SettingsError,
    build_settings,
    canonical_json,
    run_spec,
    spec_digest,
)

CONTINENTS = ("america", "africa", "oceania")
SELECTIONS = [names for i in range(1, 4) for names in combinations(CONTINENTS, i)]


@pytest.mark.parametrize("enabled", SELECTIONS)
def test_each_selection_round_trips(enabled: tuple[str, ...]) -> None:
    changes: dict[str, object] = {"continents": {key: key in enabled for key in CONTINENTS}}
    settings = build_settings("continents", changes)
    assert settings.continents.america == ("america" in enabled)
    assert tuple(r.key for r in settings.continents.regions) == tuple(
        name for name in enabled if name != "america"
    )
    assert build_settings("continents", settings.to_json_data()) == settings
    assert decode(encode(new_code("continents", 17, changes))).settings() == settings


def test_a_continents_state_share_default_follows_the_epoch() -> None:
    """Africa plans 443 before dispersed states and 250 from them; Oceania's 24 never moves."""
    assert epoch.SWITCHES["DISPERSED_STATES"] == epoch.DISPERSED_STATES == 65
    selection: dict[str, object] = {"continents": dict.fromkeys(CONTINENTS, True)}
    for algorithm, africa_share in (
        (epoch.DISPERSED_STATES - 1, 443),
        (epoch.DISPERSED_STATES, 250),
    ):
        settings = build_settings("continents", selection, algorithm=algorithm)
        africa, oceania = settings.continents.regions
        assert africa.natives.state_share_permille == africa_share
        assert oceania.natives.state_share_permille == 24


def test_a_chosen_state_share_wins_at_every_epoch() -> None:
    """The slider is a value of the world code: only the default depends on the epoch."""
    chosen: dict[str, object] = {
        "continents": {"africa": {"natives": {"state_share_permille": 321}}},
    }
    for algorithm in (epoch.DISPERSED_STATES - 1, epoch.DISPERSED_STATES):
        [africa] = build_settings("continents", chosen, algorithm=algorithm).continents.regions
        assert africa.natives.state_share_permille == 321


def test_independent_preset_and_resource_settings_keep_their_own_defaults() -> None:
    changes: dict[str, object] = {
        "continents": {
            "africa": {"morocco": "granada", "resources": {"coffee": 0}},
            "oceania": {
                "preset": "supercontinent",
                "new_world": {"land_permille": 300},
                "natives": {"population_permille": 444},
            },
        },
    }
    settings = build_settings("wall", changes)
    africa, oceania = settings.continents.regions
    assert africa.preset == "supercontinent"
    assert africa.morocco is MoroccoPolicy.GRANADA
    assert africa.resources == (("coffee", 0),)
    assert africa.new_world.ocean_band_px == 820
    assert africa.natives.state_share_permille == 250
    assert oceania.new_world.ocean_band_px == 560
    assert oceania.new_world.land_permille == 300
    assert oceania.natives.population_permille == 444
    assert oceania.natives.state_share_permille == 24
    assert settings.new_world.landform == 1
    assert "continents" not in build_settings("wall").to_json_data()


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"america": False}, "Choose at least one continent"),
        ({"america": 1}, "switch must be true or false"),
        ({"antarctica": True}, "Unknown continents"),
        ({"africa": {"preset": "wall"}}, "Invalid africa preset"),
        ({"africa": {"morocco": "spain"}}, "Unknown Morocco option"),
        ({"oceania": {"morocco": "granada"}}, "Unknown oceania settings"),
        ({"africa": {"mamluks": "syria"}}, "Unknown Mamluk option"),
        ({"oceania": {"mamluks": "damascus"}}, "Unknown oceania settings"),
        ({"africa": {"resources": {"coffee": True}}}, "Resource weight for coffee"),
    ],
)
def test_invalid_continent_choices_fail_at_resolution(
    options: dict[str, object], message: str
) -> None:
    with pytest.raises(SettingsError, match=message):
        _ = build_settings("continents", {"continents": options})


# Codes and digests that the generator of the 1.3.0 release (epoch 64) made. A world without
# African realms must decode, re-encode and make the same settings document as then.
CODES_OF_1_3_0: dict[str, tuple[dict[str, object] | None, str, str, str]] = {
    "africa": (
        {"continents": {"africa": True}},
        (
            "RNW1-040G0-00000-00000-H041G-00804-SWDNA-TP9B7-CYAY9-SH5WT-AS9AT-SAMNJ-A9GNW-MK2EA-"
            "JS2MA-9A9PP-TT180-NR70P-P4TSN-5G"
        ),
        "c7165f51f71a4241",
        "814bdabde1692ed3",
    ),
    "africa_and_oceania": (
        {
            "continents": {
                "america": False,
                "africa": {
                    "morocco": "granada",
                    "mamluks": "damascus",
                    "iberia_connection": "allowed",
                },
                "oceania": {"preset": "archipelago"},
            }
        },
        (
            "RNW1-040G0-00000-00000-H041G-0080E-NWDM9-CDR46-W6C0C-0DVX3-PRKCJ-CR55C-NAJM2-T1DJG-"
            "CZ05V-TYQFY-H2HZG-F09VP-X9NP7-F6HER-9FCM6-69BX9-8M1XC-SPW6Q-6XD0H-9BRRY-S2AAH-8WQXC-"
            "Y2F5A-GT3WP-M2KV7-6S4WY-051GC-3A4N1-SDFVH-8SM93-J2TCF-WBPEJ-0K7TY-C3BXX-4NGF1-6K3FG-"
            "0MCAC-TEKCS-MH0"
        ),
        "fe4d5e2569e17837",
        "3cbe4bb865f72176",
    ),
    "no_continents": (
        None,
        "RNW1-040G0-00000-00000-H041G-003FQ-7TG",
        "b1363acad9c31e6b",
        "5b9bf8939f7d6b3e",
    ),
}


@pytest.mark.parametrize("name", sorted(CODES_OF_1_3_0))
def test_a_world_without_realms_is_what_the_previous_release_made(name: str) -> None:
    changes, text, document, digest = CODES_OF_1_3_0[name]
    code = WorldCode("continents", 17, "1.3.0", changes)
    assert encode(code) == text
    assert decode(text) == code
    settings = build_settings("continents", changes or {}, algorithm=64)
    assert (
        hashlib.sha256(canonical_json(settings.to_json_data()).encode()).hexdigest()[:16]
        == document
    )
    assert spec_digest(run_spec(17, settings))[:16] == digest
    # No realm key was added to any region. Epoch 65 also changes the wasteland default and,
    # for worlds with an Africa section, the planned state share (issue 15).
    current = build_settings("continents", changes or {})
    assert all("keep" not in region.document() for region in current.continents.regions)
    if "africa" not in name:
        legacy_wastelands = replace(current.new_world, wasteland_permille=90)
        assert (
            replace(current, new_world=legacy_wastelands).to_json_data() == settings.to_json_data()
        )


def test_realms_are_off_by_default_and_an_empty_choice_writes_nothing() -> None:
    plain = build_settings("continents", {"continents": {"africa": True}})
    (africa,) = plain.continents.regions
    assert africa.keep == ()
    assert "keep" not in africa.document()
    empty = build_settings("continents", {"continents": {"africa": {"keep": []}}})
    assert empty == plain
    assert canonical_json(empty.to_json_data()) == canonical_json(plain.to_json_data())


def test_kept_realms_are_a_sorted_list_that_survives_settings_and_world_codes() -> None:
    changes: dict[str, object] = {"continents": {"africa": {"keep": ["ZAN", "ETH", "MAL"]}}}
    settings = build_settings("continents", changes)
    (africa,) = settings.continents.regions
    assert africa.keep == ("ETH", "MAL", "ZAN")
    assert africa.document()["keep"] == ["ETH", "MAL", "ZAN"]
    assert build_settings("continents", settings.to_json_data()) == settings
    code = new_code("continents", 17, changes)
    assert format_of(encode(code)) == 1  # the section is JSON: no compact field number exists
    assert decode(encode(code)).settings() == settings
    # The order of the list is not part of the world: any order is the same document.
    other = build_settings(
        "continents", {"continents": {"africa": {"keep": ["ETH", "MAL", "ZAN"]}}}
    )
    assert canonical_json(other.to_json_data()) == canonical_json(settings.to_json_data())


def test_realms_are_chosen_beside_the_other_african_choices() -> None:
    changes: dict[str, object] = {
        "continents": {
            "africa": {"morocco": "granada", "mamluks": "damascus", "keep": ["MAL"]},
            "oceania": True,
        }
    }
    africa, oceania = build_settings("continents", changes).continents.regions
    assert africa.keep == ("MAL",)
    assert africa.morocco is MoroccoPolicy.GRANADA
    assert oceania.keep == ()


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (
            {"africa": {"keep": ["KBO"]}},
            "Unknown African realm: KBO; choose from ETH, MAL, MOR, ZAN",
        ),
        ({"africa": {"keep": ["eth"]}}, "Unknown African realm: eth"),
        ({"africa": {"keep": ["ETH", "ETH"]}}, "listed twice"),
        ({"africa": {"keep": "ETH"}}, "must be a list of tags"),
        ({"africa": {"keep": [7]}}, "must be a list of tags"),
        ({"oceania": {"keep": ["ETH"]}}, "Unknown oceania settings: keep"),
    ],
)
def test_invalid_realm_choices_fail_at_resolution(options: dict[str, object], message: str) -> None:
    with pytest.raises(SettingsError, match=message):
        _ = build_settings("continents", {"continents": options})


def test_realms_need_the_epoch_that_places_land_by_its_ground() -> None:
    changes: dict[str, object] = {"continents": {"africa": {"keep": ["ETH"]}}}
    with pytest.raises(SettingsError, match="needs algorithm epoch 65 or later, not 64"):
        _ = build_settings("continents", changes, algorithm=64)
    assert build_settings("continents", changes, algorithm=65).continents.regions[0].keep == (
        "ETH",
    )
