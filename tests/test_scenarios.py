"""Scenario selection and 1444 - The Dawn of Discovery compatibility tests."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Final, cast

import pytest
from typer.testing import CliRunner

from rnw import __version__, epoch, history_presenter, inputs, scenarios
from rnw.african_realms import BY_TAG
from rnw.app import controls, install, playset, service, session
from rnw.app.discovery import Environment, GameInstall, Profile
from rnw.app.worldcode import WorldCode, decode, encode, new_code
from rnw.cli import app
from rnw.content_check import check_decisions
from rnw.content_decisions import SCENARIO_TABLES, Decision, scenario_table
from rnw.content_inventory import GEOGRAPHY, Footprint
from rnw.eu5_africa_start import realm_donors
from rnw.eu5_archetypes import theocracy_institutions
from rnw.eu5_natives import (
    SETUP,
    _scenario_setup_tags,  # pyright: ignore[reportPrivateUsage]
    state_population_floor,
    vanilla_colors,
)
from rnw.eu5_nw_export import country_definition_outputs, referenced_words, verify_country_tags
from rnw.eu5_overlay import (
    ModLayer,
    Overlay,
    ScenarioLayerError,
    encode_like,
    extra_roots_for_manifest,
    find_scenario_mod,
    resolve_overlay,
)
from rnw.gui import view
from rnw.gui.controller import Controller, Phase
from rnw.history_archive import Archive, AtlasLinks
from rnw.history_archive_checks import validate as validate_archive
from rnw.history_engine import create, simulate, validate_history
from rnw.languages import official_languages
from rnw.layers import land_key
from rnw.pdx import parse
from rnw.settings import SettingsError, build_settings
from tests.history_fixtures import divided_valley, valley

if TYPE_CHECKING:
    from pathlib import Path

    from rnw.app.service import Exporter
    from rnw.progress import Progress

MOD_ID: Final[str] = scenarios.DAWN_OF_DISCOVERY_WORKSHOP_ID
VANILLA_YEAR: Final[int] = 1337
DOD_YEAR: Final[int] = 1444
VANILLA_HISTORY_START: Final[int] = 1037
DOD_HISTORY_START: Final[int] = 1144
TEST_SEED: Final[int] = 424242


def _make_1444_mod(
    root: Path, files: dict[str, str] | None = None, *, mod_id: str = MOD_ID
) -> Path:
    mod_dir = root
    (mod_dir / ".metadata").mkdir(parents=True, exist_ok=True)
    _ = (mod_dir / install.METADATA).write_text(
        json.dumps({"id": mod_id, "name": scenarios.DAWN_OF_DISCOVERY_TITLE}),
        encoding="utf-8-sig",
    )
    (mod_dir / "main_menu/setup/start").mkdir(parents=True, exist_ok=True)
    (mod_dir / "in_game/common").mkdir(parents=True, exist_ok=True)
    for relative, content in (files or {}).items():
        target = mod_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = target.write_bytes(content.encode("utf-8"))
    return mod_dir


def _minimal_game(tmp_path: Path) -> Path:
    game = tmp_path / "game_install"
    (game / SETUP).mkdir(parents=True, exist_ok=True)
    (game / "game/in_game/setup/countries").mkdir(parents=True, exist_ok=True)
    (game / "game/in_game/map_data").mkdir(parents=True, exist_ok=True)
    (game / "game/main_menu/localization/english").mkdir(parents=True, exist_ok=True)
    _ = (game / "game/main_menu/localization/english/vanilla_l_english.yml").write_bytes(
        b"\xef\xbb\xbfl_english:\n"
    )
    _ = (game / SETUP / "10_countries.txt").write_text(
        "countries = { countries = { FRA = {} AZT = {} } }\n", encoding="utf-8-sig"
    )
    return game


def _playset(profile: Path, *entries: tuple[str, bool]) -> None:
    mods: list[dict[str, object]] = [{"path": path, "isEnabled": on} for path, on in entries]
    payload = {"playsets": [{"isActive": True, "orderedListMods": mods}]}
    _ = (profile / session.PLAYSETS).write_text(json.dumps(payload), encoding="utf-8-sig")


def test_scenario_specs_and_history_bounds() -> None:
    vanilla = scenarios.spec_of(scenarios.VANILLA_CODE)
    dod = scenarios.spec_of(scenarios.DAWN_OF_DISCOVERY_KEY)
    assert (vanilla.key, vanilla.start_year, vanilla.workshop_id) == (
        "vanilla",
        VANILLA_YEAR,
        None,
    )
    assert (dod.code, dod.start_year, dod.workshop_id) == (
        scenarios.DAWN_OF_DISCOVERY_CODE,
        DOD_YEAR,
        MOD_ID,
    )
    assert scenarios.start_year_of(1) == DOD_YEAR
    assert scenarios.history_bounds(VANILLA_YEAR) == (VANILLA_HISTORY_START, VANILLA_YEAR)
    assert scenarios.history_bounds(DOD_YEAR) == (DOD_HISTORY_START, DOD_YEAR)


def test_overlay_precedence_normalization_and_discovery(tmp_path: Path) -> None:
    game = _minimal_game(tmp_path)
    bourbon_bug = (
        "countries = { countries = { BOU = { modifier = { end_date = 1341.1.1 end_date =  "
        "regnal_number = 1 } } } }\n"
    )
    timur_bug = (
        "yearly = {\n\tevent = {\n#\troot = { trigger_event_non_silently = rise_of_timur.3 }\n"
        "\t\t}\n\t}\n}\n"
    )
    mod_root = _make_1444_mod(
        tmp_path / "workshop" / MOD_ID,
        {
            "main_menu/setup/1337/10_countries.txt": bourbon_bug,
            "in_game/common/on_action/_hardcoded.txt": timur_bug,
            "main_menu/localization/french/extra_l_french.yml": "\ufeffl_french:\n",
        },
    )

    layer = ModLayer(key=MOD_ID, root=mod_root)
    assert layer.resolve("game") == mod_root
    assert layer.resolve("game/main_menu/setup/1337/10_countries.txt") == (
        mod_root / "main_menu/setup/1337/10_countries.txt"
    )

    overlay = resolve_overlay(
        game, scenarios.DAWN_OF_DISCOVERY_CODE, workshop=tmp_path / "workshop"
    )
    assert overlay.start_year == DOD_YEAR
    assert overlay.locate("game/main_menu/localization/english/vanilla_l_english.yml")[1] is None
    assert overlay.locate("game/main_menu/setup/1337/10_countries.txt")[1] == layer
    assert official_languages(overlay) == ("english", "french")

    # Normalized texts parse strictly with pdx.parse, and BOM detection follows overlay winner.
    countries_block = parse(overlay.read_text("game/main_menu/setup/1337/10_countries.txt"))
    assert countries_block.block("countries", "countries", "BOU", "modifier") is not None
    on_action_block = parse(overlay.read_text("game/in_game/common/on_action/_hardcoded.txt"))
    assert on_action_block.block("yearly", "event") is not None
    assert encode_like(
        overlay, "game/main_menu/localization/french/extra_l_french.yml", "x"
    ).startswith(b"\xef\xbb\xbf")

    found = find_scenario_mod(game, 1, workshop=tmp_path / "workshop")
    assert found == mod_root
    assert extra_roots_for_manifest(
        game,
        (f"mods/{MOD_ID}/main_menu/setup/1337/10_countries.txt", "game/other.txt"),
        workshop=tmp_path / "workshop",
    ) == {f"mods/{MOD_ID}": mod_root}

    with pytest.raises(ScenarioLayerError):
        _ = resolve_overlay(game, 1, workshop=tmp_path / "empty_shop")


_TRG_COUNTRIES: Final[str] = (
    "countries = {\n    countries = {\n"
    "    MNK = {\n        type = pop\n    }\n\n    # --- MNK ---\n\n"
    "    TRG = {\n        type = pop\n        government = { ruler = random }\n"
    "        government = {\n            ruler = random\n        }\n    }\n\n"
    "    # --- TRG ---\n\n"
    "    LIP = {\n        type = pop\n    }\n    }\n}\n"
)


def test_overlay_removes_undefined_trg_country(tmp_path: Path) -> None:
    # The engine does not know TRG, misreads its block and drops every later country.
    layer = ModLayer(key=MOD_ID, root=tmp_path)
    relative = "main_menu/setup/1337/10_countries.txt"
    fixed = layer.normalize(relative, _TRG_COUNTRIES)
    assert "TRG" not in fixed
    assert "MNK = {" in fixed
    assert "LIP = {" in fixed
    assert layer.normalize(relative, fixed) == fixed


def test_inputs_recording_tracks_mod_roots_and_detects_edits(tmp_path: Path) -> None:
    game = _minimal_game(tmp_path)
    mod = _make_1444_mod(tmp_path / "shop" / MOD_ID, {"main_menu/setup/1444.txt": "before"})
    target = mod / "main_menu/setup/1444.txt"
    extra = {f"mods/{MOD_ID}": mod}

    with inputs.recording(game, extra_roots=extra) as recorder:
        _ = target.read_text(encoding="utf-8")
        manifest = recorder.manifest(game, workers=1)

    expected_key = f"mods/{MOD_ID}/main_menu/setup/1444.txt"
    assert expected_key in manifest.files
    assert inputs.compare(game, manifest, workers=1, extra_roots=extra).same

    _ = target.write_text("after!", encoding="utf-8")
    diff = inputs.compare(game, manifest, workers=1, extra_roots=extra)
    assert not diff.same
    assert expected_key in diff.changed


def test_settings_and_worldcode_preserve_vanilla_invariance_and_validate_1444() -> None:
    vanilla = build_settings("continents", {})
    assert vanilla.new_world.scenario == scenarios.VANILLA_CODE
    vanilla_world = cast("dict[str, object]", vanilla.to_json_data()["new_world"])
    assert "scenario" not in vanilla_world

    dod = build_settings(
        "continents", {"new_world": {"scenario": scenarios.DAWN_OF_DISCOVERY_CODE}}
    )
    assert dod.new_world.scenario == scenarios.DAWN_OF_DISCOVERY_CODE
    dod_world = cast("dict[str, object]", dod.to_json_data()["new_world"])
    assert dod_world["scenario"] == scenarios.DAWN_OF_DISCOVERY_CODE
    assert land_key(dod, TEST_SEED) != land_key(vanilla, TEST_SEED)

    kept_america_1444 = build_settings(
        "continents",
        {"new_world": {"scenario": 1, "keep_geography": 1}},
    )
    assert kept_america_1444.new_world.scenario == 1
    assert kept_america_1444.new_world.keep_geography == 1

    code_text = encode(
        WorldCode(
            preset="continents",
            seed=TEST_SEED,
            generator=__version__,
            changes={"new_world": {"scenario": scenarios.DAWN_OF_DISCOVERY_CODE}},
        )
    )
    decoded = decode(code_text)
    assert decoded.settings().new_world.scenario == scenarios.DAWN_OF_DISCOVERY_CODE

    fresh_vanilla = decode(encode(new_code("continents", TEST_SEED)))
    assert fresh_vanilla.settings().new_world.scenario == 0

    with pytest.raises(SettingsError):
        _ = build_settings(
            "continents",
            {"new_world": {"scenario": 1}},
            algorithm=epoch.DAWN_OF_DISCOVERY - 1,
        )

    for continents in (
        {"america": False, "africa": True},
        {"america": False, "oceania": True},
        {"america": False, "africa": True, "oceania": True},
        {"america": True, "africa": True},
        {"america": True, "oceania": True},
        {"america": True, "africa": True, "oceania": True},
    ):
        combo = build_settings(
            "continents",
            {"new_world": {"scenario": 1}, "continents": continents},
        )
        assert combo.new_world.scenario == 1
        assert combo.continents.america is continents["america"]
        assert {r.key for r in combo.continents.regions} == {
            k for k in ("africa", "oceania") if continents.get(k)
        }
        combo_code = encode(
            WorldCode(
                preset="continents",
                seed=TEST_SEED,
                generator=__version__,
                changes={"new_world": {"scenario": 1}, "continents": continents},
            )
        )
        decoded_combo = decode(combo_code).settings()
        assert decoded_combo.new_world.scenario == 1
        assert decoded_combo.continents == combo.continents

    kept_with_africa = build_settings(
        "continents",
        {"new_world": {"scenario": 1, "keep_geography": 1}, "continents": {"africa": True}},
    )
    assert kept_with_africa.new_world.scenario == 1
    assert kept_with_africa.new_world.keep_geography == 1
    assert [r.key for r in kept_with_africa.continents.regions] == ["africa"]


def test_overlay_country_tags_strip_replace_and_archetype_skips_foreign_template(
    tmp_path: Path,
) -> None:
    game = _minimal_game(tmp_path)
    _ = (game / "game/in_game/setup/countries/vanilla.txt").write_text(
        "FRA = { color = map_fra }\nAZT = { color = map_azt }\n",
        encoding="utf-8",
    )
    _ = (game / "game/main_menu/common/named_colors").mkdir(parents=True, exist_ok=True)
    _ = (game / "game/main_menu/common/named_colors/00_named_colors.txt").write_text(
        "colors = { map_fra = rgb { 10 20 180 } }\n", encoding="utf-8"
    )
    mod = _make_1444_mod(
        tmp_path / "mod1444",
        {
            f"{SETUP.removeprefix('game/')}/10_countries.txt": (
                "countries = { countries = { FRA = {} ENG = {} AZT = {} } }\n"
            ),
            "in_game/setup/countries/zz_1444.txt": (
                "REPLACE:FRA = {\n\tcolor = map_france_new\n}\nENG = {\n\tcolor = map_eng\n}\n"
            ),
            "main_menu/common/named_colors/zz_1444_colors.txt": (
                "colors = {\n\tmap_france_new = rgb { 20 40 220 }\n}\n"
            ),
        },
    )
    overlay = Overlay(game, (ModLayer(MOD_ID, mod),), scenarios.DAWN_OF_DISCOVERY_KEY)

    assert (20, 40, 220) in vanilla_colors(overlay)

    # Removing AZT leaves vanilla FRA + REPLACE:FRA + ENG matched against 1444's 10_countries.
    outputs = country_definition_outputs(overlay, {"AZT"})
    setup_path = f"{SETUP.removeprefix('game/')}/10_countries.txt"
    outputs[setup_path] = b"countries = { countries = { FRA = {} ENG = {} } }\n"
    _ = verify_country_tags(overlay, outputs)

    # Regression check for 1444 v0.4.0 HAW inheriting polynesian_monarchy inside a theocracy block.
    law_text = (
        "marriage_law = { mon = {} }\n"
        "heir_religion_law = { same = { potential = { succession_law = { has_tag = theo_tag } } "
        "} }\n"
    )
    heir_text = "theo_elective = { custom_tags = { theo_tag } }\n"
    parliament_text = (
        "native_council = { type = country }\nbuilding_council = { type = building }\n"
    )
    templates = {
        "polynesian_monarchy": "government = { type = monarchy laws = { marriage_law = mon } }",
        "native_american": "government = { parliament = { parliament_type = native_council } }",
        "building_native": "government = { parliament = { parliament_type = building_council } }",
        "valid_theocracy": (
            "government = { type = theocracy laws = { marriage_law = mon "
            "heir_religion_law = same } }"
        ),
    }
    setup_text = (
        "countries = { countries = {\n"
        "  HAW = { include = polynesian_monarchy government = { type = theocracy "
        "heir_selection = theo_elective } }\n"
        "  TIB = { include = valid_theocracy government = { type = theocracy "
        "heir_selection = theo_elective } }\n"
        "  AZT = { own_control_core = { loc_azt } include = native_american }\n"
        "  BLD = { own_control_core = { loc_azt } include = building_native }\n"
        "} }\n"
    )
    inst = theocracy_institutions(
        setup_text,
        templates,
        ["loc_azt"],
        government=(("type", "theocracy"), ("heir_selection", "theo_elective")),
        law_texts=[law_text],
        heir_texts=[heir_text],
        parliament_texts=[parliament_text],
    )
    assert inst.parliament == "native_council"
    assert dict(inst.laws) == {"marriage_law": "mon", "heir_religion_law": "same"}


def test_history_and_presenter_support_1444_horizon() -> None:
    seed_history = create(valley().geography, valley().foundings, seed=7, end_year=DOD_YEAR)
    assert seed_history.state.year == DOD_HISTORY_START
    assert seed_history.start_year == DOD_HISTORY_START
    assert seed_history.end_year == DOD_YEAR

    finished = simulate(seed_history)
    assert finished.state.year == DOD_YEAR
    assert len(finished.rounds) == len(divided_valley().rounds)
    validate_history(finished)

    base = divided_valley()
    assert base.state.year == VANILLA_YEAR

    archive_1444 = Archive(
        digest="0" * 64,
        actors=(),
        events=(),
        countries=(),
        initial=(),
        changes=(),
        memories=(),
        biases=(),
        bonds=(),
        relations=(),
        groups=(),
        chronicles=(),
        aims=(),
        end=DOD_YEAR,
    )
    assert archive_1444.start == DOD_HISTORY_START
    validate_archive(archive_1444, AtlasLinks((), (), (), frozenset()))

    origin = history_presenter.Entry(DOD_HISTORY_START, "foundation", "Founded", "Founded here")
    dossier_1444 = history_presenter.Dossier(
        government="tribal",
        rank="kingdom",
        origin=origin,
        values=(),
        chronicle=(),
        partners=(),
        more=0,
        year=DOD_YEAR,
    )
    assert history_presenter.encode(dossier_1444)["year"] == DOD_YEAR
    assert "year" not in history_presenter.encode(replace(dossier_1444, year=VANILLA_YEAR))


def test_playset_checks_1444_presence_and_load_order(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    mods = profile / "mod"
    workshop = tmp_path / "workshop"
    mods.mkdir(parents=True)
    _ = _make_1444_mod(mods / "rnw_exp_world_test")
    _ = (mods / "rnw_exp_world_test/.metadata/metadata.json").write_text(
        json.dumps({"name": "RNW Test World"}), encoding="utf-8-sig"
    )
    dod_path = _make_1444_mod(workshop / MOD_ID)

    # Missing required 1444 mod when world uses scenario 1.
    world_entry = f"{(mods / 'rnw_exp_world_test').as_posix()}/"
    dod_entry = f"{dod_path.as_posix()}/"
    _playset(profile, (world_entry, True))
    missing = playset.check(profile, "rnw_exp_world_test", workshop=workshop, scenario=1)
    assert missing is not None
    assert missing.missing_required == (scenarios.DAWN_OF_DISCOVERY_TITLE,)
    assert not missing.clear

    # Wrong load order: RNW world before 1444.
    _playset(profile, (world_entry, True), (dod_entry, True))
    wrong = playset.check(profile, "rnw_exp_world_test", workshop=workshop, scenario=1)
    assert wrong is not None
    assert wrong.missing_required == ()
    assert len(wrong.wrong_order) == 1
    assert not wrong.clear

    # Correct load order: 1444 before RNW world.
    _playset(profile, (dod_entry, True), (world_entry, True))
    good = playset.check(profile, "rnw_exp_world_test", workshop=workshop, scenario=1)
    assert good is not None
    assert good.missing_required == ()
    assert good.wrong_order == ()
    assert good.incompatible_mods == ()
    assert good.clear

    # Incompatible: vanilla world checked while 1444 is enabled.
    conflict = playset.check(profile, "rnw_exp_world_test", workshop=workshop, scenario=0)
    assert conflict is not None
    assert len(conflict.incompatible_mods) == 1
    assert not conflict.clear


def test_controller_manages_1444_continents_warning_and_mod_check(
    tmp_path: Path, fake_export: Exporter
) -> None:
    def generator(request: service.Request, progress: Progress | None = None) -> service.Result:
        return service.generate(request, progress, fake_export)

    env = Environment(system="linux", home=tmp_path / "home", variables={})
    controller = Controller(data=tmp_path / "data", environment=env, generator=generator)
    game_dir = _minimal_game(tmp_path)
    controller.game = GameInstall(game_dir, None, "26655995")
    profile_dir = tmp_path / "profile"
    (profile_dir / "mod").mkdir(parents=True)
    controller.profile = Profile(profile_dir, "linux", has_mods=True)
    controller.install = False

    vanilla_new = cast("dict[str, object]", view.state(controller, view.Choices())["new"])
    assert vanilla_new["scenario_warning"] == ""

    # Enable Africa first, then switch to 1444 -> Africa stays enabled and warning is shown.
    controller.set_continent("africa", enabled=True)
    assert controller.continent_selection()["africa"] is True
    controller.set_value("new_world.scenario", scenarios.DAWN_OF_DISCOVERY_CODE)
    assert controller.scenario() == 1
    assert controller.continent_selection() == {"america": True, "africa": True, "oceania": False}
    scenario_control = controls.BY_KEY["new_world.scenario"]
    assert controls.visible(scenario_control, "continents", keeps=False, algorithm=epoch.CURRENT)
    assert not controls.visible(
        scenario_control, "continents", keeps=False, algorithm=epoch.DAWN_OF_DISCOVERY - 1
    )

    dod_new = cast("dict[str, object]", view.state(controller, view.Choices())["new"])
    warning = cast("str", dod_new["scenario_warning"])
    assert "Steam Workshop" in warning
    assert "playset" in warning
    dod_regions = cast("dict[str, dict[str, object]]", dod_new["regions"])
    assert dod_regions["africa"]["morocco"] == ""

    # Continents can be toggled freely in any combination while 1444 is selected.
    controller.set_continent("oceania", enabled=True)
    controller.set_continent("america", enabled=False)
    assert controller.continent_selection() == {"america": False, "africa": True, "oceania": True}
    controller.set_continent("america", enabled=True)
    controller.set_value("new_world.keep_geography", 1)
    assert controller.value("new_world.keep_geography") == 1

    # Starting without 3620871699 fails cleanly with an actionable message; installing it succeeds.
    blocked = controller.start()
    assert blocked is not None
    assert scenarios.DAWN_OF_DISCOVERY_WORKSHOP_ID in blocked

    _ = _make_1444_mod(profile_dir / "mod" / "dawn_of_discovery")
    assert controller.start() is None
    controller.wait(10)
    assert controller.phase is Phase.FINISHED, controller.message


def test_cli_world_code_preserves_scenario_setting(tmp_path: Path) -> None:
    settings_file = tmp_path / "s1444.json"
    _ = settings_file.write_text(
        json.dumps({"preset": "continents", "new_world": {"scenario": 1}}),
        encoding="utf-8",
    )
    result = CliRunner().invoke(
        app, ["world-code", "--seed", str(TEST_SEED), "--settings", str(settings_file)]
    )
    assert result.exit_code == 0, result.output
    payload = cast("dict[str, object]", json.loads(result.output))
    code = payload["code"]
    assert isinstance(code, str)
    assert decode(code).settings().new_world.scenario == 1


def test_state_floor_allows_populated_tribal_american_states() -> None:
    pops = {
        "one": [("peasants", 500, "c", "r")],
        "two": [("tribesmen", 1200, "c", "r")],
    }
    countries: dict[str, tuple[str, list[str], list[str]]] = {
        "AAA": ("land", ["one"], []),
        "TRB": ("land", ["two"], []),
    }
    floor = state_population_floor({"one", "two"}, pops, countries)
    assert (floor.peasants, floor.share) == (500, 1000)


def test_scenario_decision_table_covers_hs_pachacuti_with_explicit_base_table(
    tmp_path: Path,
) -> None:
    game = _minimal_game(tmp_path)
    scores = game / "game/in_game/common/historical_scores"
    scores.mkdir(parents=True, exist_ok=True)
    _ = (scores / "the_best_and_worst.txt").write_text(
        "hs_pachacuti = {\n\ttag = INC\n\tscore = 12000\n}\n", encoding="utf-8"
    )
    mod = _make_1444_mod(tmp_path / "mod_scores")
    overlay = Overlay(game, (ModLayer(MOD_ID, mod),), scenarios.DAWN_OF_DISCOVERY_KEY)
    footprint = Footprint({kind: frozenset() for kind in GEOGRAPHY}, frozenset({"INC"}))
    assert SCENARIO_TABLES["1444"]["common/historical_scores:hs_pachacuti"].decision is (
        Decision.NEUTRALIZE
    )
    checked = check_decisions(
        overlay,
        events=[],
        modifiers=[],
        removed_tags={"INC"},
        footprint=footprint,
        table={},
    )
    assert checked.verdicts["common/historical_scores:hs_pachacuti"].decision is Decision.NEUTRALIZE


def test_1444_regional_decisions_and_african_holdings() -> None:
    # MLN_f stays KEEP when Oceania is not replaced, and REBIND when Oceania is replaced.
    america_only = scenario_table("1444", {}, oceania_areas=False)
    with_oceania = scenario_table("1444", {}, oceania_areas=True)
    assert america_only["common/formable_countries:MLN_f"].decision is Decision.KEEP
    assert with_oceania["common/formable_countries:MLN_f"].decision is Decision.REBIND
    assert with_oceania["common/formable_countries:OCE_f"].decision is Decision.REBIND
    assert with_oceania["common/gods:ares_god"].decision is Decision.KEEP
    assert with_oceania["common/formable_countries:MSA_f"].decision is Decision.KEEP
    assert with_oceania["events:flavor_tun.12"].decision is Decision.KEEP

    # realm_donors accepts 1444 holding counts when check_holdings is False.
    setup = (
        "countries = { countries = {\n"
        "  ETH = { capital = ankober own_control_core = { ankober axum lalibela } }\n"
        "} }\n"
    )
    donors = realm_donors(setup, BY_TAG["ETH"], check_holdings=False)
    assert donors.keys == ("ankober", "axum", "lalibela")
    assert donors.fields == (("own_control_core", 3),)

    # Non-ASCII letters keep words whole so e.g. Dündar does not split into D + ndar.
    words = referenced_words(
        "main_menu/setup/1337/05_characters.txt", "first_name = { name = Dündar }"
    )
    assert "ndar" not in words


def test_a_tag_a_scenario_setup_only_mentions_is_not_free_for_a_generated_country(
    tmp_path: Path,
) -> None:
    game = _minimal_game(tmp_path)
    organizations = (
        "international_organization_manager = { add_international_organization = "
        "{ type = hre members = { FRA COH } } }\n"
    )
    _ = _make_1444_mod(
        tmp_path / "workshop" / MOD_ID,
        {"main_menu/setup/1337/15_international_organizations.txt": organizations},
    )
    modded = resolve_overlay(game, scenarios.DAWN_OF_DISCOVERY_CODE, workshop=tmp_path / "workshop")
    assert {"COH", "FRA", "AZT"} <= _scenario_setup_tags(modded)
    assert _scenario_setup_tags(resolve_overlay(game)) == frozenset()
