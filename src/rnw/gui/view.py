"""The controller's state as plain data, for a window drawn in a web view (ADR 0011).

The Tauri window knows nothing of Python: the bridge (``rnw.gui.bridge``) sends it what is here
as JSON. ``static`` is what does not change while the generator runs (the window's strings in its
language, the controls and their ranges, the world types, the layers); ``state`` is everything the
window draws now, the texts it shows already in its language; ``atlas_bundle`` is a world's atlas
as the map viewer paints it, with every layer's colours, legend and borders; ``picture`` is a
preview as a PNG data URL. Nothing here imports Qt, and nothing changes the controller.
"""

# NumPy stubs type array arithmetic and indexing as Any.
# pyright: reportAny=false

from __future__ import annotations

import base64
import functools
import io
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

import numpy as np
from PIL import Image

from rnw import __version__, customs, epoch, history_presenter, parallel, scenarios, worldname
from rnw import atlas as atlas_module
from rnw.app import controls, custom_draft, library, quick, random_types, surroundings
from rnw.app.gamenames import game_names
from rnw.app.library import Placement
from rnw.app.worldcode import WorldCode, WorldCodeError, decode, encode
from rnw.gui import mapstyle
from rnw.gui.controller import NEW, STRAY, Controller, Phase, Task
from rnw.gui.text import (
    ERROR,
    GROUPING,
    LANGUAGE_NAMES,
    RELEASE_NOTES_URL,
    TITLE,
    control_about,
    grouped,
    language,
    table,
    text,
)
from rnw.layers import PARTS
from rnw.png import COLOR_RGB, encode_png
from rnw.settings import WORLD_TYPES, SettingsError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from numpy.typing import NDArray

    from rnw.app.library import World
    from rnw.atlas import Atlas

GIB: Final[float] = float(1 << 30)
THUMBNAIL: Final[tuple[int, int]] = (320, 160)
DESTINATIONS: Final[tuple[str, ...]] = ("library", "mod", "world")
# The tasks a world's own page reports, rather than the new-world page.
WORLD_TASKS: Final[frozenset[Task]] = frozenset(
    {Task.ADD, Task.REMOVE, Task.DELETE, Task.CHECK, Task.REROLL, Task.SEND, Task.COPY, Task.UNDO}
)
GENERATING: Final[frozenset[Task]] = frozenset({Task.GENERATE, Task.QUEUE, Task.CANDIDATES})


@dataclass(slots=True)
class Choices:
    """What the window chose that the controller does not keep: where a new world goes."""

    destination: str = "library"
    # World id -> the result of its last action, said under its page until another is shown.
    told: dict[str, str] = field(default_factory=dict)


def control_name(controller: Controller, control: controls.Control) -> str:
    if control.key in controls.BY_KEY:
        return text(f"control.{control.key}")
    if controller.game is not None:
        names = game_names(controller.game.directory, language(), frozenset({control.field}))
        if control.field in names:
            return names[control.field]
    return atlas_module.pretty(control.field)


def _control_info(
    control: controls.Control, default: int, *, extra: bool = False
) -> dict[str, object]:
    return {
        "key": control.key,
        "group": control.group,
        "low": control.shown(control.low),
        "high": control.shown(control.high),
        "decimals": control.decimals,
        "unit": text(f"unit.{control.unit}").strip(),
        "steps": controls.STEPS,
        "logarithmic": control.logarithmic,
        "advanced": control.field not in controls.PAGE_OPTIONS,
        "toggle": control.low == 0 and control.high == 1,
        "extra": extra,
        "family": controls.resource_family(control),
        "default": control.shown(default),
    }


def materials() -> list[dict[str, str]]:
    """The raw materials a location can be marked with, by family and in the order the Resources
    tab lists them; the precious ones last."""
    found = [
        {"key": name, "family": family, "label": text(f"control.resources.{name}")}
        for family, names in controls.RESOURCE_FAMILIES
        for name in names
    ]
    found.extend(
        {
            "key": name,
            "family": controls.PRECIOUS_FAMILY,
            "label": text(f"material.{name}"),
        }
        for name in customs.PRECIOUS_MATERIALS
    )
    return found


