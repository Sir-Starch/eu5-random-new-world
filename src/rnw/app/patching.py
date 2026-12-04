"""The marks of a finished world written into its files, without making the world again.

A world's raw materials are read by very little of what the generator writes: one line of a
location's template, the atlas the window draws, and the choice of the five exceptional places,
which is made over the materials as the resources drew them (``rnw.custom_plan``). The peoples, the
countries, their history and every text are placed by climate, vegetation and relief. Compared
file by file, a world made with eight marks differs from the same world made without them in that
one template file, the atlas and the world's own bookkeeping, and in nothing else.

So a mark is applied to the files of the world it is made on: the marked locations' templates and
atlas entries are rewritten, and the world's identity (its id, name, picture, record and manifest)
is written as the export writes it for the new code. The result is the world the export makes from
that code, file for file, which is what ``rnw verify-world``, a world file and the mod's recovery
receipt all rely on; it takes seconds instead of minutes. A draft that is more than marks (a rename
is written into the chronicle texts of every language), a world whose files are not the ones it
was made with and one made by another release are refused with the reason, and are made again.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

from rnw import __version__
from rnw.app import install, library
from rnw.app.worldcode import WorldCode, encode
from rnw.artifacts import sha256, staged
from rnw.atlas import JSON_FILE as ATLAS_JSON
from rnw.atlas import KINDS
from rnw.bundle import COVER_COPY
from rnw.customs import EDITS_FILE, Customs
from rnw.eu5_nw_export import (
    _set_field,  # pyright: ignore[reportPrivateUsage]
    mod_metadata,
)
from rnw.messages import say
from rnw.pictures import center_column, tagged, thumbnail
from rnw.png import COLOR_RGB, encode_png
from rnw.pngread import read_rgb
from rnw.record import METADATA_DIR, Record, manifest_digest, output_entries
from rnw.settings import canonical_json, run_spec, spec_digest

if TYPE_CHECKING:
    from collections.abc import Mapping

    from rnw.app.library import World
    from rnw.messages import Said

REPORT: Final[str] = "report.json"
SETTINGS_FILE: Final[str] = "settings.json"
MANIFEST_KEYS: Final[tuple[str, ...]] = (
    "schema",
    "status",
    "spec_sha256",
    "record",
    "build",
    "inputs",
    "files",
)
TEMPLATES: Final[str] = "in_game/map_data/location_templates.txt"
_RECEIPT: Final[str] = ".metadata/rnw-library"
_LINE: Final[re.Pattern[str]] = re.compile(r"(\S+) = (\{.*\})")
_FIELD: Final[re.Pattern[str]] = re.compile(r"\braw_material\s*=\s*([A-Za-z_]+)")
_BOM: Final[bytes] = b"\xef\xbb\xbf"


class PatchError(ValueError):
    """Why a world cannot take its marks by patch; the message says so in words
    (``rnw.messages.say``), for the window to show beside the choice."""


@dataclass(frozen=True, slots=True)
class Patch:
    """A world made by patch: its record of how it was made, its report, and the mod's folder."""

    world: World
    report: dict[str, object]
    mod: Path


