"""Making worlds for a player, and adding them to the game or taking them out again.

``generate`` is what the window's Generate button calls (and ``rnw world``): it runs the
export for a world code into the world's own folder in the generator's data, records the
world in the library and, when asked, adds it to the game. Every world is a mod of its own
(``rnw.app.library``), so a new world never replaces another; what to keep is the
player's choice. Progress and cancel come from ``rnw.progress``.
"""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Final, Protocol, cast

from rnw import __version__, epoch, landarea, scenarios, worldname
from rnw.app import estimates, exchange, install, library, logs, patching, playset, recovery
from rnw.app.paths import workspace
from rnw.app.worldcode import decode, encode
from rnw.customs import Customs, Edits, NameLists
from rnw.eu5_overlay import extra_roots_for_manifest, find_scenario_mod
from rnw.eu5_world_export import export_world
from rnw.inputs import compare
from rnw.landarea import get_area
from rnw.landmask import LandMask
from rnw.messages import Said, say
from rnw.parallel import cores
from rnw.png import COLOR_GRAY, encode_png
from rnw.progress import Cancelled, active, checkpoint, running
from rnw.record import Record, RecordError, Verdict, manifest_digest, output_entries, verdict
from rnw.settings import AMERICA, PRESETS, drawn_ids

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from pathlib import Path

    from rnw.app.discovery import GameInstall, Profile
    from rnw.app.library import World
    from rnw.app.worldcode import WorldCode
    from rnw.landarea import AreaInputs, LandArea
    from rnw.progress import Progress
    from rnw.settings import Settings
    from rnw.worldname import Label

WAIT_PAUSE: Final[float] = 2.0
CHECK_PREFIX: Final[str] = "rnw_exp_check_"


def land_cache(data: Path) -> Path:
    """The folder of made land (``rnw.landcache``): finished continents and sketched land."""
    return data / "cache" / "land"


def scenario_problem(
    game: GameInstall, scenario: int, *, profile: Profile | None = None
) -> Said | None:
    """Why ``scenario`` cannot start on ``game`` right now (missing or unreadable mod), or None."""
    spec = scenarios.spec_of(scenario)
    if spec.workshop_id is None:
        return None
    found = find_scenario_mod(
        game.directory,
        spec.code,
        profile=None if profile is None else profile.directory,
        workshop=playset.workshop_root(game),
    )
    if found is None or not found.is_dir():
        return Said("scenario.missing", {"mod": spec.title, "workshop_id": spec.workshop_id})
    if not (found / "main_menu").is_dir() and not (found / "in_game").is_dir():
        return Said("scenario.invalid", {"mod": spec.title, "path": str(found)})
    return None


class Exporter(Protocol):
    """The export function, so tests can stand in for the real one."""

    def __call__(  # noqa: PLR0913 - the export's own signature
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
        progress: Progress | None = None,
        world_code: str | None = None,
        world_label: Label | None = None,
        land_mask: LandMask | None = None,
        regional_masks: Mapping[str, LandMask] | None = None,
        cache_dir: Path | None = None,
        customs: Customs | None = None,
    ) -> dict[str, object]: ...


@dataclass(frozen=True, slots=True)
class Request:
    """What to generate and where it goes."""

    game: GameInstall
    code: WorldCode
    data: Path
    profile: Profile | None = None
    install: bool = True
    accept_build: str | None = None
    check_memory: bool = True
    show_new_world: bool = False
    name: str = ""
    parent: str = ""
    part: str = ""
    land_mask: LandMask | None = None
    # The images the other continents' lands are drawn from, by the continent's key.
    regional_masks: Mapping[str, LandMask] = field(default_factory=dict[str, LandMask])
    # The player's name lists and edits (``rnw.customs``), whose ids the code names.
    customs: Customs = field(default_factory=Customs)
    output_folder: Path | None = None
    world_file: Path | None = None
    # Optional explicit folders for scenario mod layers (key or Workshop ID -> Path).
    scenario_mods: Mapping[str, Path] | None = None
    # The algorithm epoch the world is made by (``rnw.epoch``): an older one only for a code
    # stamped with it, through the experimental features.
    algorithm: int = epoch.CURRENT