def static(controller: Controller) -> dict[str, object]:
    """What the window needs once: its strings, the choices it offers and their ranges."""
    return {
        "title": TITLE,
        "version": __version__,
        "release_notes_url": RELEASE_NOTES_URL,
        "language": language(),
        "languages": [{"key": key, "name": name} for key, name in LANGUAGE_NAMES.items()],
        "grouping": GROUPING.get(language(), ","),
        "strings": table(),
        "choices": [*random_types.MODES, *controls.offered_types(WORLD_TYPES)],
        "modes": list(random_types.MODES),
        "world_types": list(controls.offered_types(WORLD_TYPES)),
        "groups": list(controls.GROUPS),
        "resource_families": [
            *(family for family, _names in controls.RESOURCE_FAMILIES),
            controls.PRECIOUS_FAMILY,
        ],
        "controls": [
            _control_info(
                control,
                controller.default_value(control.key),
                extra=controls.is_extra_resource(control),
            )
            for control in controls.CONTROLS
        ],
        "quick": [
            {
                "name": item.name,
                "levels": [level.name for level in item.levels],
                "geography": item.name in controls.REAL_AMERICAS_QUICK,
                "fantasy": item.name in controls.FANTASY_TYPE_QUICK,
            }
            for item in quick.QUICK
        ],
        "budget": controls.LOCATION_BUDGET,
        "layers": list(atlas_module.LAYERS),
        "ramps": sorted(atlas_module.RAMPS),
        "bordered": sorted(atlas_module.BORDERED),
        "parts": list(PARTS),
        "destinations": list(DESTINATIONS),
        "name_limit": worldname.MAX_NAME,
        "custom_name_limit": customs.MAX_NAME_LENGTH,
        "name_kinds": list(customs.NAME_KINDS),
        "materials": materials(),
    }


def state(controller: Controller, choices: Choices) -> dict[str, object]:
    """Everything the window draws now."""
    c = controller
    generating = c.task in GENERATING
    return {
        "phase": c.phase.value,
        "task": c.task.value if c.task else None,
        "target": c.task_target,
        "busy": c.busy,
        "runs": c.runs,
        "fraction": c.fraction,
        "generating": generating and c.phase is not Phase.IDLE,
        "running": c.running_text(),
        "making": c.making_text(),
        "stages": [
            {
                "label": row.label,
                "state": row.state,
                "steps": list(row.steps),
                "done": row.done,
                "total": row.total,
            }
            for row in c.phase_rows()
        ],
        "eta": c.estimated_remaining(),
        "status": _status(c),
        "message": c.message,
        "result": (
            {"world": c.result.world.id, "seconds": round(c.result.seconds)}
            if c.result is not None
            else None
        ),
        "game": _game(c),
        "games": [str(game.directory) for game in c.games],
        "profiles": [str(profile.directory) for profile in c.profiles],
        "preferences": {
            "show_new_world": c.preferences.show_new_world,
            "language": c.preferences.language,
            "window": c.preferences.window,
            "experimental": c.preferences.experimental,
            "update_notice": c.preferences.update_notice,
            "seen_version": c.preferences.seen_version,
        },
        "update_notice": c.update_notice_pending,
        "resources": _resources(),
        "selection": c.selection,
        "library": _library(c),
        "batch": _batch(c),
        "new": _new(c, choices),
        "world": _world(c, choices),
        "stray": _stray(c),
        "candidates": _candidates(c),
        "sketch": _sketch(c),
    }


def _candidates(c: Controller) -> list[dict[str, object]]:
    """The sketched continents; ``queued`` when the world of that seed waits in the queue."""
    waiting = c.queued_candidates()
    return [
        {
            "seed": str(found.seed),
            "land": found.land_permille / 10,
            "queued": index in waiting,
            "composed": found.composed,
        }
        for index, found in enumerate(list(c.candidates))
    ]


def _sketch(c: Controller) -> dict[str, object] | None:
    """The sketches still being made: how many there are in all and, of each one not ready, how
    far it is and the number of the map it has so far (0 when it has none)."""
    sketching = c.sketching
    if sketching is None:
        return None
    pending = sketching.pending()
    return {
        "total": len(sketching.seeds),
        "composed": sketching.composed,
        "pending": [
            {
                "seed": str(seed),
                "share": round(sketching.shares.get(seed, 0.0), 3),
                "picture": sketching.pictures.get(seed, (0, None))[0],
            }
            for seed in pending
        ],
    }


