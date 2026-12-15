# Release process

## Published baseline

[RNW 1.0.0](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.0.0)
is the first stable release, published 2026-10-29 from tag `v1.0.0` at
`73ba1bc992c3a6dea03efb26c5de68876097d8c2` (epoch 59). Its tagged CI passed;
uploaded asset digests and checksums were verified again after download.
The released product and publication-rules checks were completed prior to publication, and the [Workshop hub](https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331)
was downloaded and verified to match the prepared hub archive.

[RNW 1.2.0](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.2.0)
(epoch 61, EU5 1.4.7 / Steam build 26377361) was published on 2026-11-09 from tag `v1.2.0` at
`c50ebda76bcd02ca9cc2b169dc209531a10a0369`, built by the tagged workflow run 42551734576 (C524,
C525). The candidate cycle needed fixes at new SHAs (Windows CI decoding, the release workflow's
tags and macOS runner, two flaky tests); the release assets come from the tagged run, whose archives
and Windows binaries differ from the candidate run's, so scans use the tagged run's hashes. The
release was created as a draft, its assets were downloaded and checked, then it was published.

[RNW 1.2.1](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.2.1)
(epoch 62, EU5 1.4.7 / Steam build 26377361) was published on 2026-11-10 from tag `v1.2.1` at
`451d7442f13b84fc7acef68af8326cc83354b6f7`, built by the tagged workflow run 42737379357 (C528). It is
a hotfix: main equalled `v1.2.0` in code, so the fix was made on main and the next PATCH taken
(ADR 0003). The candidate dispatch (run 42735744666) and general CI (run 42735719028) passed on the
same commit at the first attempt; the release assets come from the tagged run, scanned by exact hash.
The window and the native module came out with new hashes, so they were scanned again; the launcher is unchanged.

[RNW 1.2.2](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.2.2)
(epoch 63, EU5 1.4.7 / Steam build 26377361) was published on 2026-11-11 from tag `v1.2.2` at
`838f656471c71a77ff4bd9044e9d27fef7dcbd84`; its tagged workflow run 43076755252 passed all five
jobs (C532). The six public assets were downloaded after upload and verified against the combined
`SHA256SUMS`. Exact archive and Windows-binary hashes are in the [release notes](releases/1.2.2.md).
VirusTotal reports no detections for the launcher and native module. Trapmine reports the Tauri
window's low-confidence `suspicious.low.ml.score`, reviewed and accepted as a false positive
against the reproducible CI build on 2026-11-11. This release was later superseded by 1.3.0.

[RNW 1.3.0](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.3.0)
(epoch 64, EU5 1.4.\* / latest verified 1.4.9, Steam build 26655995) was published on 2026-11-26 from tag `v1.3.0` at
`ee19fb850c4eb90d1f9bb2980251cedd068c4fb3`; its tagged workflow run 45818083592 passed all five
jobs, and the Discord announcement run 45821456094 succeeded (C565). All five archives passed
`packaging/release.py audit` and the combined `SHA256SUMS` checks both from the draft and after
publication. Exact archive and Windows-binary hashes are in the [release notes](releases/1.3.0.md).
VirusTotal reports no detections for the launcher and native module, and Trapmine reports
`suspicious.low.ml.score` on `generator/window/random-new-world.exe`, reviewed and accepted as a
false positive against the tagged CI build on 2026-11-26. Both the Steam Workshop 1.3.0 hub and the
rebuilt `v1.3.0` player's guide site (`rnw.sirstarch.com`) are published.

[RNW 1.4.0](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.4.0)
(epoch 65, EU5 1.4.\* / latest verified 1.4.10, Steam build 27086590) was published on 2026-12-10 from tag `v1.4.0` at
`f7028f8a5e7eb7fb82a89c38fce5c2fd7cc91343`, using the verified nine-job workflow run `48497652628` on that same commit.
All archives passed `packaging/release.py audit`, AppImage allowlist checks, and consolidated `SHA256SUMS` checks.
Exact archive and Windows-binary hashes are in the [release notes](releases/1.4.0.md). The Steam Workshop item `3829217331`
was updated with the new avatar, versionless titles, and 11 localized descriptions including `1444 — The Dawn of Discovery` support.