@dataclass(frozen=True, slots=True)
class Result:
    """What a finished generation produced."""

    world: World
    bundle: Path
    installed: Path | None
    seconds: float
    summary: dict[str, object]

    @property
    def code(self) -> str:
        """The world code."""
        return self.world.code


def _install(mod: Path, profile: Path, progress: Progress | None) -> Path:
    """Move a finished world into the game; while the game holds a mod of that name, wait.

    Without a progress to cancel by (the command line), a mod in use is an error at once.
    """
    with active(progress), running("install"):
        incoming = install.stage(mod, profile, replace=True, move=True)
        try:
            return install.put_in_place(incoming)
        except install.WorldInUseError:
            if progress is None:
                _ = incoming.rename(mod)
                raise
        try:
            with running("waiting for the game"):
                while True:
                    time.sleep(WAIT_PAUSE)
                    checkpoint()
                    try:
                        return install.put_in_place(incoming)
                    except install.WorldInUseError:
                        continue
        except Cancelled:
            _ = incoming.rename(mod)
            raise


def _require_profile(request: Request) -> None:
    destinations = [
        path for path in (request.output_folder, request.world_file) if path is not None
    ]
    if len(destinations) > 1 or (request.world_file is not None and request.install):
        message = say("destination.one")
        raise install.InstallError(message)
    for destination in destinations:
        if destination.resolve().is_relative_to(request.game.directory.resolve()):
            message = say("destination.outside")
            raise install.InstallError(message)
    if request.output_folder is not None and not request.output_folder.is_dir():
        message = say("destination.folder")
        raise install.InstallError(message)
    if request.world_file is not None and request.world_file.exists():
        message = say("destination.exists", file=request.world_file)
        raise install.InstallError(message)
    if request.install and request.profile is None:
        message = say("destination.profile")
        raise install.InstallError(message)


def _require_epoch(request: Request) -> None:
    """An epoch of the past is made only for a code that says so, so that the library's code of
    a world and its record never disagree about what made it."""
    try:
        _ = epoch.require_selectable(request.algorithm)
    except epoch.EpochError as error:
        raise install.InstallError(str(error)) from error
    stamped = epoch.epoch_of(request.code.generator)
    if request.algorithm not in {epoch.CURRENT, stamped}:
        message = say(
            "epoch.stamp",
            release=request.code.generator,
            stamped=stamped,
            asked=request.algorithm,
        )
        raise install.InstallError(message)


def _new_world(request: Request, text: str) -> library.World:
    """The record of the world ``request`` makes, before it is made: a world made again keeps the
    player's name, notes and star."""
    world = library.World(
        id=library.world_id(text, request.game.build_id),
        code=text,
        preset=request.code.preset,
        seed=request.code.seed,
        generator=__version__,
        game_build=request.game.build_id,
        created=library.now(),
        seconds=0.0,
        name=worldname.clean_name(request.name),
        parent=request.parent,
        part=request.part,
        show_new_world=request.show_new_world,
    )
    previous = library.load_one(library.folder(request.data, world))
    if previous is None:
        return world
    return replace(
        world,
        name=request.name or previous.name,
        notes=previous.notes,
        starred=previous.starred,
        user_tag=previous.user_tag,
        revealed=previous.revealed,
        show_new_world=request.show_new_world,
    )


def _deliver(
    request: Request, world: library.World, output: Path, progress: Progress | None
) -> Path | None:
    """Record a made world, keep its recovery receipt, show it if asked, and put it where the
    request says; returns where it was installed, if it was."""
    library.save(request.data, world)
    mod = output / world.folder
    recovery.write(request.data, world, mod)
    if request.show_new_world:
        library.show(request.data, world, mod, shown=True)
    if request.output_folder is not None:
        _ = exchange.copy_mod(mod, request.output_folder)
    if request.world_file is not None:
        _ = exchange.export_world(request.data, world, request.world_file)
        shutil.rmtree(mod)
    if request.install and request.profile is not None:
        return _install(mod, request.profile.directory, progress)
    return None