def _status(c: Controller) -> str:
    match c.phase:
        case Phase.IDLE:
            return text("idle")
        case Phase.RUNNING:
            return text("running", stages=c.running_text() or "…")
        case Phase.CANCELLING:
            return text("cancelling")
        case Phase.FINISHED:
            return c.finished_line()
        case Phase.FAILED:
            return text("failed", message=c.message, report_hint=text("report_hint"))
        case Phase.CANCELLED:
            return text("cancelled")


def _game(c: Controller) -> dict[str, object]:
    game, profile = c.game, c.profile
    return {
        "found": game is not None,
        "directory": str(game.directory) if game else "",
        "build": game.build_id if game else "",
        "status": text("game_status", build=game.build_id or "?") if game else TITLE,
        "profile": str(profile.directory) if profile else "",
        "problem": text("game_missing")
        if game is None
        else text("profile_missing")
        if profile is None
        else "",
    }


def _resources() -> str:
    free = parallel.available_memory()
    threads = parallel.thread_count()
    return (
        text("resources_unknown", threads=threads)
        if free is None
        else text("resources", threads=threads, free=f"{free / GIB:.1f}")
    )


def picture_key(path: Path | None) -> str:
    """A key that changes when the picture does, so the window fetches it again."""
    if path is None:
        return ""
    try:
        status = path.stat()
    except OSError:
        return ""
    return f"{path.name}:{status.st_mtime_ns}:{status.st_size}"


def atlas_revision(controller: Controller, world: World) -> str:
    stamp = library.atlas_stamp(controller.data, world)
    return repr(stamp[1:]) if stamp else ""


def _library(c: Controller) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for world, depth in c.listed():
        placement = c.placement(world)
        entries.append(
            {
                "kind": "world",
                "id": world.id,
                "title": c.name(world),
                "atlas_revision": atlas_revision(c, world),
                "preset": world.preset,
                "type": _world_type(world, short=True),
                "created": world.created,
                "placement": placement.value,
                "place": text(f"list.{placement.value}"),
                "part": text(f"part.{world.part}") if world.part else "",
                "depth": depth,
                "starred": world.starred,
                "tag": world.user_tag,
                "shown": c.shown(world),
                "picture": picture_key(c.picture(world)),
            }
        )
    entries.extend(
        {
            "kind": "stray",
            "id": f"{STRAY}{stray.name}",
            "title": text("stray_name"),
            "folder": stray.name,
            "placement": Placement.IN_GAME.value,
        }
        for stray in c.strays
    )
    return entries


def _batch(c: Controller) -> str:
    """What became of the last removal or deletion of several entries."""
    if c.task not in {Task.REMOVE, Task.DELETE}:
        return ""
    if c.busy:
        return text(f"task.{c.task.value}") if c.task else ""
    if c.phase is Phase.FAILED:
        return text("task_failed", message=c.message, report_hint=text("report_hint"))
    if c.phase is Phase.FINISHED:
        return text("batch_removed" if c.task is Task.REMOVE else "batch_deleted")
    if c.phase is Phase.CANCELLED:
        return text("batch_cancelled")
    return ""