[RNW 1.4.1](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.4.1)
(epoch 66, EU5 1.4.\* / latest verified 1.4.10, Steam build 27086590) was published on 2026-12-15 from tag `v1.4.1` at
`80002d27aed8c935e73016bb9948161244176b39`, using the verified nine-job workflow run `49432355024` on that same
commit, as for 1.4.0. The tagged run `49470600057` missed the WebKitGTK cache and rebuilt it for about
3.7 hours; its assets were not used, and the cache fix is described under *Native Linux distribution*.
All archives passed `packaging/release.py audit`, the AppImage allowlist check and the combined `SHA256SUMS`,
first locally and again after download from the draft release. Exact archive and Windows-binary hashes are in the
[release notes](releases/1.4.1.md). VirusTotal reports no detections for the launcher and native module, and
Trapmine reports `suspicious.low.ml.score` on `generator/window/random-new-world.exe`, reviewed and accepted as a
false positive by the release maintainer on 2026-12-15. The Discord announcement run `49475939740` succeeded.
The release maintainer uploaded the Workshop hub. On 2026-12-15 the eleven localized descriptions of item
`3829217331` were then updated through the Steamworks API (the requirements line names RNW 1.4.1): every
submission returned `EResult=1`, and uncached queries matched the outgoing text, with titles, preview URLs and
visibility unchanged. The AUR package `eu5-random-new-world-bin` 1.4.1-1 was pushed from the *candidate* run's
`RandomNewWorld-AUR` artifact, because that run's AppImage is the published one: its `sha256sums` equal the
public AppImage's digest `6bcf6e64…`, which the tagged run's recipe would not. The `v1.4.1` player's guide was
deployed to `rnw.sirstarch.com` with Wrangler from the committed `website/public/`; the English, Russian and
Japanese pages show 1.4.1, an unknown path returns the 404 page and the security headers are present. [V-EXEC]

| Field | Stable value |
|---|---|
| Public name | Random New World (RNW) |
| Mod ID | `sirstarch.randomnewworld` |
| Maintained local hub folder | `rnw_exp_hub` |
| Workshop item | `3829217331` |
| Game target for 1.0.0 | EU5 1.4.5 / Steam build 26211608 |

The updater accepts the old internal `rnw_exp_hub` ID when replacing that local
hub; new packages write the public ID. The player enables a generated world,
not the hub. Workshop downloads do not include a world library.

## Prepare a release cycle

Use [ADR 0003](adr/0003-versioning.md) to choose the product target from the whole
batch: PATCH for compatible fixes, MINOR for new compatible capabilities, MAJOR
for public-contract breaks. Ordinary main commits collect Unreleased notes and
do not each increase the version. Documentation-only maintenance can keep the
published version. Frozen tags and downloads are immutable.

- Implement and verify the requested scope. Known limitations stay disclosed;
  historical experiment checkboxes are not outstanding acceptance requests.
- Keep `pyproject.toml`, lockfile and package metadata consistent. Refresh affected
  output goldens; freeze the cycle's pending epoch/reference when needed. Application
  or hub-metadata changes do not automatically change the world algorithm epoch.
- Run relevant local checks and `make check` for code/package changes. Recheck the
  installed-game contract when game inputs or serializers change. Do not request
  manual game sessions solely because a historical detail is unobserved.