def generate(
    request: Request, progress: Progress | None = None, exporter: Exporter | None = None
) -> Result:
    """Make the world of ``request`` as a mod of its own, record it, and add it if asked.

    Raises what the export raises and ``Cancelled`` when ``progress`` was cancelled; then
    nothing is recorded. A world that was made but could not be added is recorded and kept
    beside the generator, so ``add_to_game`` can try again without making it anew.
    """
    run = export_world if exporter is None else exporter
    _require_profile(request)
    _require_epoch(request)
    started = time.monotonic()
    settings = request.code.settings(algorithm=request.algorithm)
    kept = settings.new_world.keep_geography
    timing_type = f"{request.code.preset}:real" if kept else request.code.preset
    if not settings.continents.america:
        timing_type = "vanilla-america"
    for region in settings.continents.regions:
        timing_type += f"+{region.key}:{region.preset}"
    timing_key = estimates.key(request.game.build_id, timing_type)
    if progress is not None:
        progress.configure_eta(
            estimates.load(request.data, timing_key),
            install=request.install and request.profile is not None,
        )
    text = encode(request.code)
    build = request.game.build_id
    logs.get().info(
        "generate %s on build %s, install=%s, show=%s",
        text,
        build,
        request.install,
        request.show_new_world,
    )
    world = _new_world(request, text)
    output = library.folder(request.data, world)
    output.parent.mkdir(parents=True, exist_ok=True)
    profile_dir = None if request.profile is None else request.profile.directory
    report = (
        export_world(
            request.game.directory,
            output,
            seed=request.code.seed,
            settings=settings,
            accept_build=request.accept_build,
            replace=True,
            check_memory=request.check_memory,
            progress=progress,
            world_code=text,
            world_label=library.label(world),
            land_mask=request.land_mask,
            regional_masks=request.regional_masks,
            cache_dir=land_cache(request.data),
            profile=profile_dir,
            scenario_mods=request.scenario_mods,
            customs=request.customs,
        )
        if exporter is None
        else run(
            request.game.directory,
            output,
            seed=request.code.seed,
            settings=settings,
            accept_build=request.accept_build,
            replace=True,
            check_memory=request.check_memory,
            progress=progress,
            world_code=text,
            world_label=library.label(world),
            land_mask=request.land_mask,
            regional_masks=request.regional_masks,
            cache_dir=land_cache(request.data),
            customs=request.customs,
        )
    )
    world = replace(
        world,
        seconds=round(time.monotonic() - started, 1),
        record=Record.from_json(report["record"]) if "record" in report else None,
    )
    installed = _deliver(request, world, output, progress)
    keys = ("status", "canvas", "generated", "invariants")
    summary = {key: report[key] for key in keys if key in report}
    logs.get().info(
        "generated %s in %.1f s, installed=%s",
        world.id,
        time.monotonic() - started,
        installed is not None,
    )
    if progress is not None:
        estimates.save(request.data, timing_key, progress.stage_costs())
    return Result(world, output, installed, time.monotonic() - started, summary)


def patch(request: Request, progress: Progress | None = None) -> Result:
    """Make the version of a world that ``request`` names by writing its marks into the world's
    own files (``rnw.app.patching``), instead of making the world again.

    The result is the world ``generate`` makes from the same code, file for file. Raises
    ``patching.PatchError`` when the world cannot take the marks, and ``Cancelled`` when
    ``progress`` was cancelled; then nothing is recorded.
    """
    _require_profile(request)
    _require_epoch(request)
    started = time.monotonic()
    parent = library.load_one(workspace(request.data) / f"{library.FOLDER_PREFIX}{request.parent}")
    if parent is None:
        raise patching.PatchError(say("patch.gone"))
    held = required_customs(request.data, parent)
    world = _new_world(request, encode(request.code))
    profile_dir = None if request.profile is None else request.profile.directory
    logs.get().info("patch %s into %s, install=%s", parent.id, world.id, request.install)
    with active(progress), running("patch"):
        made = patching.apply(
            request.data,
            parent,
            profile=profile_dir,
            code=request.code,
            algorithm=request.algorithm,
            held=held,
            customs=request.customs,
            made=world,
        )
    world = replace(made.world, seconds=round(time.monotonic() - started, 1))
    installed = _deliver(request, world, made.mod.parent, progress)
    keys = ("status", "canvas", "generated", "invariants")
    summary = {key: made.report[key] for key in keys if key in made.report}
    return Result(
        world, library.folder(request.data, world), installed, time.monotonic() - started, summary
    )