def _new(c: Controller, choices: Choices) -> dict[str, object]:
    busy = c.busy
    values: dict[str, object] = {}
    continents = c.continent_selection()
    changed = c.changed_values()
    america = continents["america"]
    keeps = america and bool(c.value("new_world.keep_geography"))
    for base in controls.CONTROLS:
        control = base.for_algorithm(c.algorithm)
        if not america or not controls.visible(
            control, c.preset, keeps=keeps, algorithm=c.algorithm
        ):
            continue
        if control.group == "fantasy" and not c.fantasy_offered():
            continue
        value = c.value(control.key)
        default = c.default_value(control.key)
        state = {
            **_value_state(control, value, default),
            "changed": control.key in c.changes,
        }
        if control.field == "wasteland_permille":
            state["help"] = control_about(control.key, c.algorithm)
        values[control.key] = state
    try:
        estimate: int | None = c.estimated_locations()
    except ValueError:
        estimate = None
    problem = c.problem()
    queue_problem = text("ready_busy") if not c.can_prepare else c.setup_problem()
    target = c.output_folder or c.world_file
    if choices.destination != "library" and target is None:
        problem = problem or text("destination_missing")
        queue_problem = queue_problem or text("destination_missing")
    hint = (
        "generation_install"
        if c.install and choices.destination == "library"
        else "generation_copy"
        if c.output_folder is not None
        else "generation_file"
        if c.world_file is not None
        else "generation_keep"
    )
    drawn = c.land_mask
    sketch_problem, editor_problem = c.sketch_problem(), c.editor_problem()
    scenario = c.scenario()
    scenario_spec = scenarios.spec_of(scenario)
    return {
        "continents": continents,
        "scenario": scenario,
        "has_scenario": c.algorithm >= epoch.DAWN_OF_DISCOVERY,
        "scenarios": [
            {
                "code": spec.code,
                "key": spec.key,
                "label": text(f"scenario.{spec.key}"),
                "year": spec.start_year,
            }
            for spec in scenarios.SCENARIOS
        ],
        "scenario_about": text(f"scenario.{scenario_spec.key}.about"),
        "scenario_warning": (
            text("scenario.mod_warning", mod=text(f"scenario.{scenario_spec.key}"))
            if scenario_spec.workshop_id is not None
            else ""
        ),
        "sea_circumnavigation": c.sea_circumnavigation(),
        "choices": [*random_types.MODES, *controls.offered_types(WORLD_TYPES, c.algorithm)],
        "regional_types": controls.offered_types(controls.REGION_TYPES, c.algorithm),
        "regions": _regions(c, continents, changed),
        "choice": c.mode or c.preset,
        "preset": c.preset,
        "mode": c.mode,
        "seed": str(c.seed),
        "code": c.code,
        "algorithm": c.algorithm,
        "algorithms": [{"epoch": number, "label": label} for number, label in c.epoch_choices()],
        "notice": c.notice,
        "values": values,
        "quick": {item.name: c.quick_level(item.name) for item in quick.QUICK},
        "changed": sum(changed.values()),
        "changed_by": changed,
        "estimate": estimate,
        "estimate_text": text("estimate", count=grouped(estimate)) if estimate is not None else "",
        "over_budget": estimate is not None and estimate > controls.LOCATION_BUDGET,
        "problem": problem,
        "hint": text(hint),
        "install": c.install,
        "destination": choices.destination,
        "target": str(target) if target is not None else "",
        "land_mask": format(drawn.id, "x") if drawn is not None else "",
        "land_mask_text": text("land_image_chosen", id=format(drawn.id, "x")) if drawn else "",
        "drawable": c.drawable_continents(),
        "drawn": {
            key: format(mask.id, "x")
            for key, mask in c.drawings().items()
            if key in c.drawable_continents()
        },
        "keeps_geography": keeps,
        "customs": _customs(c),
        "candidates_enabled": not busy and sketch_problem is None,
        "sketch_problem": sketch_problem,
        "template_enabled": not busy and editor_problem is None,
        "editor_problem": editor_problem,
        "editor_ready": [key for key in c.drawable_continents() if c.land_sheet(key) is not None],
        "preparable": c.can_prepare,
        "queue_problem": queue_problem,
        "queue": _queue(c),
        "queue_done": c.queue_done,
        "queue_failed": c.queue_failed,
        "queue_follows": c.queue_follows,
        "retry": c.phase is Phase.FAILED and c.task is Task.GENERATE,
        "retry_enabled": c.problem() is None,
    }


def _customs(c: Controller) -> dict[str, object]:
    """The player's name lists as the new-world page shows them."""
    return {
        "problem": c.customs_problem(),
        "lists": {kind: list(c.name_lists.of(kind)) for kind in customs.NAME_KINDS},
        "edits": {"marks": len(c.edits.materials), "renames": len(c.edits.names)},
        "edits_left_out": c.edits_left_out(),
    }


