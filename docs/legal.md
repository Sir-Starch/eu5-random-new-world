# Distribution and licences

The publication boundary and licensing policy below were established for the released
RNW hub and standalone packages. An unchanged distribution route does not require
repeated general legal reviews or hypothetical blanket guarantees. Review a new
dependency, asset, copying requirement, or distribution route when a change
actually introduces one.

## What is distributed

- The generator, our original code/assets and their source, plus licensed Python,
  Qt and other runtime dependencies with their notices and licences.
- The outlines of four known lands for the land editor (`src/rnw/lands`, 6-12 KB each): the
  shape of a coast cut out of a map picture, with no name, drawing, colour or text of the map. The
  pictures and the recipes are named in `experiments/070-known-lands`; a 2026-11-10 design
  decision established that bare coastline silhouettes are shipped as original vector/mask data.
- The fantasy land model (`rnw/models/fantasy-*.npz`, about 167 MiB: the float16 weights of five
  networks and their settings, [ADR 0014](adr/0014-fantasy-lands.md)). The project trained it
  (experiment 075) on 620 standalone fantasy-continent masks created outside EU5 with an image
  generator; the masks hold only land, sea and their grey edge, and nothing of the game. The
  masks and the training stay local (`local_data/`); the model is our own asset, held in the
  repository and carried by every package. Its runtime adds no dependency.
- The Workshop hub contains the application only. A built world is generated
  from the player's lawful local EU5 installation and stays local. Public packages
  exclude game files, derived map rasters, shaders copied from the installation,
  generated worlds, logs and saves. Archive audits enforce this boundary.
- Compact world files carry the generator's record, atlas, names, settings and
  original previews, not the built game-derived mod. A built-mod transfer is a
  separate local/personal-machine function with explicit compatibility checks
  ([ADR 0010](adr/0010-layered-worlds-and-a-generator-of-its-own.md)).
- Publication of generator screenshots and approved in-game showcase screenshots
  of generated worlds was established on 2026-10-24/26. This does not authorize distributing the
  game's underlying rasters, textures or models. The project is unofficial and
  attributes Europa Universalis V to Paradox.

The downloaded Workshop hub was compared with the prepared upload on 2026-10-29:
all 3,272 file hashes matched, with no world/library files (C441). The player's
existing application library is outside that package.

## Project and dependency licences

Project code is **MPL-2.0** (`LICENSE`, `pyproject.toml`, `native/Cargo.toml`).
Original later-added art and prose use CC BY 4.0. Redistribution of MPL-covered
files preserves their notices and makes their corresponding source available;
the MPL permits a larger work with separately licensed components. There is no
blanket ban on compliant generator redistribution. New contributors sign the
Developer Certificate of Origin.

`packaging/THIRD_PARTY_NOTICES.md`, generated dependency metadata and `licenses/`
travel with the application. Python uses the PSF licence; NumPy/Pillow and other
wheels retain their own licences. Qt/PySide6 uses LGPL-3.0: keep its replaceable
libraries, licence text and source information. PyInstaller's exception applies
to its development/native packaging route. Rust dependency licences are recorded
in the wheel SBOM. Do not relicense third-party or Paradox content as project work.

