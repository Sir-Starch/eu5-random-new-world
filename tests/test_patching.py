"""Marks written into a finished world's own files (``rnw.app.patching``), on synthetic worlds."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest

from rnw import __version__, customs, epoch
from rnw.app import library, patching, service
from rnw.app.discovery import GameInstall, Profile
from rnw.app.service import Request
from rnw.app.worldcode import customised, decode, encode, new_code
from rnw.atlas import JSON_FILE, LABELS_FILE
from rnw.atlas import to_files as atlas_files
from rnw.bundle import COVER_COPY
from rnw.customs import EDITS_FILE, Customs, NameLists
from rnw.eu5_atlas import build_atlas
from rnw.eu5_lobby import SCRIPTED_GUI_FILE
from rnw.eu5_nw_export import mod_metadata
from rnw.messages import Said
from rnw.pictures import TERRA_INCOGNITA, center_column, tagged, thumbnail
from rnw.png import COLOR_RGB, encode_png
from rnw.pngread import read_rgb
from rnw.record import manifest_digest, output_entries
from rnw.settings import canonical_json, run_spec, spec_digest
from tests.fakes import synthetic_world, write_bundle_record
from tests.test_service import _png  # pyright: ignore[reportPrivateUsage]

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from rnw.settings import Settings
    from rnw.worldname import Label

# What the synthetic world draws for its two ordinary land locations and the one place it holds.
DRAWN = {"rnw_loc_1": "goods_gold", "rnw_loc_2": "maize"}
PLACE = "rnw_loc_2"
BOM = b"\xef\xbb\xbf"


class PatchableExport:
    """Writes what the real export writes that a patch reads: the templates, the metadata and
    picture, the atlas, the report that lists every file, the player's documents."""

    def __init__(self, place: str | None = None) -> None:
        self.place: str | None = place

    def __call__(  # noqa: PLR0913
        self,
        game_dir: Path,
        output: Path,
        *,
        seed: int,
        settings: object,
        accept_build: str | None = None,
        settings_file: str | None = None,
        replace: bool = False,
        check_memory: bool = True,
        progress: object = None,
        world_code: str | None = None,
        world_label: Label | None = None,
        land_mask: object = None,
        regional_masks: object = None,
        cache_dir: object = None,
        customs: Customs | None = None,
    ) -> dict[str, object]:
        del settings_file, accept_build, replace, check_memory, progress, land_mask, cache_dir
        del regional_masks
        assert world_label is not None
        held = customs or Customs()
        built = cast("Settings", settings)
        marks = dict(held.edits.materials)
        name = output.name
        mod = output / name
        spec = run_spec(seed, built)
        for relative, data in {
            "in_game/map_data/location_templates.txt": BOM + _templates(marks).encode(),
            ".metadata/metadata.json": mod_metadata(
                name, world_label.title, world_code, scenario=built.new_world.scenario
            ),
            "seed.txt": str(seed).encode(),
        }.items():
            (mod / relative).parent.mkdir(parents=True, exist_ok=True)
            _ = (mod / relative).write_bytes(data)
        for root in (mod, output / COVER_COPY):
            (root / SCRIPTED_GUI_FILE).parent.mkdir(parents=True, exist_ok=True)
            _ = (root / SCRIPTED_GUI_FILE).write_text("cover", encoding="utf-8")
        hidden = _png(TERRA_INCOGNITA)
        _ = (output / "preview.png").write_bytes(_png((96, 160, 72)))
        _ = (output / "preview_hidden.png").write_bytes(hidden)
        covered = read_rgb(output / "preview_hidden.png")
        picture = encode_png(
            tagged(thumbnail(covered, center_column(covered)), world_label.tag),
            color_type=COLOR_RGB,
            compression="zlib",
        )
        _ = (mod / ".metadata/thumbnail.png").write_bytes(picture)
        _ = (output / "settings.json").write_bytes(canonical_json(spec["settings"]).encode())
        for file, document in (("name_lists.json", held.names), (EDITS_FILE, held.edits)):
            if document:
                _ = (output / file).write_bytes(document.dump())
        record = write_bundle_record(
            output, game_dir, seed=seed, preset="continents", code=world_code
        )
        world, plan, biomes, natives, mask = synthetic_world()
        raw = list(biomes.raw_material)
        for index, cell in enumerate(plan.cells):
            raw[index] = marks.get(cell.key, raw[index])
        document, labels = atlas_files(
            build_atlas(
                world=world,
                plan=plan,
                biomes=dataclasses.replace(biomes, raw_material=tuple(raw)),
                natives=natives,
                mask=mask,
                development={"rnw_loc_1": 12500, "rnw_loc_2": 3250},
                step=1,
                margin=10,
            )
        )
        _ = (output / JSON_FILE).write_bytes(document)
        _ = (output / LABELS_FILE).write_bytes(labels)
        files = cast("list[dict[str, object]]", record["files"])
        files.extend(
            {
                "path": file,
                "size": (output / file).stat().st_size,
                "sha256": hashlib.sha256((output / file).read_bytes()).hexdigest(),
            }
            for file in (
                "preview.png",
                "preview_hidden.png",
                "settings.json",
                JSON_FILE,
                LABELS_FILE,
            )
        )
        made = dict(cast("dict[str, object]", record["record"]))
        made |= {"release": __version__, "algorithm": built.algorithm, "settings": spec["settings"]}
        report: dict[str, object] = {
            "schema": 1,
            "status": "NOT GAME VALIDATED",
            "mod": name,
            "title": world_label.title,
            "spec": spec,
            "spec_sha256": spec_digest(spec),
            "record": made,
            "build": {},
            "inputs": [],
            "files": files,
            "canvas": {},
            "generated": {},
            "invariants": {},
            "text_stats": {
                "exceptional_places": {}
                if self.place is None
                else {"rnw_great_silver_lode": self.place}
            },
            **(
                {
                    "custom": {
                        "name_list_names": 0,
                        "marked_locations": len(marks),
                        **({"drawn": {key: DRAWN[key] for key in marks}} if marks else {}),
                    }
                }
                if held
                else {}
            ),
        }
        keys = ("schema", "status", "spec_sha256", "record", "build", "inputs", "files")
        _ = (output / "manifest.json").write_bytes(
            canonical_json({key: report[key] for key in keys}).encode()
        )
        _ = (output / "report.json").write_bytes(canonical_json(report).encode())
        return report