def _edits(c: Controller, world: World) -> dict[str, object]:
    """The marks and renames being made on ``world``: what is wrong with making them, the marks
    and names as the draft has them, which of them differ from the world's own, and the counts."""
    problem = c.edits_problem(world)
    draft = c.edit_draft(world) if problem is None else None
    if draft is None:
        return {"problem": problem or text(ERROR + "customs.gone"), "marks": {}, "names": {}}
    return {
        "problem": None,
        "marks": draft.materials,
        "names": draft.names,
        "pending": custom_draft.pending(draft),
        "counts": draft.counts(),
        "changed": draft.changed,
        # Locations that keep their resource, and why the marks cannot be written into the
        # world's files (they are then made again): None when they can.
        "places": sorted(c.held_places(world)),
        "patch_problem": c.edits_patch_problem(world) if draft.changed else None,
    }


def _regions(
    c: Controller, selection: dict[str, bool], changed: dict[str, int]
) -> dict[str, object]:
    result: dict[str, object] = {}
    for name, enabled in selection.items():
        if name == "america" or not enabled:
            continue
        settings = c.region_settings(name)
        defaults = c.region_settings(name, defaults=True)
        members = tuple(
            control.for_algorithm(c.algorithm)
            for control in controls.regional_controls(name, algorithm=c.algorithm)
            if (control.group != "fantasy" or c.fantasy_offered(name))
            and controls.type_shows(control, settings.preset)
        )
        values = {
            control.key: _value_state(
                control,
                controls.region_value(control, settings),
                controls.region_value(control, defaults),
            )
            for control in members
            if control.field not in controls.PAGE_OPTIONS
        }
        result[name] = {
            "preset": settings.preset,
            "morocco": (
                settings.morocco.value
                if settings.morocco is not None and c.scenario() == scenarios.VANILLA_CODE
                else ""
            ),
            "mamluks": settings.mamluks.value if settings.mamluks is not None else "",
            "require_asia_connection": settings.require_asia_connection,
            "require_vanilla_asia_connection": settings.require_vanilla_asia_connection,
            "iberia_connection": settings.iberia_connection,
            "has_iberia_strait": c.algorithm >= epoch.NATURAL_LINKS,
            "keep": list(settings.keep),
            "realm_options": c.african_realm_options() if name == "africa" else [],
            "realm_names": c.african_realm_names() if name == "africa" else {},
            "controls": [
                {
                    **_control_info(
                        control,
                        controls.region_value(control, defaults),
                        extra=controls.is_extra_resource(control, region=name),
                    ),
                    "label": control_name(c, control),
                    "help": control_about(control.key, c.algorithm)
                    if control.key in controls.BY_KEY
                    else "",
                }
                for control in members
                if control.field not in controls.PAGE_OPTIONS
            ],
            "values": values,
            "quick": {item.name: c.region_quick_level(name, item.name) for item in quick.QUICK},
            "changed": changed.get(name, 0),
            "reveal": bool(settings.new_world.reveal_at_start),
            "world_resources": bool(settings.new_world.world_resources),
            "has_world_resources": c.algorithm >= epoch.EXTRA_RESOURCES,
        }
    return result


def _value_state(control: controls.Control, value: int, default: int) -> dict[str, object]:
    return {
        "shown": control.shown(value),
        "position": control.position(value),
        "default": control.shown(default),
        "default_position": control.position(default),
        "changed": value != default,
    }


def queue_type(code: WorldCode) -> str:
    """The type a queued world is called by: Total Chaos for a draw, as the window and the library
    name it; otherwise its world type; a world of several continents by its continents."""
    return _continents_text(encode(code), short=True, language=language())


@functools.lru_cache(maxsize=256)
def _continents_text(code: str, *, short: bool, language: str) -> str:
    """What the world of ``code`` is called: its world type (or Total Chaos) when it generates
    America alone; with other continents, each continent, with its type unless ``short``.
    ``language`` keys the cache: the words are the window's."""
    del language
    decoded = decode(code)
    alone = text("type.chaos") if decoded.origin == "chaos" else text(f"type.{decoded.preset}")
    try:
        settings = decoded.settings()
    except SettingsError:
        return alone
    if not settings.continents.regions:
        return alone
    parts: list[str] = []
    if settings.continents.america:
        america = text("continent.america")
        if settings.new_world.keep_geography:
            parts.append(text("continent.america_real"))
        else:
            parts.append(america if short else f"{america} ({alone})")
    for region in settings.continents.regions:
        name = text(f"continent.{region.key}")
        parts.append(name if short else f"{name} ({text(f'type.{region.preset}')})")
    return ", ".join(parts)