def _report(bundle: Path) -> dict[str, object]:
    try:
        found = cast("object", json.loads((bundle / REPORT).read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        raise PatchError(say("patch.gone")) from error
    if not isinstance(found, dict):
        raise PatchError(say("patch.gone"))
    return cast("dict[str, object]", found)


def _section(report: Mapping[str, object], name: str) -> dict[str, object]:
    found = report.get(name)
    return cast("dict[str, object]", found) if isinstance(found, dict) else {}


def drawn_materials(report: Mapping[str, object]) -> dict[str, str]:
    """The materials the marked locations of a world were drawn with, from its report."""
    found = _section(_section(report, "custom"), "drawn")
    return {key: str(value) for key, value in found.items()}


def held_places(report: Mapping[str, object]) -> set[str]:
    """The locations that hold one of the world's exceptional resource places."""
    found = _section(_section(report, "text_stats"), "exceptional_places")
    return {str(key) for key in found.values()}


def source_mod(data: Path, world: World, profile: Path | None) -> Path | None:
    """The folder of the world's mod to patch: the one kept beside the generator, or the one in
    the game."""
    return library.kept(data, world) or library.installed(profile, world)


def _changes(held: Customs, wanted: Customs) -> dict[str, str | None]:
    """The locations whose mark differs between two sets of customs, with the new mark or None."""
    old, new = dict(held.edits.materials), dict(wanted.edits.materials)
    return {
        key: new.get(key) for key in sorted(old.keys() | new.keys()) if old.get(key) != new.get(key)
    }


@lru_cache(maxsize=16)
def _facts(path: str, modified: int, size: int) -> tuple[dict[str, str], frozenset[str]]:
    """What a report says that a patch needs: the drawn materials and the locations of the
    exceptional places. Read once for as long as the file stays as it is."""
    del modified, size
    found = _report(Path(path).parent)
    return drawn_materials(found), frozenset(held_places(found))


def facts(bundle: Path) -> tuple[dict[str, str], frozenset[str]]:
    """The drawn materials and held places of the world whose folder is ``bundle``."""
    try:
        stat = (bundle / REPORT).stat()
    except OSError as error:
        raise PatchError(say("patch.gone")) from error
    return _facts(str(bundle / REPORT), stat.st_mtime_ns, stat.st_size)


def problem(  # noqa: PLR0911 - one answer for each reason a patch is not possible
    data: Path, world: World, *, profile: Path | None, held: Customs, wanted: Customs
) -> Said | None:
    """Why ``world``, made with ``held``, cannot take ``wanted`` by patch, in words; None when it
    can. Reads the world's report and finds its mod, not the mod's files."""
    if world.record is None or world.record.release != __version__:
        return say("patch.build")
    if wanted.names != held.names or wanted.edits.names != held.edits.names:
        return say("patch.names")
    if source_mod(data, world, profile) is None:
        return say("patch.gone")
    try:
        drawn, places = facts(library.folder(data, world))
    except PatchError as error:
        return cast("Said", error.args[0])
    if any(key not in drawn for key, _ in held.edits.materials):
        return say("patch.old")
    locked = sorted(_changes(held, wanted).keys() & places)
    if locked:
        return say("custom.place_marked", count=len(locked), place=locked[0])
    return None


def apply(  # noqa: PLR0913 - the world, what it takes, and the version it becomes
    data: Path,
    world: World,
    *,
    profile: Path | None,
    code: WorldCode,
    algorithm: int,
    held: Customs,
    customs: Customs,
    made: World,
) -> Patch:
    """Write ``made``, the version of ``world`` whose code names the marks of ``customs``, into its
    folder in the library as the export would write it.

    ``held`` is what ``world`` was made with and ``made`` the world record the version is to have,
    before its record of how it was made. Raises ``PatchError`` when the world cannot take the
    marks, and leaves the library as it was.
    """
    if made.id == world.id:
        raise PatchError(say("patch.same"))
    reason = problem(data, world, profile=profile, held=held, wanted=customs)
    if reason is not None:
        raise PatchError(reason)
    source = source_mod(data, world, profile)
    if source is None:
        raise PatchError(say("patch.gone"))
    bundle, output = library.folder(data, world), library.folder(data, made)
    report = _report(bundle)
    with staged(output) as stage:
        written = _write(stage, bundle, source, world, made, report, held, customs, code, algorithm)
    return Patch(
        replace(made, record=Record.from_json(written["record"])), written, output / made.folder
    )


def _write(  # noqa: PLR0913, PLR0917 - every file of the world that a mark reaches
    stage: Path,
    bundle: Path,
    source: Path,
    world: World,
    made: World,
    report: dict[str, object],
    held: Customs,
    customs: Customs,
    code: WorldCode,
    algorithm: int,
) -> dict[str, object]:
    old, name = world.folder, made.folder
    for item in sorted(bundle.iterdir()):
        if item.name in {old, library.RECORD}:
            continue
        if item.is_dir():
            _ = shutil.copytree(item, stage / item.name, symlinks=True)
        else:
            _ = shutil.copy2(item, stage / item.name)
    mod = stage / name
    _ = shutil.copytree(source, mod, symlinks=True)
    shutil.rmtree(mod / _RECEIPT, ignore_errors=True)
    _cover(stage / COVER_COPY, mod)
    _require_intact(mod, report, old)

    drawn = drawn_materials(report)
    new_marks = dict(customs.edits.materials)
    targets = {key: material or drawn[key] for key, material in _changes(held, customs).items()}
    atlas = _atlas((stage / ATLAS_JSON).read_bytes(), targets, new_marks)
    before = _templates(mod / TEMPLATES, targets, dict(held.edits.materials))
    made_drawn = {key: drawn[key] if key in drawn else before[key] for key in new_marks}

    settings = code.settings(algorithm=algorithm)
    spec = run_spec(code.seed, settings)
    named = library.label(made)
    changed: dict[str, bytes] = {
        f"{name}/{TEMPLATES}": (mod / TEMPLATES).read_bytes(),
        f"{name}/{install.METADATA}": mod_metadata(
            name, named.title, encode(code), scenario=settings.new_world.scenario
        ),
        f"{name}/{library.THUMBNAIL}": _thumbnail(stage / library.PREVIEW_HIDDEN, named.tag),
        ATLAS_JSON: atlas,
        SETTINGS_FILE: canonical_json(spec["settings"]).encode(),
    }
    (stage / EDITS_FILE).unlink(missing_ok=True)
    if customs.edits:
        changed[EDITS_FILE] = customs.edits.dump()
    for relative, data in changed.items():
        inside = relative.startswith(f"{name}/")
        target = (mod if inside else stage) / (
            relative.removeprefix(f"{name}/") if inside else relative
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = target.write_bytes(data)

    files = _files(report, old, name, changed)
    entries = output_entries(files, name)
    record = replace(
        Record.from_json(report["record"]),
        code=encode(code),
        settings=cast("dict[str, object]", spec["settings"]),
        output_sha256=manifest_digest(entries),
        output_count=len(entries),
    )
    made_report = dict(report)
    made_report.update(
        mod=name,
        title=named.title,
        spec=spec,
        spec_sha256=spec_digest(spec),
        record=record.to_json(),
        files=files,
    )
    if customs:
        made_report["custom"] = {
            "name_list_names": sum(len(names) for _, names in customs.names.lists),
            "marked_locations": len(new_marks),
            "renamed_places": len(customs.edits.names),
            **({"drawn": made_drawn} if new_marks else {}),
        }
    else:
        _ = made_report.pop("custom", None)
    manifest = {key: made_report[key] for key in MANIFEST_KEYS}
    _ = (stage / library.MANIFEST).write_bytes(canonical_json(manifest).encode())
    _ = (stage / REPORT).write_bytes(canonical_json(made_report).encode())
    return made_report


def _cover(copy: Path, mod: Path) -> None:
    """Put the files that cover the New World at country selection into the mod, as the export
    wrote them (a world shown before it is played has them taken out)."""
    for path in sorted(item for item in copy.rglob("*") if item.is_file()):
        target = mod / path.relative_to(copy)
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.copy2(path, target)


def _require_intact(mod: Path, report: Mapping[str, object], folder: str) -> None:
    """The mod holds the files its manifest lists and no others (but ``.metadata``), unchanged."""
    expected = output_entries(cast("list[dict[str, object]]", report["files"]), folder)
    found = {
        path.relative_to(mod).as_posix(): path
        for path in mod.rglob("*")
        if path.is_file() and not path.relative_to(mod).as_posix().startswith(METADATA_DIR)
    }
    if found.keys() != expected.keys() or any(
        sha256(found[relative].read_bytes()) != digest for relative, digest in expected.items()
    ):
        raise PatchError(say("patch.changed"))


def _templates(path: Path, targets: Mapping[str, str], marked: Mapping[str, str]) -> dict[str, str]:
    """Set the raw material of each location of ``targets`` in the templates file, as the export
    writes a template's field; the materials the locations had are returned.

    A location that was marked must carry its mark: a file that does not is not the world's."""
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)
    before: dict[str, str] = {}
    for number, line in enumerate(lines):
        body = line.rstrip("\r\n")
        found = _LINE.fullmatch(body)
        if found is None or found.group(1) not in targets:
            continue
        key = found.group(1)
        held = _FIELD.search(found.group(2))
        if held is None or key in before:
            raise PatchError(say("patch.changed"))
        before[key] = held.group(1)
        lines[number] = (
            f"{key} = {_set_field(found.group(2), 'raw_material', targets[key])}"
            + line[len(body) :]
        )
    if before.keys() != targets.keys() or any(
        before[key] != material for key, material in marked.items() if key in before
    ):
        raise PatchError(say("patch.changed"))
    _ = path.write_bytes((_BOM if raw.startswith(_BOM) else b"") + "".join(lines).encode("utf-8"))
    return before


def _atlas(raw: bytes, targets: Mapping[str, str], marks: Mapping[str, str]) -> bytes:
    """The atlas with the materials of ``targets``: its material column and the words it indexes,
    which are the sorted materials the world has, as the export writes them."""
    document = cast("dict[str, object]", json.loads(raw))
    columns = cast("dict[str, list[object]]", document["locations"])
    vocabulary = cast("dict[str, list[str]]", document["vocabulary"])

    def dump(value: object) -> bytes:
        text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
        return text.encode("ascii")

    if dump(document) != raw:
        raise PatchError(say("patch.changed"))
    words = vocabulary["material"]
    values: list[str | None] = [
        words[index] if index >= 0 else None for index in cast("list[int]", columns["material"])
    ]
    position = {str(key): number for number, key in enumerate(columns["key"])}
    land = KINDS.index("land")
    elsewhere = sorted(
        key for key in marks if key not in position or columns["kind"][position[key]] != land
    )
    if elsewhere:
        raise PatchError(say("custom.marks_elsewhere", count=len(elsewhere), place=elsewhere[0]))
    if not targets.keys() <= position.keys():
        raise PatchError(say("patch.changed"))
    for key, material in targets.items():
        values[position[key]] = material
    names = sorted({value for value in values if value is not None})
    index = {word: number for number, word in enumerate(names)}
    vocabulary["material"] = names
    columns["material"] = [-1 if value is None else index[value] for value in values]
    return dump(document)


def _thumbnail(hidden: Path, tag: str) -> bytes:
    """The mod's picture in the game's list: the covered preview with the world's tag."""
    covered = read_rgb(hidden)
    square = tagged(thumbnail(covered, center_column(covered)), tag)
    return encode_png(square, color_type=COLOR_RGB, compression="zlib")


def _files(
    report: Mapping[str, object], old: str, name: str, changed: Mapping[str, bytes]
) -> list[dict[str, object]]:
    """The export's list of written files for the new world: the paths of the mod under its new
    name, the files that changed with their new size and hash, the edits document last."""
    files: list[dict[str, object]] = []
    for item in cast("list[dict[str, object]]", report["files"]):
        path = str(item["path"])
        path = f"{name}/{path.removeprefix(f'{old}/')}" if path.startswith(f"{old}/") else path
        if path == EDITS_FILE:
            continue
        entry = dict(item, path=path)
        if path in changed:
            entry |= {"size": len(changed[path]), "sha256": sha256(changed[path])}
        files.append(entry)
    if EDITS_FILE in changed:
        data = changed[EDITS_FILE]
        files.append({"path": EDITS_FILE, "size": len(data), "sha256": sha256(data)})
    return files
