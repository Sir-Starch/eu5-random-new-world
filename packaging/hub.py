"""Build the hub mod: the data mod, the launcher and the Windows generator (ADR 0009).

Run ``uv run python packaging/hub.py [--replace]`` on Linux with MinGW, ``uv``, the Rust
targets ``x86_64-pc-windows-gnu`` and ``x86_64-pc-windows-msvc``, and ``cargo-xwin`` with clang
installed. It writes ``dist/rnw_exp_hub`` (ignored by git):

- ``.metadata/metadata.json``, ``.metadata/thumbnail.png`` (the avatar in ``assets/``, made
  512 pixels square) and ``LICENSE``;
- ``Random New World Generator.exe``, the launcher from ``packaging/launcher``;
- ``generator/window``: the Tauri window (ADR 0011) cross-built for Windows, with the WebView2
  loader it links; the launcher starts ``rnw.gui``, which opens it, or the classic Qt window when
  it cannot open (no WebView2, as in most Proton prefixes);
- ``generator/python``: the official embeddable CPython, pinned by SHA-256, whose ``._pth``
  names ``../site`` as the only place to import from;
- ``generator/site``: the locked Windows wheels, installed with their hashes, Qt cut down to
  the modules the window imports, and our own wheel, built by maturin for Windows (with
  ``_native.pyd``, the package metadata, the licence and the Rust SBOM);
- ``generator/compat/icuuc.dll``: a forwarder from ``packaging/icuuc`` to ``icu.dll``, for
  systems without an ``icuuc.dll`` of their own (Valve's Proton, the Steam Deck's), which Qt needs;
  the generator puts its folder on the DLL search path only there (``rnw.gui.windows_icu``).

Every module is compiled to ``.pyc`` with unchecked hashes, so Python never needs to write
into the mod folder (the launcher passes ``-B`` as well). The only programs in the hub are the
launcher, the window and the interpreter's ``python.exe`` and ``pythonw.exe``. Building the
window needs Node.js and npm as well. Nothing is signed or published. maturin comes from the
range in ``build-system.requires``, not from the lock.
The hub carries only the generator; all gameplay content belongs to generated world mods.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

import allowlist
import layout
import window
from notices import write_notices

if TYPE_CHECKING:
    from http.client import HTTPResponse

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
WORK: Final[Path] = ROOT / "build" / "windows"
MOD_ID: Final[str] = "sirstarch.randomnewworld"
MOD_NAME: Final[str] = "Random New World (RNW)"
MOD_FOLDER: Final[str] = "rnw_exp_hub"
LEGACY_MOD_ID: Final[str] = "rnw_exp_hub"
LAUNCHER: Final[str] = "Random New World Generator.exe"
PYTHON_VERSION: Final[tuple[int, int]] = (3, 12)
# The native module keeps its MinGW build, which scans clean; the window is built for MSVC.
NATIVE_TARGET: Final[str] = "x86_64-pc-windows-gnu"
WINDOW_TARGET: Final[str] = "x86_64-pc-windows-msvc"
LAUNCHER_MEMBER: Final[str] = f"RandomNewWorld-Windows/{LAUNCHER}"
LAUNCHER_SHA256: Final[str] = "49674400462cacc88be19be07bd7d27e09c35c4a0d8d5cbaa8ab85d540966932"
AVATAR: Final[Path] = ROOT / "packaging" / "assets" / "rnw-avatar.png"
THUMBNAIL_SIZE: Final[int] = 512
# The ICU forwarder (packaging/icuuc): built with MinGW at a fixed image base and without a
# timestamp, so that every build of it is the same file.
ICU_SOURCES: Final[Path] = ROOT / "packaging" / "icuuc"
ICU_FORWARDER: Final[str] = "icuuc.dll"
ICU_FOLDER: Final[str] = "generator/compat"
MINGW: Final[str] = "x86_64-w64-mingw32"
ICU_LINK: Final[tuple[str, ...]] = (
    "-O2", "-s", "-shared", "-nostdlib", "-Wl,-e,DllMain", "-Wl,--no-insert-timestamp",
    "-Wl,--image-base=0x180000000",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Download:
    """A file fetched once into the cache and checked against its published digest."""

    url: str
    sha256: str

    @property
    def name(self) -> str:
        """The file name at the end of the URL."""
        return self.url.rsplit("/", 1)[-1]


# MD5 fe8ef205f2e9c3ba44d0cf9954e1abd3 as listed on python.org's 3.12.10 release page.
EMBEDDED_PYTHON: Final[Download] = Download(
    "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip",
    "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3",
)
# The launcher is the program of release 1.0.0, verified by its digest: its source is unchanged
# since then, and the MSVC rebuild of 1.1.0 drew detections while this file has none. Its version
# resource still names 1.0.0.
LAUNCHER_RELEASE: Final[Download] = Download(
    "https://github.com/Sir-Starch/eu5-random-new-world/releases/download/v1.0.0/RandomNewWorld-1.0.0-Windows.zip",
    "0c0cb8437b15f82a2b49faa8f3091ce5187c0ced12faadbf0cc921af53525fbd",
)
PATH_FILE: Final[str] = "python312._pth"
PATH_LINES: Final[tuple[str, ...]] = ("python312.zip", ".", "../site", "import site")
WINDOW: Final[str] = f"generator/window/{window.program(WINDOW_TARGET)}"
PROGRAMS: Final[tuple[str, ...]] = (
    LAUNCHER,
    WINDOW,
    "generator/python/python.exe",
    "generator/python/pythonw.exe",
)
# Command-line entry points the wheels install; a Windows package has no use for them.
SCRIPT_FOLDERS: Final[tuple[str, ...]] = ("bin", "Scripts")

# What the window needs of PySide6 (it imports QtCore, QtGui and QtWidgets only), relative to
# the PySide6 folder; everything else in it is left out. The Windows platform plugin draws the
# window, the offscreen one runs ``--self-test`` without a display.
QT_KEPT: Final[tuple[str, ...]] = (
    "__init__.py",
    "_config.py",
    "_git_pyside_version.py",
    "Qt6Core.dll",
    "Qt6Gui.dll",
    "Qt6Widgets.dll",
    "QtCore.pyd",
    "QtGui.pyd",
    "QtWidgets.pyd",
    "pyside6.abi3.dll",
    "msvcp140*.dll",
    "vcruntime140*.dll",
    "support/*",
    "plugins/platforms/qwindows.dll",
    "plugins/platforms/qoffscreen.dll",
    "plugins/styles/qmodernwindowsstyle.dll",
)


class BuildError(RuntimeError):
    """A step of the build that cannot go on."""


def keeps_qt(relative: str) -> bool:
    """Whether the file at ``relative`` (inside the PySide6 folder, ``/``-separated) stays."""
    return any(fnmatch.fnmatchcase(relative, pattern) for pattern in QT_KEPT)


def version_fields(version: str) -> tuple[int, int, int, int]:
    """The four numbers Windows resources take for ``MAJOR.MINOR.PATCH``."""
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):  # noqa: PLR2004 - SemVer core
        message = f"Not a MAJOR.MINOR.PATCH version: {version!r}"
        raise BuildError(message)
    major, minor, patch = (int(part) for part in parts)
    return major, minor, patch, 0


def metadata(version: str) -> bytes:
    """The hub's ``metadata.json``, in the form the game reads (UTF-8 with BOM)."""
    payload: dict[str, object] = {
        "name": MOD_NAME,
        "id": MOD_ID,
        "version": version,
        "supported_game_version": "1.4.*",
        "short_description": (
            "Procedural New World map generator. Do not enable this mod in a playset: "
            "click Open in folder and run Random New World Generator."
        ),
        "tags": ["Map", "Gameplay", "Utilities", "Alternative History"],
        "picture": "thumbnail.png",
        "relationships": [],
        "game_custom_data": {},
    }
    return (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8-sig")


def write_thumbnail(target: Path) -> None:
    """The hub's picture in the game's mod list: the avatar, square, at the usual size."""
    from PIL import Image  # noqa: PLC0415 - the build's own dependency

    with Image.open(AVATAR) as avatar:
        square = avatar.convert("RGB").resize(
            (THUMBNAIL_SIZE, THUMBNAIL_SIZE), Image.Resampling.LANCZOS
        )
        square.save(target, optimize=True)


def _run(command: list[str], *, cwd: Path = ROOT, env: dict[str, str] | None = None) -> None:
    if shutil.which(command[0]) is None:
        message = f"{command[0]} is not installed"
        raise BuildError(message)
    _ = subprocess.run(command, check=True, cwd=cwd, env=env)  # noqa: S603 - fixed tools, our arguments


def fetch(download: Download, cache: Path) -> Path:
    """The cached file of ``download``, fetched if missing; a wrong digest is an error."""
    path = cache / download.name
    if not path.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        opened = urllib.request.urlopen(download.url, timeout=120)  # pyright: ignore[reportAny]  # noqa: S310 - pinned https URL
        with cast("HTTPResponse", opened) as response:
            _ = partial.write_bytes(response.read())
        _ = partial.replace(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != download.sha256:
        message = f"{path} has SHA-256 {digest}, expected {download.sha256}"
        raise BuildError(message)
    return path


def unpack_python(archive: Path, target: Path) -> None:
    """The embeddable Python, with a ``._pth`` that imports only from ``site``."""
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(target)
    if not (target / PATH_FILE).is_file():
        message = f"{archive.name} has no {PATH_FILE}; is it the 3.12 embeddable package?"
        raise BuildError(message)
    _ = (target / PATH_FILE).write_text("\n".join(PATH_LINES) + "\n", encoding="utf-8")


def install_wheels(site: Path) -> None:
    """The locked runtime dependencies as Windows wheels, each checked against its hash."""
    requirements = WORK / "requirements.txt"
    _run([
        "uv", "export", "--quiet", "--frozen", "--no-emit-project", "--no-dev", "--group", "gui",
        "--format", "requirements-txt", "--output-file", str(requirements),
    ])  # fmt: skip
    _run([
        "uv", "pip", "install", "--python-platform", "x86_64-pc-windows-msvc",
        "--python-version", ".".join(map(str, PYTHON_VERSION)), "--target", str(site),
        "--require-hashes", "--no-deps", "--no-build", "--requirements", str(requirements),
    ])  # fmt: skip


def prune_qt(site: Path) -> int:
    """Remove what the window does not use from PySide6; returns the bytes removed."""
    folder = site / "PySide6"
    if not (folder / "Qt6Core.dll").is_file():
        message = f"{folder} holds no Windows Qt"
        raise BuildError(message)
    removed = 0
    for path in sorted(folder.rglob("*"), reverse=True):
        relative = path.relative_to(folder).as_posix()
        if path.is_file() and not keeps_qt(relative):
            removed += path.stat().st_size
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    for name in QT_KEPT:
        if "*" not in name and not (folder / name).is_file():
            message = f"PySide6 lacks {name}, which the window needs"
            raise BuildError(message)
    return removed


def build_wheel() -> Path:
    """Our package as a Windows wheel: maturin cross-builds ``_native.pyd`` for it."""
    folder = WORK / "wheel"
    shutil.rmtree(folder, ignore_errors=True)
    env = dict(os.environ)
    env |= {
        "MATURIN_PEP517_ARGS": f"--target {NATIVE_TARGET} --locked",
        "CARGO_TARGET_DIR": str(WORK / "cargo"),
        "RUSTFLAGS": "-C link-arg=-Wl,--no-insert-timestamp",
    }
    _run(["uv", "build", "--wheel", "--out-dir", str(folder)], env=env)
    wheels = sorted(folder.glob("*-win_amd64.whl"))
    if len(wheels) != 1:
        message = f"Expected one Windows wheel in {folder}, found {[path.name for path in wheels]}"
        raise BuildError(message)
    return wheels[0]


def install_own_wheel(wheel: Path, site: Path) -> None:
    """Install our wheel beside the dependencies (they are already there)."""
    _run([
        "uv", "pip", "install", "--python-platform", "x86_64-pc-windows-msvc",
        "--python-version", ".".join(map(str, PYTHON_VERSION)), "--target", str(site),
        "--no-deps", str(wheel),
    ])  # fmt: skip


def remove_scripts(site: Path) -> None:
    """Drop the entry-point scripts the installer wrote for this machine."""
    for name in SCRIPT_FOLDERS:
        shutil.rmtree(site / name, ignore_errors=True)
    # Installer receipts describe the build machine, not the distributed program.
    for info in site.glob("*.dist-info"):
        for name in ("direct_url.json", "uv_cache.json"):
            (info / name).unlink(missing_ok=True)


def check_programs(root: Path) -> None:
    """The hub's programs are exactly the launcher, the window and the interpreter's two."""
    found = sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in {".exe", ".com", ".bat", ".cmd", ".ps1"}
    )
    if found != sorted(PROGRAMS):
        message = f"Programs in the hub are {found}, expected {sorted(PROGRAMS)}"
        raise BuildError(message)


def check_no_game_files(root: Path) -> None:
    """Nothing of the game is in the hub (ADR 0010, H): no folder of its installation, no shader
    or texture of its kind, no world a generator made on someone's machine."""
    found = allowlist.problems_in_folder(root)
    if found:
        message = f"The hub holds what looks like a file of the game: {found[:5]}"
        raise BuildError(message)


def check_model(site: Path) -> None:
    """The hub carries the repository's fantasy land model whole (ADR 0014)."""
    problems = layout.model_problems(site / "rnw" / "models")
    if problems:
        message = f"The hub's fantasy land model: {problems}"
        raise BuildError(message)


def compile_modules(*folders: Path) -> None:
    """Byte-code for every module, valid whatever the file times are after a download."""
    if sys.version_info[:2] != PYTHON_VERSION:
        message = f"Run the build with Python {'.'.join(map(str, PYTHON_VERSION))}"
        raise BuildError(message)
    for folder in folders:
        _run([
            sys.executable, "-m", "compileall", "-q", "-j", "0",
            "--invalidation-mode", "unchecked-hash", "-s", str(folder), str(folder),
        ])  # fmt: skip


def pe_imports(listing: str) -> dict[str, set[str]]:
    """The names a library imports from each DLL, read from ``objdump -p`` output (an import by
    ordinal is ``#ordinal``). DLL names are lower case."""
    found: dict[str, set[str]] = {}
    current: set[str] | None = None
    for line in listing.splitlines():
        stripped = line.strip()
        if stripped.startswith("DLL Name:"):
            current = found.setdefault(stripped.split(":", 1)[1].strip().lower(), set())
            continue
        fields = stripped.split()
        if (
            current is not None
            and len(fields) in {4, 5}
            and re.fullmatch(r"[0-9a-f]{8}", fields[0])
        ):
            current.add(f"#{fields[1]}" if fields[3] == "<none>" else fields[3])
    return found


def read_imports(library: Path) -> dict[str, set[str]]:
    """What ``library`` imports, by MinGW's ``objdump``."""
    objdump = f"{MINGW}-objdump"
    if shutil.which(objdump) is None:
        message = f"{objdump} is not installed"
        raise BuildError(message)
    listing = subprocess.run(  # noqa: S603 - fixed tool, our argument
        [objdump, "-p", str(library)], check=True, capture_output=True, text=True
    ).stdout
    return pe_imports(listing)


def forwarded_names(definition: Path) -> set[str]:
    """The names ``icuuc.def`` exports; each must forward to the same name in ``icu.dll``."""
    names: set[str] = set()
    for raw in definition.read_text(encoding="utf-8").splitlines():
        line = raw.split(";", 1)[0].strip()
        if "=" not in line:
            continue
        name, target = (part.strip() for part in line.split("=", 1))
        if target != f"icu.{name}":
            message = f"{definition.name} forwards {name} to {target}, not to icu.{name}"
            raise BuildError(message)
        names.add(name)
    return names


def check_icu_forwarder(site: Path, definition: Path) -> None:
    """Qt imports from ``icuuc.dll`` only what the forwarder forwards and no other ICU library.

    A PySide6 that needs more makes the build fail here, not the player's window."""
    wanted: set[str] = set()
    others: set[str] = set()
    for folder in (site / "PySide6", site / "shiboken6"):
        for library in sorted(folder.rglob("*")):
            if library.suffix.lower() not in {".dll", ".pyd"}:
                continue
            for dll, names in read_imports(library).items():
                if dll == ICU_FORWARDER:
                    wanted |= names
                elif dll.startswith("icu") and dll != "icu.dll":
                    others.add(f"{dll} (in {library.name})")
    if others:
        message = f"Qt imports {sorted(others)}; the hub forwards only {ICU_FORWARDER}"
        raise BuildError(message)
    missing = sorted(wanted - forwarded_names(definition))
    if missing:
        message = f"Qt imports {missing} from {ICU_FORWARDER}, which {definition.name} lacks"
        raise BuildError(message)


def build_icu_forwarder(folder: Path, work: Path = WORK / "icuuc") -> Path:
    """The forwarder from ``packaging/icuuc``, built into ``folder`` (the resource goes to
    ``work``)."""
    folder.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    resource, target = work / "icuuc.res.o", folder / ICU_FORWARDER
    _run([f"{MINGW}-windres", "-O", "coff", str(ICU_SOURCES / "icuuc.rc"), str(resource)])
    _run([
        f"{MINGW}-gcc", *ICU_LINK, "-o", str(target),
        str(ICU_SOURCES / "icuuc.c"), str(ICU_SOURCES / "icuuc.def"), str(resource),
    ])  # fmt: skip
    return target


def build_launcher(target: Path) -> None:
    """The launcher: the verified program of release 1.0.0 (see LAUNCHER_RELEASE)."""
    archive = fetch(LAUNCHER_RELEASE, WORK / "cache")
    with zipfile.ZipFile(archive) as bundle:
        data = bundle.read(LAUNCHER_MEMBER)
    digest = hashlib.sha256(data).hexdigest()
    if digest != LAUNCHER_SHA256:
        message = f"{LAUNCHER_MEMBER} has SHA-256 {digest}, expected {LAUNCHER_SHA256}"
        raise BuildError(message)
    _ = (target / LAUNCHER).write_bytes(data)


def size(folder: Path) -> int:
    """Bytes of all files under ``folder``."""
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())