def _world_type(world: World, *, short: bool) -> str:
    """What a world in the library is called by its continents (``_continents_text``)."""
    try:
        return _continents_text(world.code, short=short, language=language())
    except (WorldCodeError, SettingsError):
        return text(f"type.{world.preset}")


def _queue(c: Controller) -> list[dict[str, object]]:
    """The worlds in the queue: the one the thread makes now marked, a failed one with its error."""
    return [
        {
            "code": encode(job.code),
            "seed": str(job.code.seed),
            "type": queue_type(job.code),
            "running": running,
            "error": error,
        }
        for job, running, error in c.queue_entries()
    ]


def _world(c: Controller, choices: Choices) -> dict[str, object] | None:
    world = c.selected_world()
    if world is None:
        return None
    placement = c.placement(world)
    changed = c.changed_count(world)
    note = c.build_note(world)
    stamp = library.atlas_stamp(c.data, world)
    has_atlas = stamp is not None
    totals = library.cached_totals(c.data, world) if c.revealed(world) else None
    parent = c.parent_of(world)
    mod = c.profile.directory / "mod" / world.folder if c.profile is not None else None
    mine = c.task_target == world.id and c.task in WORLD_TASKS
    scenario = c.world_scenario(world)
    spec = scenarios.spec_of(scenario)
    return {
        "id": world.id,
        "name": c.name(world),
        "default_name": library.display_name(world, name=""),
        "tag": worldname.tag_of(world.id),
        "code": world.code,
        "preset": world.preset,
        "type": _world_type(world, short=False),
        "scenario": scenario,
        "scenario_label": text(f"scenario.{spec.key}")
        if spec.code != scenarios.VANILLA_CODE
        else "",
        "seed": str(world.seed),
        "custom": text("custom_some", count=changed) if changed else text("custom_none"),
        "created": world.created,
        "build": world.game_build or "?",
        "generator": world.generator,
        "reproduce": c.reproduction(world),
        "place": text("place.in_game", path=mod)
        if placement is Placement.IN_GAME
        else text("place.kept")
        if placement is Placement.KEPT
        else text("place.code_only", seconds=round(world.seconds or 120)),
        "placement": placement.value,
        "shown": c.shown(world),
        "revealed": c.revealed(world),
        "atlas": has_atlas,
        "atlas_revision": repr(stamp[1:]) if stamp else "",
        "summary": text("summary", **{key: grouped(value) for key, value in totals.items()})
        if totals is not None
        else "",
        "totals": totals,
        "notes": world.notes,
        "user_tag": world.user_tag,
        "starred": world.starred,
        "part": text(f"part.{world.part}") if world.part else "",
        "note": note,
        "advice": c.next_step(world) if placement is Placement.IN_GAME else "",
        "playset": c.playset_warnings(world) if placement is Placement.IN_GAME else [],
        "parent": parent.id if parent is not None else "",
        "parent_name": c.name(parent) if parent is not None else "",
        "picture": picture_key(c.picture(world)),
        "add_problem": c.world_problem(),
        "remove_problem": c.removal_problem(),
        "can_change": not c.busy and c.game is not None,
        "version_problem": c.version_problem(world),
        "resources_problem": c.resources_problem(world),
        "edits": _edits(c, world),
        "task": _world_task(c) if mine else None,
        "told": choices.told.get(world.id, ""),
        "compare": len(comparable_worlds(c)) >= 2,  # noqa: PLR2004 - two worlds are compared
    }


def _world_task(c: Controller) -> dict[str, object]:
    if c.busy:
        label = text(f"task.{c.task.value}") if c.task else ""
        return {
            "running": True,
            "line": f"{label} {c.running_text()}".strip(),
            "bar": c.task in {Task.ADD, Task.CHECK, Task.REROLL},
            "fraction": c.fraction,
        }
    failed = c.phase is Phase.FAILED
    return {
        "running": False,
        "line": text("task_failed", message=c.message, report_hint=text("report_hint"))
        if failed
        else "",
        "bar": False,
        "fraction": c.fraction,
        "failed": failed,
    }