def _templates(marks: Mapping[str, str]) -> str:
    first = marks.get("rnw_loc_1", DRAWN["rnw_loc_1"])
    second = marks.get("rnw_loc_2", DRAWN["rnw_loc_2"])
    head = "{ topography = %s vegetation = %s climate = %s raw_material = %s%s }"
    lines = (
        "rnw_loc_1 = " + head % ("mountains", "jungle", "tropical", first, ""),
        "rnw_loc_2 = " + head % ("flatland", "grasslands", "arctic", second, " modifier = rnw_x"),
        "rnw_loc_3 = { topography = hills vegetation = sparse climate = arctic }",
    )
    return "\n".join(lines) + "\n"


def _report(data: Path, world: library.World) -> dict[str, object]:
    path = library.folder(data, world) / "report.json"
    return cast("dict[str, object]", json.loads(path.read_text(encoding="utf-8")))


def _said(error: pytest.ExceptionInfo[patching.PatchError]) -> str:
    said = cast("object", error.value.args[0])
    assert isinstance(said, Said)
    return said.key


def _edits(marks: Mapping[str, str]) -> customs.Edits:
    return customs.edits(dict(marks), {}, "landkey")


def _first(
    tmp_path: Path, *, install: bool = False, place: str | None = None
) -> tuple[library.World, Request]:
    profile = tmp_path / "profile"
    profile.mkdir(exist_ok=True)
    request = Request(
        game=GameInstall(tmp_path / "game", None, "26043558"),
        code=new_code("continents", 4242),
        data=tmp_path / "data",
        profile=Profile(profile, "linux", has_mods=False),
        install=install,
    )
    world = service.generate(request, exporter=PatchableExport(place)).world
    return world, request


def _version(request: Request, parent: library.World, marks: Mapping[str, str]) -> Request:
    edits = _edits(marks)
    return replace(
        request,
        code=customised(decode(parent.code), edits=edits.id),
        parent=parent.id,
        part="edits",
        customs=Customs(NameLists(), edits),
        algorithm=epoch.CURRENT,
        install=False,
    )