def build(output: Path, *, replace: bool) -> Path:
    """Assemble the hub in a staging folder and move it to ``output`` whole."""
    from rnw import __version__  # noqa: PLC0415 - the version of the package being built

    if output.exists() and not replace:
        message = f"{output} exists; pass --replace to rebuild it"
        raise BuildError(message)
    stage = WORK / "stage" / MOD_FOLDER
    shutil.rmtree(stage, ignore_errors=True)
    generator = stage / "generator"
    python, site = generator / "python", generator / "site"
    for folder in (stage / ".metadata", python, site):
        folder.mkdir(parents=True)
    _ = (stage / ".metadata" / "metadata.json").write_bytes(metadata(__version__))
    write_thumbnail(stage / ".metadata" / "thumbnail.png")
    _ = shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE")
    unpack_python(fetch(EMBEDDED_PYTHON, WORK / "cache"), python)
    install_wheels(site)
    removed = prune_qt(site)
    wheel = build_wheel()
    install_own_wheel(wheel, site)
    remove_scripts(site)
    compile_modules(site)
    check_icu_forwarder(site, ICU_SOURCES / "icuuc.def")
    forwarder = build_icu_forwarder(stage / ICU_FOLDER)
    build_launcher(stage)
    _ = window.build(stage / "generator" / "window", WORK / "window", target=WINDOW_TARGET)
    check_programs(stage)
    write_notices(stage)
    window.write_notices(stage, WINDOW_TARGET)
    check_no_game_files(stage)
    check_model(site)
    if output.exists():
        shutil.rmtree(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    _ = shutil.move(stage, output)
    mib = 1 << 20
    print(f"{output}: {size(output) / mib:.0f} MiB ({removed / mib:.0f} MiB of Qt left out)")
    for path in (wheel, output / LAUNCHER, output / WINDOW, output / ICU_FOLDER / forwarder.name):
        print(f"sha256 {hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")
    return output


class Options(argparse.Namespace):
    """The command line of the build."""

    output: Path = ROOT / "dist" / MOD_FOLDER
    replace: bool = False


def main() -> int:
    """Parse the command line and build."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    _ = parser.add_argument("--output", type=Path, default=Options.output)
    _ = parser.add_argument("--replace", action="store_true", help="rebuild an existing output")
    options = parser.parse_args(namespace=Options())
    try:
        _ = build(options.output.resolve(), replace=options.replace)
    except (BuildError, subprocess.CalledProcessError) as error:
        print(f"hub build failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
