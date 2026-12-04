"""The player's name lists and edits: documents, ids, settings and world codes."""

from __future__ import annotations

import json

import pytest

from rnw import customs, translit, wording
from rnw.app.worldcode import WorldCode, decode, encode
from rnw.customs import CustomError
from rnw.eu5_biomes import PRECIOUS
from rnw.settings import ALL_RESOURCE_FIELDS, SettingsError, build_settings


def test_every_material_is_one_the_generator_places() -> None:
    assert set(customs.PRECIOUS_MATERIALS) == PRECIOUS
    assert set(customs.MATERIALS) == {*ALL_RESOURCE_FIELDS, *PRECIOUS}


@pytest.mark.parametrize(
    "name",
    ["Rivendell", "Ça-va", "Москва", "東京", "Fort 7", "St. Mary's", "O’Neil", "  two   spaces "],
)
def test_a_clean_name_is_one_line_in_composed_form(name: str) -> None:
    assert customs.clean_name(name) == " ".join(name.split())


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        "a$b",
        "[x]",
        "#1",
        "a@b",
        "a|b",
        'say "hi"',
        "back\\slash",
        "nul\x00name",
        "-x",
        "x-",
        "1234",
        "x" * 33,
    ],
)
def test_a_name_that_could_alter_a_localization_file_is_refused(name: str) -> None:
    with pytest.raises(CustomError):
        _ = customs.clean_name(name)


def test_whitespace_of_any_kind_becomes_one_space() -> None:
    assert customs.clean_name("two\tparts\nand\u00a0more") == "two parts and more"


def test_name_lists_drop_repeats_by_case_and_accent_and_keep_the_order() -> None:
    lists = customs.name_lists(
        {"locations": ["Alta", "alta", "Álta", "Beru", " ", "Cinu"], "regions": []}
    )
    assert lists.of("locations") == ("Alta", "Beru", "Cinu")
    assert lists.of("regions") == ()
    assert [kind for kind, _ in lists.lists] == ["locations"]


def test_a_list_of_an_unknown_kind_is_refused() -> None:
    with pytest.raises(CustomError, match="Unknown kind"):
        _ = customs.name_lists({"seas": ["Mare"]})


def test_the_id_is_zero_for_nothing_and_follows_the_content() -> None:
    assert customs.NameLists().id == 0
    assert customs.Edits().id == 0
    one = customs.name_lists({"locations": ["Alta"]})
    two = customs.name_lists({"locations": ["Alta", "Beru"]})
    assert 0 < one.id < 1 << customs.ID_BITS
    assert one.id != two.id
    assert one.id == customs.name_lists({"locations": ["Alta"]}).id
    marks = customs.edits({"rnw_loc_00001": "iron"}, {}, "landkey")
    renamed = customs.edits({"rnw_loc_00001": "iron"}, {"rnw_loc_00001": "Alta"}, "landkey")
    assert marks.id != renamed.id


def test_name_lists_round_trip_through_their_document() -> None:
    lists = customs.name_lists({"locations": ["Alta", "Москва"], "areas": ["Beru"]})
    assert customs.parse_name_lists(lists.dump()) == lists
    assert customs.parse_name_lists(lists.dump()).id == lists.id


def test_edits_round_trip_through_their_document() -> None:
    made = customs.edits({"b": "iron", "a": "goods_gold"}, {"a": "Alta"}, "landkey")
    assert made.materials == (("a", "goods_gold"), ("b", "iron"))
    assert customs.parse_edits(made.dump()) == made
    assert made.material_of("b") == "iron"
    assert made.material_of("c") is None


def test_edits_refuse_a_material_the_generator_does_not_know_and_odd_keys() -> None:
    with pytest.raises(CustomError, match="raw material"):
        _ = customs.edits({"a": "unobtainium"}, {}, "landkey")
    for key in ("", "a b", "a$", "é", "x" * 200):
        with pytest.raises(CustomError):
            _ = customs.edits({key: "iron"}, {}, "landkey")
        with pytest.raises(CustomError):
            _ = customs.edits({}, {key: "Alta"}, "landkey")


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\xfe",
        b"[]",
        b'{"format": 2}',
        b'{"format": 1, "lists": []}',
        b'{"format": 1, "lists": {"seas": ["x"]}}',
        b'{"format": 1, "lists": {"locations": [1]}}',
        b'{"format": 1, "lists": {"locations": ["a$b"]}}',
        b"[" * 100_000,
    ],
)
def test_a_damaged_name_list_document_is_refused(data: bytes) -> None:
    with pytest.raises(CustomError):
        _ = customs.parse_name_lists(data)