def _tree(data: Path, world: library.World) -> dict[str, str]:
    """Every file of the world's folder by its path, without the record that holds the time."""
    root = library.folder(data, world)
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.name != library.RECORD
    }


def test_a_mark_is_written_into_the_template_the_atlas_and_the_bookkeeping(tmp_path: Path) -> None:
    parent, request = _first(tmp_path)
    child = service.patch(_version(request, parent, {"rnw_loc_1": "iron"})).world
    assert child.id != parent.id
    assert (child.parent, child.part, child.seed) == (parent.id, "edits", parent.seed)
    folder = library.folder(request.data, child)
    text = (folder / child.folder / "in_game/map_data/location_templates.txt").read_bytes()
    assert text.startswith(BOM)
    assert text.decode("utf-8-sig") == _templates({"rnw_loc_1": "iron"})
    atlas = library.atlas(request.data, child)
    assert atlas is not None
    words = [
        atlas.word("material", number) if number >= 0 else ""
        for number in cast("list[int]", atlas.material.tolist())
    ]
    assert words == ["", "iron", "maize", "", "", ""]
    # The words are the sorted materials the world has; a cell with none stays -1.
    assert atlas.vocabulary["material"] == ("iron", "maize")
    assert cast("list[int]", atlas.material.tolist()) == [-1, 0, 1, -1, -1, -1]
    report = _report(request.data, child)
    assert report["custom"] == {
        "name_list_names": 0,
        "marked_locations": 1,
        "renamed_places": 0,
        "drawn": {"rnw_loc_1": "goods_gold"},
    }
    assert report["mod"] == child.folder
    assert child.record is not None
    assert child.record.code == child.code
    assert child.record.release == __version__
    entries = output_entries(cast("list[dict[str, object]]", report["files"]), child.folder)
    assert child.record.output_sha256 == manifest_digest(entries)
    assert library.exported_outputs(request.data, child) == entries
    for path, digest in entries.items():
        assert hashlib.sha256((folder / child.folder / path).read_bytes()).hexdigest() == digest
    assert child.code in (folder / child.folder / ".metadata/metadata.json").read_text("utf-8-sig")
    assert library.custom_edits(request.data, child) == _edits({"rnw_loc_1": "iron"})


def test_marks_taken_back_and_made_again_give_the_same_world_to_the_byte(tmp_path: Path) -> None:
    parent, request = _first(tmp_path)
    first = service.patch(_version(request, parent, {"rnw_loc_1": "iron"})).world
    before = _tree(request.data, first)
    second = service.patch(_version(request, first, {"rnw_loc_1": "copper"})).world
    assert second.id != first.id
    again = service.patch(_version(request, second, {"rnw_loc_1": "iron"})).world
    assert again.id == first.id
    assert _tree(request.data, again) == before


def test_taking_a_mark_back_restores_the_drawn_material_from_the_report(tmp_path: Path) -> None:
    parent, request = _first(tmp_path)
    marked = service.patch(_version(request, parent, {"rnw_loc_1": "iron"})).world
    other = service.patch(_version(request, marked, {"rnw_loc_1": "iron", "rnw_loc_2": "tin"}))
    report = _report(request.data, other.world)
    assert patching.drawn_materials(report) == DRAWN
    held = Customs(NameLists(), _edits({"rnw_loc_1": "iron", "rnw_loc_2": "tin"}))
    wanted = Customs()
    assert (
        patching.problem(request.data, other.world, profile=None, held=held, wanted=wanted) is None
    )
    back = service.patch(_version(request, other.world, {"rnw_loc_1": "iron"})).world
    folder = library.folder(request.data, back)
    text = (folder / back.folder / "in_game/map_data/location_templates.txt").read_text("utf-8-sig")
    assert text == _templates({"rnw_loc_1": "iron"})
    assert patching.drawn_materials(_report(request.data, back)) == {"rnw_loc_1": "goods_gold"}