def _stray(c: Controller) -> dict[str, object] | None:
    stray = c.selected_stray()
    if stray is None:
        return None
    return {
        "folder": stray.name,
        "path": str(stray),
        "about": text("stray_about", folder=stray.name),
        "remove_problem": c.removal_problem(),
    }


# -- pictures ------------------------------------------------------------------------------------


def data_url(png: bytes) -> str:
    """A PNG as a ``data:`` URL the web view shows without reading a file."""
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def picture(path: Path | None, size: tuple[int, int] | None = None) -> str:
    """A preview as a data URL, shrunk to fit ``size``; '' when there is none."""
    if path is None:
        return ""
    try:
        if size is None:
            return data_url(path.read_bytes())
        with Image.open(path) as image:
            image.thumbnail(size, Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            image.convert("RGB").save(buffer, format="PNG", optimize=False)
    except OSError:
        return ""
    return data_url(buffer.getvalue())


def array_picture(pixels: NDArray[np.uint8]) -> str:
    """An RGB array as a PNG data URL."""
    return data_url(
        encode_png(np.ascontiguousarray(pixels), color_type=COLOR_RGB, compression="zlib")
    )


# -- the atlas -----------------------------------------------------------------------------------


def _b64(array: NDArray[np.generic]) -> str:
    return base64.b64encode(np.ascontiguousarray(array).tobytes()).decode("ascii")


def runs(labels: NDArray[np.int32]) -> NDArray[np.uint32]:
    """The box's labels row by row as (label, length) pairs: a few hundred kilobytes instead of
    the megabytes of the raster, which the viewer unrolls in a moment."""
    flat = labels.reshape(-1).astype(np.int64)
    if flat.size == 0:
        return np.zeros(0, dtype=np.uint32)
    starts = np.concatenate(([0], np.flatnonzero(np.diff(flat)) + 1))
    lengths = np.diff(np.concatenate((starts, [flat.size])))
    return np.stack([flat[starts], lengths], axis=1).reshape(-1).astype("<u4")


def _hex(colour: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*colour)


def words_for(controller: Controller, found: Atlas) -> atlas_module.Words:
    """The window's words for an atlas: legend words, the game's names of the identifiers
    (regions too), names of the world in the window's language; as the classic window's."""
    return controller.words(found)


def history_data(
    reader: history_presenter.Reader,
    found: Atlas,
    shown: Callable[[object], str],
    checkpoint: Callable[[], None] = lambda: None,
) -> dict[str, object]:
    """Each country's society and each region's history, keyed as the window asks for them.

    Countries are keyed by tag; a region by the name the window shows for it (``Facts.region``,
    the ``shown`` of its name), while the reader looks it up by the name it renders itself.
    """
    countries: dict[str, object] = {}
    for country in found.countries:
        checkpoint()
        dossier = reader.dossier(country.tag)
        if dossier is not None:
            countries[country.tag] = history_presenter.encode(dossier)
    regions: dict[str, object] = {}
    for name, value in sorted({shown(value): value for value in found.regions}.items()):
        checkpoint()
        summary = reader.place(reader.name(value))
        if summary is not None:
            regions[name] = history_presenter.encode(summary)
    return {"countries": countries, "regions": regions}


def atlas_bundle(
    controller: Controller, world: World, checkpoint: Callable[[], None] = lambda: None
) -> dict[str, object] | None:
    """A revealed world's atlas as the map viewer paints and asks it; None when it has none or
    its New World is covered."""
    if not controller.revealed(world):
        return None
    found = controller.atlas(world)
    if found is None:
        return None
    checkpoint()
    started = time.perf_counter()
    words = words_for(controller, found)
    height, width = found.size

    def name(value: object) -> str:
        return mapstyle.written(value, words)

    layers: dict[str, object] = {}
    for layer in atlas_module.LAYERS:
        checkpoint()
        lens = atlas_module.lens(found, layer, words)
        layers[layer] = {
            "colours": _b64(lens.colours),
            "classes": _b64(lens.classes.astype("<i4")),
            "values": _b64(lens.values.astype("<i4")),
            "legend": [[label, _hex(colour), count] for label, colour, count in lens.legend],
            "ramp": [_hex(colour) for colour in lens.ramp],
        }
    names = [name(value) for value in found.names]
    bundle: dict[str, object] = {
        "id": world.id,
        "name": controller.name(world),
        "size": [height, width],
        "scale": found.scale,
        "cells": found.cells,
        "labels": _b64(runs(found.labels)),
        "kinds": list(atlas_module.KINDS),
        "keys": list(found.keys),
        "names": names,
        "kind": found.kinds.tolist(),
        "area": [name(value) for value in found.areas],
        "region": [name(value) for value in found.regions],
        # The places the player can rename and the keys that name them (``rnw.customs``); None
        # for a world whose atlas was made before they were recorded.
        "rename": None
        if found.provinces is None
        else {
            "province": [name(value) for value in found.provinces],
            "province_key": list(found.province_keys or ()),
            "area_key": list(found.area_keys or ()),
            "region_key": list(found.region_edit_keys or ()),
        },
        "rule": mapstyle.rules(found, words),
        "owner": found.owner.tolist(),
        "culture": found.culture.tolist(),
        "religion": found.religion.tolist(),
        "material": found.material.tolist(),
        "climate": found.climate.tolist(),
        "vegetation": found.vegetation.tolist(),
        "topography": found.topography.tolist(),
        "settlement": found.settlement.tolist(),
        "population": found.population.tolist(),
        "development": None if found.development is None else found.development.tolist(),
        "centre": found.centre.reshape(-1).tolist(),
        "vocabulary": {
            key: [words.key(word) for word in values] for key, values in found.vocabulary.items()
        },
        "precious": sorted(atlas_module.PRECIOUS),
        "raw": {key: list(values) for key, values in found.vocabulary.items()},
        "countries": [
            {
                "tag": country.tag,
                "name": atlas_module.country_name(country, words),
                "kind": country.kind,
                "color": _hex(country.color),
                "capital": country.capital,
                "culture": country.culture,
                "religion": country.religion,
                "locations": country.locations,
            }
            for country in found.countries
        ],
        "totals": atlas_module.totals(found),
        "layers": layers,
    }
    checkpoint()
    bundle.update(_surroundings(controller.surroundings(world, found)))
    checkpoint()
    reader = controller.history_reader(world)
    bundle["history"] = (
        history_data(reader, found, name, checkpoint)
        if reader is not None and found.history is not None
        else None
    )
    bundle["seconds"] = round(time.perf_counter() - started, 3)
    return bundle


def _surroundings(found: surroundings.Surroundings) -> dict[str, object]:
    """The lands kept from the game under the box (runs like the labels': 1 kept, 0 not) and the
    continent of each location with the window's names of the continents."""
    return {
        "kept": None if found.kept is None else _b64(runs(found.kept.astype(np.int32))),
        "continent": found.continent.tolist(),
        "continents": [text(f"continent.{key}") for key in surroundings.CONTINENTS],
    }


def comparable_worlds(controller: Controller) -> list[World]:
    """List eligible files without decoding every map and evicting the active world's cache."""
    return [
        world
        for world in controller.worlds
        if controller.revealed(world) and library.atlas_stamp(controller.data, world) is not None
    ]


def compare_list(controller: Controller) -> list[dict[str, str]]:
    """The worlds whose maps may be compared: revealed, with an atlas."""
    return [
        {"id": world.id, "name": controller.name(world)} for world in comparable_worlds(controller)
    ]


def world_folder(controller: Controller, world: World) -> Path:
    """Where the world's mod is: in the game, or beside the generator."""
    if controller.placement(world) is Placement.IN_GAME and controller.profile is not None:
        return controller.profile.directory / "mod" / world.folder
    return controller.data / "generated" / world.folder


def selection_of(controller: Controller, key: str) -> str:
    """``key`` when it names the new-world page, a world or a stray; else the new-world page."""
    if key == NEW or any(world.id == key for world in controller.worlds):
        return key
    if key.startswith(STRAY) and any(f"{STRAY}{s.name}" == key for s in controller.strays):
        return key
    return NEW


def library_picture(controller: Controller, world_id: str) -> Path | None:
    """The preview the library shows for a world, covered unless it may be shown."""
    world = next((item for item in controller.worlds if item.id == world_id), None)
    return controller.picture(world) if world is not None else None