class Maker(Protocol):
    """``generate``, so that the window's tests can stand in for it."""

    def __call__(self, request: Request, progress: Progress | None = None) -> Result: ...


def compatible(  # noqa: PLR0913 - game, world bundle and optional mod-layer roots.
    world: World,
    *,
    game: GameInstall,
    data: Path,
    workers: int | None = None,
    profile: Path | None = None,
    scenario_mods: Mapping[str, Path] | None = None,
) -> bool | None:
    """Whether the world made for one game build is still valid for this one.

    True for the same build, and for another build when none of the game files the world's
    export read has changed (a patch that touched nothing it read; ADR 0010, G). False when one
    has; None when the bundle no longer lists them, so that nothing can be said.
    """
    if world.game_build == game.build_id:
        return True
    changed = inputs_changed(
        world,
        game=game,
        data=data,
        workers=workers,
        profile=profile,
        scenario_mods=scenario_mods,
    )
    return None if changed is None else not changed


def add_to_game(  # noqa: PLR0913 - a world, where it goes and how the work is shown
    world: World,
    *,
    game: GameInstall,
    data: Path,
    profile: Profile,
    progress: Progress | None = None,
    exporter: Exporter | None = None,
    show_new_world: bool | None = None,
    make: Maker | None = None,
    scenario_mods: Mapping[str, Path] | None = None,
) -> Result:
    """Put a recorded world into the game: its kept mod, or the world made again from its code.

    The kept mod goes in as it is when it is valid for this game: made for this build, or for
    another whose files it read are all the same. Otherwise the world is made again for this
    build, which is a world of its own (the code is the same, the vanilla map it is cut from is
    not) and has no name yet; the same world made again keeps the player's name.
    """
    kept = library.kept(data, world)
    shown = library.world_shown(world) if show_new_world is None else show_new_world
    selected = replace(world, show_new_world=shown)
    if kept is not None and compatible(
        world,
        game=game,
        data=data,
        profile=profile.directory,
        scenario_mods=scenario_mods,
    ):
        started = time.monotonic()
        if show_new_world is not None and show_new_world != world.show_new_world:
            library.show(data, selected, kept, shown=shown)
        if selected != world:
            library.save(data, selected)
        recovery.write(data, selected, kept)
        installed = _install(kept, profile.directory, progress)
        return Result(
            selected, library.folder(data, selected), installed, time.monotonic() - started, {}
        )
    request = Request(
        game=game,
        code=decode(world.code),
        data=data,
        profile=profile,
        show_new_world=shown,
        name=world.name if world.game_build == game.build_id else "",
        land_mask=required_land_mask(data, world),
        regional_masks=required_regional_masks(data, world),
        customs=required_customs(data, world),
        scenario_mods=scenario_mods,
    )
    return make(request, progress) if make is not None else generate(request, progress, exporter)


def remove_from_game(world_folder: str, profile: Profile) -> None:
    """Take a world's mod out of the game (its record and pictures stay in the library)."""
    _ = install.uninstall([world_folder], profile.directory)


def undo_roll(  # noqa: PLR0913
    world: World,
    parent: World,
    *,
    game: GameInstall,
    profile: Profile,
    data: Path,
    progress: Progress | None = None,
    show_new_world: bool | None = None,
    make: Maker | None = None,
) -> Result:
    present = library.installed(profile.directory, parent)
    if present is None:
        result = add_to_game(
            parent,
            game=game,
            profile=profile,
            data=data,
            progress=progress,
            show_new_world=show_new_world,
            make=make,
        )
    else:
        restored = replace(
            parent,
            show_new_world=(parent.show_new_world if show_new_world is None else show_new_world),
        )
        if restored != parent:
            library.show(data, restored, present, shown=library.world_shown(restored))
            library.save(data, restored)
        result = Result(restored, library.folder(data, restored), present, 0.0, {})
    remove_from_game(world.folder, profile)
    return result


def delete(world: World, data: Path, profile: Profile | None) -> None:
    """Take the world out of the game if it is there, then forget it."""
    if profile is not None and library.installed(profile.directory, world) is not None:
        remove_from_game(world.folder, profile)
    library.forget(data, world)


class LandImageError(RuntimeError):
    """A world drawn on an image the library no longer has."""