def test_a_mark_on_a_place_a_rename_and_files_changed_since_are_refused_with_the_reason(
    tmp_path: Path,
) -> None:
    parent, request = _first(tmp_path, place=PLACE)
    held = Customs()
    said = patching.problem(
        request.data, parent, profile=None, held=held, wanted=Customs(edits=_edits({PLACE: "iron"}))
    )
    assert said is not None
    assert said.key == "custom.place_marked"
    assert said.values["place"] == PLACE
    renamed = Customs(edits=customs.edits({}, {"rnw_loc_1": "Nombre"}, "landkey"))
    said = patching.problem(request.data, parent, profile=None, held=held, wanted=renamed)
    assert said is not None
    assert said.key == "patch.names"
    with pytest.raises(patching.PatchError) as error:
        _ = service.patch(_version(request, parent, {PLACE: "iron"}))
    assert str(error.value).startswith("1 marks are on special resource locations")
    folders = sorted(path.name for path in (request.data / "generated").iterdir())
    assert folders == [library.folder(request.data, parent).name]
    seed = library.folder(request.data, parent) / parent.folder / "seed.txt"
    _ = seed.write_text("changed", "utf-8")
    with pytest.raises(patching.PatchError) as error:
        _ = service.patch(_version(request, parent, {"rnw_loc_1": "iron"}))
    assert _said(error) == "patch.changed"
    assert sorted(path.name for path in (request.data / "generated").iterdir()) == folders


def test_marks_on_a_wasteland_or_a_place_the_world_lacks_are_refused(tmp_path: Path) -> None:
    parent, request = _first(tmp_path)
    for key in ("rnw_loc_3", "rnw_loc_99"):
        with pytest.raises(patching.PatchError) as error:
            _ = service.patch(_version(request, parent, {key: "iron"}))
        assert _said(error) == "custom.marks_elsewhere"


def test_a_world_of_another_release_can_only_be_made_again(tmp_path: Path) -> None:
    parent, request = _first(tmp_path)
    assert parent.record is not None
    older = replace(parent, record=replace(parent.record, release="0.0.1"))
    library.save(request.data, older)
    said = patching.problem(
        request.data,
        older,
        profile=None,
        held=Customs(),
        wanted=Customs(edits=_edits({"rnw_loc_1": "iron"})),
    )
    assert said is not None
    assert said.key == "patch.build"


def test_a_marked_world_that_did_not_keep_its_drawn_resources_can_only_be_made_again(
    tmp_path: Path,
) -> None:
    """A world marked before the report held the resources the generator drew chose its places over
    the marked ones: any change to its marks, not only taking one back, needs a rebuild."""
    parent, request = _first(tmp_path)
    marked = service.patch(_version(request, parent, {"rnw_loc_1": "iron"})).world
    path = library.folder(request.data, marked) / "report.json"
    report = _report(request.data, marked)
    custom = cast("dict[str, object]", report["custom"])
    del custom["drawn"]
    _ = path.write_text(json.dumps(report), encoding="utf-8")
    held = Customs(edits=_edits({"rnw_loc_1": "iron"}))
    for marks in ({"rnw_loc_1": "iron", "rnw_loc_2": "tin"}, {}):
        said = patching.problem(
            request.data, marked, profile=None, held=held, wanted=Customs(edits=_edits(marks))
        )
        assert said is not None
        assert said.key == "patch.old"
    with pytest.raises(patching.PatchError) as error:
        _ = service.patch(_version(request, marked, {"rnw_loc_1": "iron", "rnw_loc_2": "tin"}))
    assert _said(error) == "patch.old"


def test_a_world_in_the_game_is_patched_from_its_installed_mod_in_a_covered_state(
    tmp_path: Path,
) -> None:
    parent, request = _first(tmp_path, install=True)
    profile = request.profile
    assert profile is not None
    assert library.kept(request.data, parent) is None
    installed = library.installed(profile.directory, parent)
    assert installed is not None
    library.show(request.data, parent, installed, shown=True)
    assert not (installed / SCRIPTED_GUI_FILE).exists()
    child = service.patch(replace(_version(request, parent, {"rnw_loc_1": "iron"}), install=True))
    assert child.installed is not None
    assert (child.installed / SCRIPTED_GUI_FILE).is_file()
    text = (child.installed / "in_game/map_data/location_templates.txt").read_text("utf-8-sig")
    assert text == _templates({"rnw_loc_1": "iron"})


def test_an_unchanged_set_of_marks_is_not_a_version(tmp_path: Path) -> None:
    parent, request = _first(tmp_path)
    with pytest.raises(patching.PatchError) as error:
        _ = service.patch(replace(request, parent=parent.id, part="edits", algorithm=epoch.CURRENT))
    assert _said(error) == "patch.same"
    assert encode(request.code) == parent.code