@pytest.mark.parametrize(
    "data",
    [
        b"{}",
        b'{"format": 1, "materials": {"a": 3}}',
        b'{"format": 1, "materials": {"a": "unobtainium"}}',
        b'{"format": 1, "names": {"a": "x[y]"}}',
        b'{"format": 1, "extra": {}}',
        b'{"format": 1, "names": []}',
    ],
)
def test_a_damaged_edits_document_is_refused(data: bytes) -> None:
    with pytest.raises(CustomError):
        _ = customs.parse_edits(data)


def test_a_document_over_the_size_limit_is_refused() -> None:
    big = json.dumps({"format": 1, "lists": {"locations": ["a"]}, "pad": "x" * (5 << 20)})
    with pytest.raises(CustomError, match="larger"):
        _ = customs.parse_name_lists(big.encode())


def test_the_settings_carry_only_the_ids_and_default_worlds_keep_their_document() -> None:
    plain = build_settings("continents")
    assert "custom" not in plain.to_json_data()
    held = build_settings("continents", {"custom": {"names": 7, "edits": 9}})
    assert held.to_json_data()["custom"] == {"names": 7, "edits": 9}
    assert build_settings("continents", {"custom": {"edits": 9}}).to_json_data()["custom"] == {
        "edits": 9
    }


def test_the_ids_need_the_epoch_that_made_them() -> None:
    with pytest.raises(SettingsError, match="epoch"):
        _ = build_settings("continents", {"custom": {"names": 7}}, algorithm=64)
    assert build_settings("continents", {"custom": {}}, algorithm=64).custom.names == 0


def test_the_real_americas_have_nothing_of_their_own_to_change() -> None:
    with pytest.raises(SettingsError, match="real Americas"):
        _ = build_settings(
            "continents", {"new_world": {"keep_geography": 1}, "custom": {"edits": 9}}
        )


def test_the_code_fields_are_appended_after_the_fantasy_ones() -> None:
    from rnw.app.worldcode import CHANGE_FIELDS  # noqa: PLC0415

    after = CHANGE_FIELDS.index("new_world.fantasy_whole") + 1
    assert CHANGE_FIELDS[after : after + 2] == ("custom.names", "custom.edits")


def test_a_world_code_carries_the_ids() -> None:
    code = WorldCode("continents", 12345, "1.4.0", {"custom": {"names": 123456789, "edits": 42}})
    again = decode(encode(code))
    assert again.settings().custom.names == 123456789
    assert again.settings().custom.edits == 42
    assert decode(encode(WorldCode("continents", 5, "1.4.0"))).settings().custom.names == 0


@pytest.mark.parametrize("language", ["russian", "japanese", "korean", "simp_chinese"])
def test_a_name_in_another_script_is_written_as_typed_in_every_language(language: str) -> None:
    for name in ("Москва", "東京", "Fort 7", "Новый Rivendell"):
        written = wording.render(name, language)
        assert written
        for word in name.split():
            if translit.kept_as_typed(word):
                assert word in written


def test_chinese_runs_ideographs_together_and_keeps_a_space_round_other_scripts() -> None:
    assert wording.render("東京 京", "simp_chinese") == "東京京"
    assert wording.render("Новый Город", "simp_chinese") == "Новый Город"
    assert wording.render("Fort 7", "simp_chinese") == f"{translit.hanzi('Fort')} 7"
    # Generated names have no word of another script, so they run together as ever.
    assert " " not in wording.render("Tenochtitlan Chel", "simp_chinese")


def test_latin_names_are_written_as_they_always_were() -> None:
    assert wording.render("Tenochtitlan", "russian") == "Теночтитлан"
    assert wording.render("Tenochtitlan", "japanese") == "テノチティトラン"
    assert wording.render("Sacha-p-qulla", "russian") == translit.cyrillic("Sacha-p-qulla")
    assert not translit.kept_as_typed("Ça")


def test_edits_belong_to_a_land_and_the_land_is_part_of_the_id() -> None:
    with pytest.raises(CustomError, match="belong to a land"):
        _ = customs.edits({"rnw_loc_00001": "iron"}, {})
    here = customs.edits({"rnw_loc_00001": "iron"}, {}, "landone")
    there = customs.edits({"rnw_loc_00001": "iron"}, {}, "landtwo")
    assert here.land == "landone"
    assert here.id != there.id
    assert customs.parse_edits(here.dump()) == here
    assert customs.edits({}, {}, "landone").land == ""
    assert not customs.edits({}, {})


@pytest.mark.parametrize(
    "data",
    [
        b'{"format": 1, "materials": {"a": "iron"}}',
        b'{"format": 1, "materials": {"a": "iron"}, "land": 5}',
        b'{"format": 1, "materials": {"a": "iron"}, "land": "a b"}',
    ],
)
def test_edits_without_a_usable_land_are_refused(data: bytes) -> None:
    with pytest.raises(CustomError):
        _ = customs.parse_edits(data)