def required_land_mask(data: Path, world: World) -> LandMask | None:
    """The land image the world is made on: None for land the generator draws.

    Raises ``LandImageError`` when the world's code names an image and the world's folder no
    longer holds it, since the world cannot be made again without it.
    """
    wanted = decode(world.code).settings().mask.id
    if not wanted:
        return None
    found = library.land_mask(data, world)
    if found is None or found.id != wanted:
        message = say("land_image.gone")
        raise LandImageError(message)
    return found


def required_regional_masks(data: Path, world: World) -> dict[str, LandMask]:
    """The land images the world's other continents are drawn from, by the continent's key.

    Raises ``LandImageError`` when the world's code names an image and the world's folder no
    longer holds it.
    """
    held = library.regional_masks(data, world)
    chosen: dict[str, LandMask] = {}
    for key, wanted in drawn_ids(decode(world.code).settings()).items():
        if key == AMERICA:
            continue
        found = held.get(key)
        if found is None or found.id != wanted:
            message = say("land_image.gone")
            raise LandImageError(message)
        chosen[key] = found
    return chosen


class CustomsError(LandImageError):
    """A world made with the player's own words that the library no longer has."""


def required_customs(data: Path, world: World) -> Customs:
    """The name lists and edits the world is made with: nothing for a world made without.

    Raises ``CustomsError`` when the world's code names a document and the world's folder no
    longer holds it (or holds another), since the world cannot be made again without it.
    """
    held = decode(world.code).settings().custom
    names = library.custom_names(data, world) if held.names else NameLists()
    edits = library.custom_edits(data, world) if held.edits else Edits()
    if names is None or names.id != held.names or edits is None or edits.id != held.edits:
        message = say("customs.gone")
        raise CustomsError(message)
    return Customs(names, edits)


def land_area(
    game: GameInstall,
    settings: Settings = PRESETS["continents"],
    *,
    data: Path | None = None,
    continent: str = AMERICA,
    seed: int = 0,
) -> LandArea:
    """The area ``continent`` (America by default) can fill in the world ``settings`` and ``seed``
    make: read from the land cache when it was chosen before (a fraction of a second), else
    chosen from the installed game's map (seconds) and kept there. America alone has the same
    area for every seed; the areas of a world of several continents follow the seed."""
    inputs = area_inputs(game, settings, continent, seed)
    return get_area(
        None if data is None else land_cache(data),
        inputs.game_dir,
        inputs.band_px,
        expanded=inputs.expanded,
        plan=inputs.plan,
        algorithm=inputs.algorithm,
    )


def area_inputs(
    game: GameInstall, settings: Settings, continent: str = AMERICA, seed: int = 0
) -> AreaInputs:
    """Identify the area of ``continent`` by what the export's plan reads of the settings."""
    return landarea.area_inputs(game.directory, settings, continent, seed)


def land_template(  # noqa: PLR0913 - the game, the file, the world's settings and the continent.
    game: GameInstall,
    output: Path,
    settings: Settings = PRESETS["continents"],
    *,
    data: Path | None = None,
    continent: str = AMERICA,
    seed: int = 0,
) -> tuple[int, int]:
    """Write a picture of the area a continent can fill, to draw land on; returns its size.

    Dark grey is the area and black is outside it; the game's own land of the continent (the
    Americas) is a lighter grey and the Old World's island groups that the area covers a darker
    one. The player paints land in white (any program), and ``Land from an image`` builds the
    world on it. The picture shows the area at a quarter of the map's size and is for the
    player's own use: it is cut from the installed game's map.
    """
    picture = land_area(game, settings, data=data, continent=continent, seed=seed).picture()
    output.parent.mkdir(parents=True, exist_ok=True)
    _ = output.write_bytes(encode_png(picture, color_type=COLOR_GRAY, compression="zlib"))
    height, width = cast("tuple[int, int]", picture.shape)
    return width, height


class CheckError(RuntimeError):
    """A world that cannot be checked, and why."""


@dataclass(frozen=True, slots=True)
class Check:
    """What checking a world found: the verdict, and what differs when it is not identical."""

    verdict: Verdict
    reproduced: bool | None
    changed_inputs: list[str]
    differing: list[str]
    seconds: float