- Update changelog, `update.summary` in `src/rnw/gui/text.py`, player guidance and affected
  official-language catalogues. The README describes the product; release notes describe that
  release. Point `RELEASE` in `website/sitegen.py` at the new tag and rebuild the
  [player's guide](../website/README.md) once that tag exists.
- Audit the actual package contents, licence notices and sources. Revisit terms
  only for a specific change affecting the accepted distribution boundary
  ([legal notes](legal.md)). Generated worlds and game assets remain local.

## Build, publish and verify

> **Upstream vs. forks:** GitHub release workflows run on forks as well as upstream (though
> community Discord, Steam Workshop `3829217331`, and Cloudflare `rnw.sirstarch.com` deployments
> are specific to upstream maintainer accounts).

Push/release/account authorization is task-specific and requires explicit confirmation from the
release maintainer. An explicit request to publish a GitHub release covers its source/tag push,
release creation, and asset upload. Workshop account actions remain manual maintainer steps.
Agents must not launch or control EU5 to publish or test.

1. Start the release workflow with numeric target `vMAJOR.MINOR.PATCH` and the
   **full candidate commit SHA** in `commit`; the tag need not exist. With `commit`
   empty, the workflow requires the actual tag. General Linux/Windows CI and the
   release workflow must pass on the candidate. Fix a failed candidate under the
   same unpublished target at a new SHA.
2. Inspect the archives and self-test results. Record exact source/run identities
   and SHA-256. Never infer which build an arbitrary same-version file came from.
3. After acceptance, tag the reviewed clean commit. Push the stable tag once and
   verify the tagged workflow. It builds native archives, the AppImage and AUR recipe,
   the Windows standalone and Workshop/Proton layouts, and a Python source distribution.
   Publication is a separate step. A failed frozen release is fixed under another version.
4. Audit the downloaded archives against one `SHA256SUMS` file. The assets are the
   project source snapshot, the application archives and `SHA256SUMS`. The release
   notes give the candidate commit, the release workflow run and the SHA-256 of each
   archive and Windows binary, with its scan report.
5. Check every project Windows binary with VirusTotal for its **exact hash**:
   the launcher `Random New World Generator.exe`, the native `rnw/_native.pyd` and
   the Tauri window `window/random-new-world.exe` (built from `desktop/`). Reuse an
   existing report for unchanged bytes. A detection on any of them blocks publication
   until it is resolved or reviewed and accepted as a false positive by the release maintainer. Record engine failures/timeouts as unknown results. A whole-archive or
   every-file scan, API key, code signing or universal antivirus acceptance is not
   a publication prerequisite. Source/dependency audits and self-tests remain
   separate checks. Windows unsigned status is disclosed.
6. Create the GitHub release, attach the checked assets and notes, then publish.
   Download the posted assets once and verify checksums. Record the release URL
   and tag/commit. The CI-only macOS build is not an offered game/platform route.
7. Publishing the release also announces it in the community's Discord:
   `.github/workflows/discord-release.yml` ([`packaging/discord_release.py`](../packaging/discord_release.py))
   posts one message to the channel behind the repository secret `DISCORD_RELEASE_WEBHOOK`: a
   ping for the *Release Ping* role, the opening of the release notes and links to the Workshop
   item and the guide. A draft is never announced and a pre-release never pings. The workflow is
   separate from the release workflow, so it cannot fail a release. To post a release again, run
   it by hand with the tag; a manual run pings nobody unless asked to.

Documentation-only status updates after publication do not require rebuilding the
released binaries, moving the tag, changing the version or rescanning them.

## Native Linux distribution

The 1.4.0 workflow builds `RandomNewWorld-<version>-x86_64.AppImage` on Ubuntu 22.04
(glibc 2.35). The AppImage includes Python, the generator's native extension, Qt,
GTK/WebKitGTK 4.1 and its subprocesses, and software rendering. A static type-2 runtime
mounts the image with FUSE when available and extracts into a private temporary directory
otherwise. The host supplies the Linux kernel, glibc and the graphical session. The Tauri
subprocess sandbox needs a host policy that permits user namespaces. Support is scoped to
x86-64 glibc desktops. The existing Linux tarball remains the system-WebKitGTK build.

For a local candidate on Ubuntu 22.04, install the build dependencies with
[`build-dependencies.sh`](../packaging/linux/build-dependencies.sh) and build the usual
`dist/RandomNewWorld` folder. Build the patched WebKitGTK under `build/portable-webkit` with
[`build-webkit.sh`](../packaging/linux/build-webkit.sh). Fetch appimagetool and build the
static runtime in the Alpine build container, using the exact invocation and inputs in
[the release workflow](../.github/workflows/release.yml). Then run the AppImage and AUR
packaging steps from that workflow. It verifies both application windows and the CLI, including
rendered Tauri content and its WebKit subprocess on clean Ubuntu and Debian test environments
without system WebKitGTK, Qt or FUSE. The Arch job builds and installs the AUR package and runs
the same check in headless Weston over Wayland.

The patched WebKitGTK takes about 3.7 hours to build, so the workflow caches it
(`.github/actions/webkit`). The cache key is the Ubuntu **source version** of `libwebkit2gtk-4.1-0`
plus the hashes of `build-webkit.sh` and `webkit-relocation.patch`; a release rebuilds WebKitGTK
only when Ubuntu ships a new WebKitGTK source or the recipe changes. `build-webkit.sh` records the
source version in the install, and `release.py appimage` refuses an install that does not match the
host's package, so a stale restore cannot be attributed to the wrong source archive. [V-EXEC
2026-12-15] The earlier key hashed every installed package after `apt-get upgrade`. The
1.4.0 candidate, the 1.4.0 tagged run and the 1.4.1 candidate built the same WebKitGTK source
(2.50.4-0ubuntu0.22.04.1) and each got a different key, so every one rebuilt it (3.7–3.9 hours).
Two GitHub rules shape the rest: a tag can read only caches saved on `main` or on that tag, and a
cache that nobody has used for 7 days is removed. `.github/workflows/webkit-cache.yml` therefore
restores the cache on `main` every third day and builds it when a new WebKitGTK source appears, so
a release finds it. Before tagging, check with `gh cache list` that a `webkit-ubuntu-22.04-<source
version>-…` cache exists for the current Ubuntu version (`apt-cache policy libwebkit2gtk-4.1-0`).

[V-EXEC 2026-12-06] The 1.4.0 development AppImage built with WebKitGTK 2.50.4
passed the CLI, the classic Qt self-test and the rendered Tauri check on clean Ubuntu 22.04
and Debian 12 (X11). The AUR recipe built and installed that same payload on Arch Linux
and passed those checks on Wayland, including the bundled fonts in the window decoration.

