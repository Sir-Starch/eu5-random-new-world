# Contributing to Random New World

Thank you for your interest in contributing! This repository uses release-based versioning and maintains world-code compatibility per [ADR 0003](docs/adr/0003-versioning.md). For anything larger than a small bug fix or documentation tweak, please open an issue or discussion first so we can agree on the approach before you spend time on implementation.

All contributors and participants are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Contribution workflow

1. **Fork and branch.** Fork the repository on GitHub and create a focused topic branch from `main`.
2. **Respect repository rules.** Pull requests must satisfy the compatibility, legal, and testing rules below and pass CI.
3. **Keep PRs clean.** Include only code, tests, and documentation intended for the repository:
   - Do **not** include game files, derived outputs, or gitignored local scratch folders (`local_data/`, `generated/`).
   - Do **not** edit maintainer local-profile installation logs such as `experiments/INSTALLED.md`.
   - Do **not** bump the release version in ordinary PRs; summarize user-visible changes under `## Unreleased` in [CHANGELOG.md](CHANGELOG.md).
4. **Sign off commits (DCO).** Every commit must include a `Signed-off-by` line (`git commit -s`), certifying the [Developer Certificate of Origin](https://developercertificate.org/).
5. **Open a pull request** against `main` using the PR template checklist.

## Ground rules

1. **No game files, ever.** Never commit files from an EU5 installation or anything derived from one: map rasters, script excerpts, logs, saves, or generated worlds. Tests use **synthetic fixtures**. Documentation screenshots are permitted only under the redaction and provenance rules in [legal notes](docs/legal.md). When reporting or sharing a world in an issue, paste a **world code** rather than uploading generated files.
2. **Vanilla first.** Fix problems at generation time rather than patching the game installation, and avoid brittle post-generation repair passes. Validators should fail explicitly instead of silently hiding invalid state.
3. **Preserve Old World and world-wrap invariants.** Leave Old World countries and geography untouched outside optional toggles (`Africa`, `Oceania`, and compatible scenario profiles). Preserve continuous world-wrap borders, periodic seam heightmap extension, and independent watershed outlets on each side of the wrap seam.
4. **One generated mod per world.** All generated scripts and world data go into the single output mod folder (with optional read-only scenario detection layered at load/generation time). Do not add extra companion or probe mods.
5. **Check installed game formats carefully.** Never reverse-engineer or bundle prohibited binaries, and document any newly touched closed EU5 file format in [the interoperability register](docs/research/interoperability.md).

## Development setup and checks

You will need Python 3.12+, [uv](https://docs.astral.sh/uv/), a Rust toolchain, and Node.js 20.19+ / 22+ (for the Tauri desktop window in `desktop/`). After cloning your fork:

```bash
uv sync --locked --group dev
make check
```

`make check` runs `ruff format --check`, `ruff check`, `basedpyright` (strict), `pytest`, and `cargo fmt --check`, `cargo clippy -D warnings`, and `cargo test` in `native/`. GitHub Actions runs the same checks on Linux and Windows.

Additional checks depending on what you changed:

- **Desktop window (`desktop/` or bridge/state changes):** build and verify the desktop frontend/bundle (`make desktop`, or `cd desktop && npm ci && npm run build`).
- **Content catalog (`data/content_catalog.toml`):** verify the generated reference stays in sync with `uv run python docs/build_content_reference.py --check` (regenerate with `--write` if needed).
- **World output / EU5 integration (`EU5_GAME_DIR`):** tests marked `eu5` run when `EU5_GAME_DIR` (or `EU5_MAP_DATA`) points to an EU5 installation. See [testing](docs/testing.md) for the full command list.
- **Documentation only:** verify markdown links/anchors and ensure any UI labels, CLI flags, or version references match current source files.

## Epochs and output compatibility

World generation uses a monotonic output **epoch** (`src/rnw/epoch.py`) so a world code reproduces the same map and history for its release. See [ADR 0003](docs/adr/0003-versioning.md):

- Published release epochs are **immutable** (`60`–`64`, covering `1.1.0`–`1.3.0`). Never change output inside a frozen epoch.
- Work on `main` targets `1.4.0` development under active pending epoch **`65`**. If your PR intentionally changes generated world bytes or schema inside the active cycle, update golden digests (`tests/golden/` or the installed-game verification flow documented in [testing](docs/testing.md)) and note it in the PR description.
- Ordinary PRs must not bump `pyproject.toml`, `desktop/package.json`, or `desktop/src-tauri/tauri.conf.json` version numbers; version bumps happen only when preparing a release.

## Performance guidelines

Large-map work must stay fast and within memory limits on consumer hardware:

- Write image/raster passes in horizontal strips or bounded windows rather than allocating redundant full-map arrays.
- Move heavy pixel, geometry, or search kernels to `native/` (`rnw_native`) when pure Python exceeds budget, maintaining parity with reference logic.
- Size thread pools and scratch memory from machine limits via `rnw.resources` ([ADR 0005](docs/adr/0005-native-core.md), [ADR 0006](docs/adr/0006-machine-resources.md)).

## Localization

- Write new player-facing strings in English first (`src/rnw/gui/text.py`, `src/rnw/locales/`).
- Every user-facing generator string ships across all official EU5 languages; read language definitions from the installed game and follow [localization](docs/localization.md) to update catalogues and fingerprints.
- Catalogue files in `docs/workshop/*.bbcode` and `website/content/*.toml` are checked against their English source hashes by `tests/test_workshop.py` and `tests/test_website.py`; update all affected catalogues together or discuss translation updates with maintainers first.

## Documentation & evidence

- Record architectural decisions as an [ADR](docs/adr/). Mark superseded ADRs instead of deleting them.
- Keep subsystem guides in [`docs/`](docs/) and reproducible in-game observations in [`experiments/`](experiments/).

### Evidence labels

Distinguish verified facts from assumptions using the evidence labels in [claims-ledger.md](docs/research/claims-ledger.md) (`[V-GAME]` in-game observation, `[V-LOCAL]` local files/build, `[V-EXEC]` executed tests/runs, `[SOURCE]` external reference, `[INFERRED]`, `[UNKNOWN]`). Dated logs and `docs/archive/` files record historical context and should not be rewritten as new test results.

## Reporting bugs and requesting features

- **Bugs:** use the [Bug report](.github/ISSUE_TEMPLATE/bug_report.yml) template and attach:
  - the **world code** (if applicable);
  - EU5 version and RNW version / platform;
  - the diagnostics archive from `rnw diagnostics-file` or *Settings → Save diagnostics…* in the window. It packs generator logs, the tail of EU5 logs, and a sanitized machine summary (home directory, username, Steam IDs, and emails replaced with placeholders; inspect before sharing).
- **Features:** open a [Feature request](.github/ISSUE_TEMPLATE/feature_request.yml) explaining gameplay motivation and how it fits EU5's vanilla systems.
- **Security vulnerabilities:** report privately via GitHub Security Advisories or email (`starch@sirstarch.com`) per [SECURITY.md](SECURITY.md).