def inputs_changed(  # noqa: PLR0913 - game, world bundle and optional mod-layer roots.
    world: World,
    *,
    game: GameInstall,
    data: Path,
    workers: int | None = None,
    profile: Path | None = None,
    scenario_mods: Mapping[str, Path] | None = None,
) -> list[str] | None:
    """The game and mod files the world's export read that are gone or different now; None when
    the bundle no longer has the list, so the files cannot be compared."""
    manifest = library.inputs_manifest(data, world)
    if manifest is None:
        return None
    extra = extra_roots_for_manifest(
        game.directory,
        manifest.files.keys(),
        profile=profile,
        overrides=scenario_mods,
    )
    found = compare(
        game.directory,
        manifest,
        workers=cores() if workers is None else workers,
        extra_roots=extra or None,
    )
    return [*found.missing, *found.changed]


def check(  # noqa: PLR0913 - a world, the game and where the work is shown
    world: World,
    *,
    game: GameInstall,
    data: Path,
    progress: Progress | None = None,
    exporter: Exporter | None = None,
    check_memory: bool = True,
    algorithms: Collection[int] | None = None,
    profile: Path | None = None,
    scenario_mods: Mapping[str, Path] | None = None,
) -> Check:
    """Find out whether this generator makes the world again, byte for byte (ADR 0010, G).

    The record decides first: a world of another algorithm epoch is made differently by this
    generator, and the game's files the world read are compared with the ones now; both are
    answered without making anything. Otherwise the world is made again from the record's own
    settings into a folder of its own, which is deleted, and every file of the mod but its
    ``.metadata`` is compared with what the world's export wrote. Raises ``CheckError`` for a
    world made before records.
    """
    record = world.record
    if record is None:
        message = say("check.no_record")
        raise CheckError(message)
    started = time.monotonic()
    logs.get().info(
        "check %s: record of epoch %d, release %s", world.id, record.algorithm, record.release
    )
    early = verdict(record, algorithms=algorithms)
    if early in {Verdict.OTHER_ALGORITHM, Verdict.NEWER_FORMAT}:
        return Check(early, None, [], [], time.monotonic() - started)
    with active(progress), running("compare inputs"):
        changed = inputs_changed(
            world, game=game, data=data, profile=profile, scenario_mods=scenario_mods
        )
    if changed:
        return Check(Verdict.OTHER_INPUTS, None, changed, [], time.monotonic() - started)
    expected = library.exported_outputs(data, world)
    if expected is None or manifest_digest(expected) != record.output_sha256:
        message = say("check.bundle")
        raise CheckError(message)
    run = export_world if exporter is None else exporter
    scratch = workspace(data) / f"{CHECK_PREFIX}{world.id}"
    try:
        report = (
            export_world(
                game.directory,
                scratch,
                seed=record.seed,
                settings=record.resolved_settings(),
                accept_build=None,
                replace=True,
                check_memory=check_memory,
                progress=progress,
                world_code=record.code,
                world_label=None,
                land_mask=required_land_mask(data, world),
                regional_masks=required_regional_masks(data, world),
                profile=profile,
                scenario_mods=scenario_mods,
                customs=required_customs(data, world),
            )
            if exporter is None
            else run(
                game.directory,
                scratch,
                seed=record.seed,
                settings=record.resolved_settings(),
                accept_build=None,
                replace=True,
                check_memory=check_memory,
                progress=progress,
                world_code=record.code,
                world_label=None,
                land_mask=required_land_mask(data, world),
                regional_masks=required_regional_masks(data, world),
                customs=required_customs(data, world),
            )
        )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    try:
        made = Record.from_json(report["record"])
    except (KeyError, RecordError) as error:
        message = f"The rebuild returned no record: {error}"
        raise CheckError(message) from error
    reproduced = made.output_sha256 == record.output_sha256
    logs.get().info("check %s: reproduced=%s", world.id, reproduced)
    differing: list[str] = []
    if not reproduced:
        again = output_entries(cast("list[dict[str, object]]", report["files"]), scratch.name)
        differing = sorted(
            path for path in expected.keys() | again.keys() if expected.get(path) != again.get(path)
        )
    return Check(
        Verdict.IDENTICAL if reproduced else Verdict.OTHER_INPUTS,
        reproduced,
        [],
        differing,
        time.monotonic() - started,
    )