For publication, attach the AppImage and both matching runtime source archives from the
**tagged** run and include their hashes in the consolidated `SHA256SUMS`. The Ubuntu archive
contains the corresponding sources named in the payload's `licenses/linux/ubuntu-packages.tsv`.
The type-2 runtime archive includes the runtime source, static FUSE and SquashFS dependencies,
build recipe, and the Alpine build packages' versions. Audit the AppImage by extracting it to a
scratch directory with `--appimage-extract` and checking `squashfs-root/` with
`packaging/allowlist.py`.

After verifying the public AppImage's SHA-256, use the `RandomNewWorld-AUR` artifact of the
run whose AppImage was published (the tagged run, or the candidate run when its assets were
published, as for 1.4.0 and 1.4.1); its `sha256sums` must equal the public AppImage's digest.
It contains `PKGBUILD` and `.SRCINFO` for `eu5-random-new-world-bin`. The recipe
checks the GitHub asset's digest and extracts it at package build time, then installs the
extracted runtime and desktop entry. The AUR upload requires separate authorization.

## Workshop page and updates

Upload the generator hub only. Use tags **Map**, **Gameplay**, **Utilities** and
**Alternative History**, the hub's `.metadata` preview and the reviewed descriptions in
`docs/workshop/<language>.bbcode`. Translation
`source:` headers are internal and omitted when pasting; the English file has none.
Release archives do not carry a separate Workshop-text bundle; the texts are pasted
from `docs/workshop/` with those headers left out. The hub does not require a separate README to be usable: its
metadata gives the launch instruction, and the page carries the full guide.

For each localized title or description update, set `SetItemUpdateLanguage` and
submit **both** `SetItemTitle` and `SetItemDescription` on the same update handle.
Keep the localized Workshop title without a generator version number so it is never mistaken for
a game version:
**[RNW] Random New World + Oceania + Africa** for `english`, `braz_por`, `french`,
`german`, `polish`, `spanish` and `turkish`, where players search by the English
mod name; **[RNW] Случайный Новый Свет + Океания + Африка** for `russian`;
**[RNW] 随机新大陆 + 大洋洲 + 非洲** for `simp_chinese`;
**[RNW] ランダム新大陸 + オセアニア + アフリカ** for `japanese`; and
**[RNW] 무작위 신대륙 + 오세아니아 + 아프리카** for `korean`. Snapshot the live texts
first; a title-only update resubmits that language's existing description exactly. Omitting one field can
clear it: the 2026-11-12 repair reproduced this for a description, then restored
it from the snapshot. After submission, query every official language without
cached responses and verify both fields, plus the preview URL. See
[Steamworks title and language APIs](https://partner.steamgames.com/doc/api/ISteamUGC#SetItemTitle)
and the [repair record](workshop-description.md).

The hub's `.metadata/metadata.json` tags and the Workshop publication's tags are
separate. Uploading the hub files does not establish that the publication's
categories changed. Submit the complete tag list with
[`ISteamUGC::SetItemTags`](https://partner.steamgames.com/doc/api/ISteamUGC#SetItemTags)
and `SubmitItemUpdate`, then query the item without a cached response and check
its public page. A tags-only update needs no content upload or binary rebuild.

[V-EXEC] On 2026-11-03, an authorized tags-only update of item `3829217331`
returned Steam `EResult=1`. An uncached UGC query and the public page both showed
**Map**, **Gameplay**, **Utilities** and **Alternative History** (previously only
**Map**). All eleven descriptions, titles, preview URLs and visibility values
matched their pre-update snapshots. Local evidence: ignored
`local_data/workshop-tags-2026-11-03/`.

For a preview-only update, prepare the 512×512 image with `packaging/hub.py`'s
`write_thumbnail` from `packaging/assets/rnw-avatar.png`. A maintainer can submit a
SteamCMD VDF containing only `appid` (`3450310`), `publishedfileid` (`3829217331`)
and `previewfile` (the image's absolute path). Omit `contentfolder` and unrelated
fields so the update changes only the preview, as described in the
[Steamworks guide](https://partner.steamgames.com/doc/features/workshop/implementation#SteamCmdIntegration).
This needs no new generator release or hub rebuild. Keep the source avatar updated
for future packages; published release archives and tags remain frozen.

For later updates preserve the public mod ID and existing Workshop item, use the
reviewed package for the new release and check the downloaded item. Do not upload
`rnw_exp_world_*`, game-derived data, local library records or diagnostics. The
release maintainer manages the Steam page and its visibility; record only actions/results
actually observed. Completing an upload/download check is a publication step,
not a reason to declare the already-prepared product unready.
