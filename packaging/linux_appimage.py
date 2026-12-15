"""Stage and build the x86-64 Linux distribution from the frozen application and WebKitGTK."""

from __future__ import annotations

import ast
import filecmp
import mmap
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final, cast

import allowlist
import layout
import window

from rnw import __version__

FILES: Final = Path(__file__).resolve().parent / "linux"
SYSTEM_LIB: Final = Path("/usr/lib/x86_64-linux-gnu")
WEBKIT_SOURCE_MARKER: Final = "RNW-WEBKIT-SOURCE-VERSION"
DESKTOP_ID: Final = "com.sirstarch.randomnewworld"
APP: Final = Path("usr/lib/random-new-world")
RUNTIME: Final = APP / "runtime"
LIB: Final = RUNTIME / "lib"
# These are coupled to the host loader and are supplied by the minimum glibc baseline.
HOST_LIBRARIES: Final = re.compile(
    r"(?:ld-linux-x86-64\.so\.2|lib(?:c|m|mvec|dl|resolv|pthread|rt|util|anl|nss_\w+)\.so\.\d+)"
)


class BundleError(RuntimeError):
    """The portable package is incomplete or has an invalid input."""


def run_command(*arguments: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(  # noqa: S603 - fixed build tools and local build paths
        arguments, env=env, check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8"
    ).stdout


def library_dependencies(binary: Path, search: tuple[Path, ...]) -> dict[str, Path]:
    output = run_command(
        "ldd", str(binary), env={**os.environ, "LD_LIBRARY_PATH": ":".join(map(str, search))}
    )
    dependencies: dict[str, Path] = {}
    for line in output.splitlines():
        match = re.fullmatch(r"\s*(\S+) => (.+?)(?: \(0x[0-9a-f]+\))?\s*", line)
        if match is None:
            continue
        name, source = match.groups()
        if source == "not found":
            message = f"{binary} requires {name}, which is missing on the build system"
            raise BundleError(message)
        if not HOST_LIBRARIES.fullmatch(name):
            dependencies[name] = Path(source)
    return dependencies


def elf_files(folder: Path) -> list[Path]:
    paths: list[Path] = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        with path.open("rb") as handle:
            if handle.read(4) == b"\x7fELF":
                paths.append(path)
    return paths


def package_owner(path: Path) -> str:
    """dpkg can register either spelling of a library on a merged-/usr system."""
    for candidate in (str(path), str(path).removeprefix("/usr"), f"/usr{path}"):
        result = subprocess.run(  # noqa: S603 - a fixed package database query
            ["dpkg-query", "--search", candidate],  # noqa: S607 - Ubuntu's package database
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
        )
        if result.returncode == 0:
            return result.stdout.split(": ", 1)[0].split(":", 1)[0]
    message = f"No Ubuntu package owns {path}"
    raise BundleError(message)


class Runtime:
    """The AppDir runtime and the Ubuntu packages from which its files came."""

    def __init__(self, stage: Path) -> None:
        self.stage: Path = stage
        self.lib: Path = stage / LIB
        self.packages: set[str] = set()

    def copy(self, source: Path, relative: Path, *, package: str | None = None) -> None:
        target = self.stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.copy2(source, target)
        self.packages.add(package or package_owner(source.resolve()))

    def data(self, source: Path) -> None:
        """Keep the source's path relative to /usr for toolkit data."""
        self.copy(source, RUNTIME / source.relative_to("/usr"))

    def collect(self, roots: list[Path], search: tuple[Path, ...]) -> None:
        """Collect the resolved transitive dependencies reported by the baseline loader."""
        for binary in roots:
            for name, source in library_dependencies(binary, search).items():
                target = LIB / name
                if source.is_relative_to(self.stage) or (self.stage / target).exists():
                    continue
                self.copy(source, target)

    def notices(self, tools: Path) -> None:
        directory = self.stage / APP / "licenses" / "linux"
        directory.mkdir(parents=True)
        _ = shutil.copytree("/usr/share/common-licenses", directory / "common-licenses")
        versions: list[str] = ["binary\tbinary-version\tsource\tsource-version"]
        for package in sorted(self.packages):
            copyright_file = Path("/usr/share/doc") / package / "copyright"
            _ = shutil.copyfile(copyright_file, directory / f"{package}.txt")
            versions.append(
                run_command(
                    "dpkg-query",
                    "-W",
                    "-f=${Package}\t${Version}\t${source:Package}\t${source:Version}",
                    package,
                )
            )
        _ = (directory / "ubuntu-packages.tsv").write_text(
            "\n".join(versions) + "\n", encoding="utf-8"
        )
        _ = shutil.copyfile(
            FILES / "webkit-relocation.patch", directory / "webkit-relocation.patch"
        )
        _ = shutil.copyfile(tools / "runtime-LICENSE", directory / "appimage-runtime.txt")
        for name in ("alpine-packages.txt", "mimalloc-LICENSE"):
            _ = shutil.copyfile(tools / name, directory / name)
        _ = shutil.copyfile(
            FILES / "appimage-extraction.patch", directory / "appimage-extraction.patch"
        )


def stage_graphics(runtime: Runtime) -> None:
    """Include dynamically loaded graphics and GTK modules that ldd cannot see."""
    for name in (
        "libGLX_mesa.so.0",
        "libEGL_mesa.so.0",
        "libEGL.so.1",
        "libGL.so.1",
        "libGLESv2.so.2",
    ):
        runtime.copy(SYSTEM_LIB / name, LIB / name)
    runtime.copy(SYSTEM_LIB / "dri/swrast_dri.so", LIB / "dri/swrast_dri.so")
    runtime.data(Path("/usr/share/glvnd/egl_vendor.d/50_mesa.json"))
    mime_cache = Path("/usr/share/mime/mime.cache")
    runtime.copy(mime_cache, RUNTIME / "share/mime/mime.cache", package="shared-mime-info")
    for path in sorted(Path("/usr/share/icons/Adwaita").rglob("*")):
        if path.is_file() and path.name != "icon-theme.cache":
            runtime.copy(path, RUNTIME / path.relative_to("/usr"), package="adwaita-icon-theme")
    for path in sorted(Path("/usr/share/X11/xkb").rglob("*")):
        if path.is_file():
            runtime.data(path)
    for pattern in ("truetype/dejavu/*.ttf", "opentype/noto/NotoSansCJK-Regular.ttc"):
        for path in sorted(Path("/usr/share/fonts").glob(pattern)):
            runtime.data(path)
    gio_tls = SYSTEM_LIB / "gio/modules/libgiognutls.so"
    runtime.copy(gio_tls, LIB / "gio/modules" / gio_tls.name)
    loader = SYSTEM_LIB / "gdk-pixbuf-2.0/2.10.0/loaders/libpixbufloader-svg.so"
    runtime.copy(loader, LIB / loader.name)
    cache = run_command(str(SYSTEM_LIB / "gdk-pixbuf-2.0/gdk-pixbuf-query-loaders"), str(loader))
    _ = (runtime.lib / "loaders.cache").write_text(
        cache.replace(str(loader), loader.name), encoding="utf-8"
    )
    schemas = runtime.stage / RUNTIME / "share/glib-2.0/schemas"
    for package in ("gsettings-desktop-schemas", "libgtk-3-common"):
        for name in run_command("dpkg-query", "-L", package).splitlines():
            path = Path(name)
            if path.parent == Path("/usr/share/glib-2.0/schemas") and path.is_file():
                runtime.data(path)
    _ = run_command("glib-compile-schemas", "--strict", str(schemas))


def stage_webkit(runtime: Runtime, install: Path) -> None:
    webkit_lib = install / SYSTEM_LIB.relative_to("/")
    for name in ("libwebkit2gtk-4.1.so.0", "libjavascriptcoregtk-4.1.so.0"):
        runtime.copy(webkit_lib / name, LIB / name, package="libwebkit2gtk-4.1-0")
    helpers = install / "usr/libexec/webkit2gtk-4.1"
    for name in ("WebKitWebProcess", "WebKitNetworkProcess"):
        runtime.copy(helpers / name, RUNTIME / "libexec" / name, package="libwebkit2gtk-4.1-0")
    injected = Path("injected-bundle/libwebkit2gtkinjectedbundle.so")
    runtime.copy(
        webkit_lib / "webkit2gtk-4.1" / injected,
        RUNTIME / "libexec" / injected,
        package="libwebkit2gtk-4.1-0",
    )
    gpu = helpers / "WebKitGPUProcess"
    if gpu.is_file():
        runtime.copy(gpu, RUNTIME / "libexec" / gpu.name, package="libwebkit2gtk-4.1-0")
    for name in ("bwrap", "xdg-dbus-proxy"):
        runtime.copy(Path("/usr/bin") / name, RUNTIME / "libexec" / name)


def stage_image(folder: Path, webkit: Path, stage: Path, tools: Path) -> None:
    program = stage / APP
    _ = shutil.copytree(folder, program, symlinks=True)
    window_dir = program / "window"
    _ = (window_dir / window.NAME).rename(window_dir / f"{window.NAME}.bin")
    icon = Path(f"usr/share/icons/hicolor/512x512/apps/{DESKTOP_ID}.png")
    desktop = Path(f"usr/share/applications/{DESKTOP_ID}.desktop")
    for source, target in (
        (FILES / "AppRun", Path("AppRun")),
        (FILES / "random-new-world", Path("usr/bin/random-new-world")),
        (FILES / "window", APP / "window" / window.NAME),
        (FILES / "fonts.conf", RUNTIME / "fonts.conf"),
        (window.DESKTOP / "src-tauri/icons/icon.png", icon),
        (FILES / desktop.name, desktop),
    ):
        (stage / target).parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.copy2(source, stage / target)
    (stage / icon.name).symlink_to(icon)
    (stage / desktop.name).symlink_to(desktop)
    desktop_tools = stage / RUNTIME / "libexec/desktop"
    desktop_tools.mkdir(parents=True)
    _ = shutil.copy2(FILES / "host-open", desktop_tools / "host-open")
    for opener in ("xdg-open", "gio", "gnome-open", "kde-open6", "kde-open5", "kde-open"):
        (desktop_tools / opener).symlink_to("host-open")
    runtime = Runtime(stage)
    stage_webkit(runtime, webkit)
    stage_graphics(runtime)
    runtime.collect(
        [window_dir / f"{window.NAME}.bin", *elf_files(stage / RUNTIME)], (runtime.lib,)
    )
    internal = program / "_internal"
    runtime.collect([program / layout.NAME, *elf_files(internal)], (internal, runtime.lib))
    runtime.packages.update(frozen_ubuntu_packages(folder))
    runtime.notices(tools)
    check_linux_abi(stage)
    issues = allowlist.problems_in_folder(stage, vendored=(f"{APP}/_internal/",))
    if issues:
        raise BundleError(issues)


def frozen_ubuntu_packages(folder: Path) -> set[str]:
    """Include the system libraries already collected into PyInstaller's private folder."""
    toc = folder.parent.parent / "build/pyinstaller/rnw/COLLECT-00.toc"
    (collected,) = cast("tuple[list[tuple[str, str, str]]]", ast.literal_eval(toc.read_text()))
    packages: set[str] = set()
    for name, origin, kind in collected:
        if kind != "BINARY" or not origin.startswith(("/lib/", "/usr/lib/")):
            continue
        source = Path(origin)
        bundled = folder / "_internal" / name
        if not filecmp.cmp(source, bundled, shallow=False):
            message = f"The frozen {name} has a different version from the build host's {source}"
            raise BundleError(message)
        packages.add(package_owner(source.resolve()))
    return packages


def check_linux_abi(stage: Path) -> None:
    """Reject prebuilt wheels or libraries that silently raise the advertised glibc floor."""
    for binary in elf_files(stage):
        versions = run_command("readelf", "--version-info", str(binary))
        needs = versions.partition("Version needs section")[2]
        for match in re.finditer(r"Name: GLIBC_(\d+)\.(\d+)(?:\s|\.)", needs):
            major, minor = int(match[1]), int(match[2])
            if (major, minor) > (2, 35):
                message = (
                    f"{binary.relative_to(stage)} requires glibc {major}.{minor}; the floor is 2.35"
                )
                raise BundleError(message)


def check_webkit_source(webkit: Path) -> None:
    """Refuse a WebKitGTK build made from another source than the packages being attributed.

    The licence notices name the installed ``libwebkit2gtk-4.1-0`` and the source archive is
    fetched for exactly that version, so a build restored from a cache must match it.
    """
    marker = webkit / WEBKIT_SOURCE_MARKER
    if not marker.is_file():
        message = f"{marker} is missing; rebuild WebKitGTK with packaging/linux/build-webkit.sh"
        raise BundleError(message)
    built = marker.read_text(encoding="utf-8").strip()
    installed = run_command(
        "dpkg-query", "-W", "-f=${source:Version}", "libwebkit2gtk-4.1-0"
    ).strip()
    if built != installed:
        message = (
            f"WebKitGTK was built from source {built}, but {installed} is installed; "
            "rebuild it instead of reusing a stale cache"
        )
        raise BundleError(message)


def build_image(folder: Path, webkit: Path, tools: Path, stage: Path, output: Path) -> Path:
    if (
        sys.platform != "linux"
        or os.confstr("CS_GNU_LIBC_VERSION") != "glibc 2.35"
        or os.uname().machine != "x86_64"
    ):
        message = "Build on Ubuntu 22.04 x86-64 to keep the glibc 2.35 baseline"
        raise BundleError(message)
    engine = webkit / SYSTEM_LIB.relative_to("/") / "libwebkit2gtk-4.1.so.0"
    with engine.open("rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as elf:
        if elf.find(b"RNW_WEBKIT_RUNTIME\x00") < 0:
            message = "Use the relocatable WebKitGTK build from packaging/linux/build-webkit.sh"
            raise BundleError(message)
    check_webkit_source(webkit)
    stage_image(folder.resolve(), webkit.resolve(), stage.resolve(), tools.resolve())
    output.mkdir(parents=True, exist_ok=True)
    image = output.resolve() / f"RandomNewWorld-{__version__}-x86_64.AppImage"
    _ = run_command(
        str(tools.resolve() / "appimagetool"),
        "--runtime-file",
        str(tools.resolve() / "runtime-x86_64"),
        "--no-appstream",
        str(stage.resolve()),
        str(image),
        env={**os.environ, "ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1"},
    )
    return image