The Tauri window (ADR 0011) ships in the hub and the native packages. It adds Tauri 2 and
its plugins (MIT/Apache-2.0), the crates it links (their licences, including BSL-1.0 and
MPL-2.0 ones, listed per crate), Svelte (MIT) and bundled Noto Sans and JetBrains Mono fonts
(SIL OFL 1.1). Packages carry `licenses/window/crates.txt` and `npm.txt` with every distinct
licence file of those crates and npm packages. The Windows window carries Microsoft's
`WebView2Loader.dll` 1.0.3800.47, byte-identical to the one in the Microsoft.Web.WebView2 SDK
package; that SDK's licence is BSD-3-Clause-style and its text travels as
`licenses/window/WebView2Loader.txt` [SOURCE nuget.org Microsoft.Web.WebView2 1.0.3800.47,
2026-10-30]. The web views themselves (the WebView2 runtime and WebKitGTK in the original native archive) are system components.
The AppImage and AUR payload from 1.4.0 add a separately replaceable WebKitGTK 4.1, GTK,
software rendering libraries and other runtime files built or collected on Ubuntu 22.04.
`licenses/linux/` carries the package copyright texts, a manifest of exact binary and source
versions, and the WebKit and AppImage runtime patches. Publish the Ubuntu and static runtime source archives
alongside the AppImage. See the
[Linux release procedure](release-process.md#native-linux-distribution).

DOM regression tests use pinned Happy DOM 21.0.4 (MIT; npm metadata and local licence,
2026-11-08). It and its added transitive dependencies are development-only, locked with
integrity hashes, and excluded from the built interface and package notices.

## Reviewed platform terms

The reviewed sources are the [Paradox User Agreement](https://legal.paradoxplaza.com/eula?locale=en)
(2026-01-21 update, §5), [Steam Subscriber Agreement](https://store.steampowered.com/subscriber_agreement/)
(2026-09-10 revision, §6), [Workshop submission information](https://steamcommunity.com/workshop/workshopsubmitinfo/)
and [Mozilla's MPL FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/).
The publication review was completed on 2026-10-28/29 for the free
generator/runtime/original-assets distribution (C437).

C267 preserves limits of the source interpretation and questions about other
scopes, especially redistribution of game-derived worlds. It identifies no
prohibited file in the audited hub and imposes no additional sign-off on that
unchanged package. A newly identified specific conflict should be investigated
on its facts. Account agreement acceptance and Workshop uploads are handled solely
through maintainer-authorized account actions; this document does not perform them.

## Build toolchain: Microsoft SDK and CRT (1.1.0)

The Windows window is built for `x86_64-pc-windows-msvc` with `cargo-xwin`, which fetches the
Microsoft Windows SDK and MSVC runtime libraries when the build runs, on the build machine only.
The packages contain only the compiled window program: no SDK, CRT or other Microsoft file is
redistributed, and the program imports only system DLLs (no Visual C++ redistributable is needed).
The fetched libraries are used under Microsoft's own licence terms, which this review has not
examined in their text. Because no Microsoft SDK or CRT file is redistributed in packages, this
build toolchain arrangement was accepted on 2026-11-02 without blocking publication.

## Workshop page cards

The Workshop cards (`w/*.jpg`, [`make_cards.py`](images/workshop/make_cards.py)) use the generator's own
window, published showcase screenshots, the theme's own textures and the guide's step pictures. The
three compatibility cards also show, at thumbnail size, the public Workshop pictures of *1444 — The Dawn
of Discovery*, *Refined Colonization* and *Just Goods*. They belong to those mods' authors, only label
the links to the mods, and are not project assets or covered by the project's licences. The script records
each picture's address and SHA-256 (read 2026-12-27); the originals stay in gitignored `local_data/`.
Remove a card's picture if its author asks.

## Player's guide website

`website/public` (`rnw.sirstarch.com`) carries original guide text and drawings (CC BY 4.0),
crops of the published showcase screenshots in `docs/images/showcase`, frames of the generator's own
window, two redacted crops of an EU5 **Mods & DLCs** screenshot captured for the guide on 2026-11-04
(without the account name or other parts of the screen), and subsets of Cinzel,
Noto Sans, Noto Serif and Noto Serif CJK under the SIL OFL 1.1. Each subset keeps the font's
name records and `fonts/OFL.txt` lists the copyright notices; no font is sold or renamed. EU5's
interface is named by single words from the game's localisation, as the Workshop text does.
The site carries no game files, rasters or worlds, loads nothing from other hosts and sets no
cookies. fontTools (MIT) builds the subsets; it is a development tool and is not distributed.

## Research records

The [interoperability register](research/interoperability.md) records each touched
closed EU5 format and written binary: purpose, studied structure, source basis
and compatibility without shipping Paradox resources. Extend its relevant entry
when a task changes that work. Do not redo unrelated legal research each session.
External code needs a pinned source and a compatible licence before reuse.

The [distribution review history](archive/distribution-review-history.md) retains
the original licence choice, source checks, screenshot decisions and interpretive
questions. It is risk-analysis history, not a legal opinion or an extra release
checklist. Current source/licence audits are part of [release process](release-process.md).
