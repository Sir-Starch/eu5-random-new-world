# Agent instructions

## Start here

RNW **1.3.0** is released on [GitHub](https://github.com/Sir-Starch/eu5-random-new-world/releases/tag/v1.3.0)
and published on [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3829217331)
(optional generation of Africa and Oceania beside or instead of America, reworked Tauri window,
natural wastelands, upgraded rivers/climates/location spacing, Proton ICU forwarder, and Settings
select overflow fix; 1.2.2, 1.2.1, 1.2.0, 1.1.0, and 1.0.0 are earlier releases).

The **1.4.0 release candidate** uses output epoch **65** (`src/rnw/epoch.py`).
See the [candidate notes](docs/releases/1.4.0.md) and [release process](docs/release-process.md).
Published release epochs are **60** (1.1.0), **61** (1.2.0), **62** (1.2.1),
**63** (1.2.2), and **64** (1.3.0) per [ADR 0003](docs/adr/0003-versioning.md). The generator targets
**EU5 1.4.\***, latest verified **1.4.10 / Steam build 27086590**, including Across the Pillars
([audit](docs/research/compatibility-1-4-10.md); prior [1.4.9 audit](docs/research/compatibility-1-4-9.md)), plus optional **1444 — The Dawn of Discovery**
scenario compatibility (`--mod-dir`). Check the installed game build before work that depends on
game files, and audit changed inputs after a game patch.

Read [docs/README.md](docs/README.md) for the document map and
[architecture](docs/architecture.md) for module ownership and invariants.
Read the relevant subsystem document for the task. The generator's primary window is the Tauri
window in `desktop/` ([ADR 0011](docs/adr/0011-tauri-window.md)); the classic Qt window stays as
its fallback, opened when chosen or when the Tauri window cannot open (`rnw.gui.start`). Both
drive the same controller; keep both working.

## Current instructions and historical evidence

- Explicit instructions from the user for the current task take precedence. Follow
  [CONTRIBUTING.md](CONTRIBUTING.md) and accepted ADRs; later accepted decisions supersede
  conflicting earlier ones ([ADR 0003](docs/adr/0003-versioning.md) governs versions and epochs).
- `docs/archive/`, dated research reports, experiment records, and the research log preserve
  historical evidence. Old TODOs, acceptance gates, `NOT-RUN`, and `UNKNOWN` entries are
  historical context rather than active assignments or release holds unless linked to a concrete
  current defect, failing check, or missing dependency.
- Preserve evidence honestly: keep each record's version, date, and observed scope. Consult later
  corrections and current code before treating an older finding (such as an early D0/1.4.1 note)
  as applicable to the current generator.

## Product invariants

- Generate genuine New World geography and societies while preserving the Old World; Africa and
  Oceania are replaced only when switched on by the user. Ownership randomization and the D0
  exporter are diagnostic tools.
- **Vanilla first.** Fix generated content at construction. Validators fail explicitly; do not add
  silent fallbacks or post-generation repair layers. Never patch the game installation. Minimal
  optional shader/GUI/define overrides may implement features that vanilla data cannot express
  (such as the selection-screen cover); generate them locally from the installed game, require
  their anchor, and keep them out of the repository and public packages.
- **World wrap.** Keep continuous identities and the seam-route hang fix. Keep the restored
  periodic primary-heightmap extension used for visual seam concealment. The boundary seam fissure
  also reproduces in vanilla and is an accepted engine rendering limitation. Use independent river
  watersheds with real outlets on each side; never cut completed channels, invent inland mouths,
  or insert an artificial strait. Further investigation belongs in the
  [wrap dossier](docs/research/map-wrap-dossier.md).
- **One enabled mod per world.** Generated gameplay scripts and content belong to the generated
  world mod (with optional read-only compatibility layers such as the 1444 scenario profile).
  The distribution hub contains only the generator and is not enabled in a playset. Do not create
  companion/probe mods; use normal generated worlds with the relevant diagnostic flags for testing.
- **Languages.** Read the game's official languages from the installation. Develop English text
  first, then update every affected catalogue and source fingerprint before shipping. See
  [localization](docs/localization.md).
- **Versioning.** Ordinary commits do not bump the version. Collect changes under `CHANGELOG.md`
  (*Unreleased*) and bump once for a release target: PATCH for compatible fixes, MINOR for
  compatible new capabilities, MAJOR for public-contract breaks. Output changes update goldens and
  stay inside the current cycle's pending epoch until release, when the epoch freezes once.
  Published tags, epochs, goldens, and downloads are immutable ([ADR 0003](docs/adr/0003-versioning.md)).
- **Performance.** Use strips, bands, and bounded native kernels for large-map work. Preserve
  equality with reference implementations. Size work from the machine's resources
  ([ADR 0005](docs/adr/0005-native-core.md), [ADR 0006](docs/adr/0006-machine-resources.md)).

## Verification and local testing

Agents must **not launch or control EU5**, including its console. Read-only game files, logs,
saves, offline tests, and the generator's own offscreen self-test are permitted. A Wine generator
self-test is not an EU5 launch.

Use checks appropriate to the change:

- **Code/package changes:** run `uv sync --locked --group dev && make check` (format, lint, strict
  types, Python and Rust tests), plus `make desktop` when modifying `desktop/` or UI contracts.
- **World output changes:** run the relevant installed-game reference/output checks when
  `EU5_GAME_DIR` is available ([testing](docs/testing.md)).
- **Content catalog edits:** run `uv run python docs/build_content_reference.py --check`.
- **Documentation-only edits:** check markdown links/anchors and content accuracy; do not trigger
  a generator rebuild, binary scan, reference world build, or local profile installation.

**Local Steam staging (only when explicitly requested):** Upstream/maintainer workflows sometimes
install test candidates into a new `rnw_exp_world_*` folder (preserving existing worlds, saves,
settings, and playsets) or update a local `rnw_exp_hub` test hub via
`uv run python packaging/update_local_hub.py --profile PROFILE` (which refuses to run while EU5 is
running; never bypass that check or kill the game). Do **not** touch local Steam folders or edit
[experiments/INSTALLED.md](experiments/INSTALLED.md) unprompted, and keep personal machine logs out
of contributor PRs.

When manual in-game verification is genuinely needed beyond logs, saves, and offline checks,
provide concise verification steps and console shortcuts where helpful; avoid requesting long
campaigns or unnecessary manual test lists.

## Evidence, distribution, and commits

- Record consequential findings and decisions in the relevant authoritative document using
  `[V-GAME]` (human in-game observation + EU5 version), `[V-LOCAL]` (local files + build),
  `[V-EXEC]` (verified execution/tests), `[SOURCE]` (URL/date/version), `[INFERRED]` (from
  premises), or `[UNKNOWN]` where certainty matters. The [claims ledger](docs/research/claims-ledger.md)
  indexes project-wide historical and verification claims. Distinguish syntax, loading, and
  gameplay evidence.
- **No documentation spam.** Update existing current sections rather than duplicating long status
  narratives across `AGENTS.md`, the roadmap, the ledger, logs, and experiments. Keep reproducible
  results and decisions; omit routine command diaries.
- Document any newly touched closed EU5 format or written EU5 binary format in the
  [interoperability register](docs/research/interoperability.md) before shipping.
- Public packages contain only project code/assets and licensed dependencies. Game-derived worlds,
  raw game files, map rasters, logs, and saves stay local in gitignored `local_data/`, `generated/`,
  or temporary folders. Tests must use synthetic fixtures. Documentation screenshots follow the
  policy in [legal](docs/legal.md): they may show the game's and generator's UI (including thread
  and memory counters), but must crop or redact hardware/device models, OS build details, usernames,
  and local filesystem paths before entering the repository.
- Review third-party assets, dependencies, binaries, or distribution mechanisms carefully against
  existing legal/packaging policies before adding them; pin external revisions, sources, and
  licences before reusing code.
- Local commits on the working branch require `Signed-off-by`. Pushing, creating tags/releases,
  publishing to Steam Workshop, or operating external accounts require explicit user authorization.

## Git discipline

- **Commit completed tasks.** When working on a local branch or `main`, leave finished work
  committed cleanly with `git commit -s` (`Signed-off-by`) and a substantive commit message
  explaining what changed and why.
- **Integrate cleanly.** Unless working on a dedicated branch requested by the user (such as a
  topic branch for a pull request), merge completed work into `main`, verify the integrated state,
  and remove temporary branches or worktrees you created.
- **No unmerged or uncommitted completion.** Do not treat a task as finished while your intended
  changes remain uncommitted or stray temporary branches/worktrees remain uncleaned. If integration
  is blocked, report the blocker explicitly.
- **Pre-completion check.** Before finishing, run `git status`, verify your commits are on the
  expected branch (`main` by default), and confirm no leftover temporary branches or worktrees
  created during the session remain.
- **Pre-release audit.** Before cutting a release, audit unmerged branches, worktrees, uncommitted
  changes, and any potentially stale outputs across the repository.
- **Preserve others' work.** Never delete, reset, or overwrite uncommitted changes or existing
  worktrees belonging to the user or other contributors.
