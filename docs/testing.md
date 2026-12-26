# Verification during development

Use the checks that establish the behavior changed by the task. Historical
experiment statuses retain their date/build; they are not an instruction to
rerun all experiments or reopen release acceptance. Prior releases (1.0.0–1.3.0) passed
tagged CI and published archive audits.

## Choose checks by change

| Change | Useful verification |
|---|---|
| Documentation only | Read the changed current guidance, validate local links/anchors and examples; generated documentation checks if relevant |
| Application or packaging code | Relevant regression tests, then locked sync and `make check`; packaged generator self-test for affected layouts |
| Generated world output | Synthetic regressions, affected goldens, installed-game reference/output checks and epoch policy in ADR 0003 |
| Performance or parallel kernels | Equality with `tests/reference/`, thread-count parity and a relevant resource measurement |
| Game patch or serializer input contract | Installed version/build, input fingerprint and changed-file inspection; relevant read-only game tests |
| A specific engine-only question | Existing saved logs/saves first; one bounded manual in-game check only if the task depends on evidence unavailable offline |

Run the full code/package checks once after the implementation stabilizes. Repeat
when new code, failures or unresolved concerns justify it. A documentation edit
needs no binary rebuild, VirusTotal resubmission, reference export or profile update.

## Commands

```sh
uv sync --locked --group dev
make check
uv run rnw --help
```

`make check` runs formatting, lint, strict Python types, Python tests, Rust format,
clippy and tests. `make desktop` checks the Tauri window (ADR 0011): Svelte/TypeScript types, Vitest, the
production build and the Rust shell's format, clippy and tests. Run
`RNW_DATA=/path/to/library-copy npm run dev` in `desktop/` to review it in a browser. After
`npx tauri build --no-bundle` in `desktop/`, `uv run rnw gui` opens that build and
`QT_QPA_PLATFORM=offscreen uv run python -m rnw.gui --self-test` checks both windows; package
self-tests require the Tauri window. The real window can be captured without a display in
`dbus-run-session kwin_wayland --virtual` with `spectacle -b -n -f`. CI runs Linux/Windows checks and package self-tests. The 1.0.0 verification passed 2,142 Python tests with 14 optional skips and 23 Rust tests
(C438); 1.1.0 passed 2,341 Python tests; the 1.2.0 candidate passed 3,137 Python tests with
19 optional skips and 29 Rust tests (C524); these are dated baselines, not permanent expected test counts.

Optional read-only game-input checks:

```sh
EU5_GAME_DIR=/path/to/game uv run pytest -q tests/test_local_install.py
RNW_REPRODUCE=1 EU5_GAME_DIR=/path/to/game uv run pytest -q tests/test_local_install.py -k reference
RNW_LAYERS=1 EU5_GAME_DIR=/path/to/game uv run pytest -q tests/test_local_install.py -k layers
```

`-k reference` also makes every older selectable epoch whose golden matches the installed map
fingerprint (`-k older_epochs` for those alone), with
`Settings.algorithm` set to it and compares the result with that epoch's frozen golden: the
proof that its gate still makes the old bytes ([ADR 0013](adr/0013-experimental-features-and-epoch-choice.md)).
`tests/test_epoch_selection.py` and `tests/test_epoch_controller.py` need no game: the window of
epochs, the switches, the stamps and what the controller makes of the choice.

The reference export compares the current epoch with `tests/golden_world.json` on
EU5 1.4.10. RNW 1.4.2 uses epoch 67. `tests/golden_world_1.4.7.json` records an earlier epoch-64 reference on EU5
1.4.7. The frozen
epoch-67, epoch-66, epoch-65, epoch-64, epoch-63, epoch-62, epoch-61, epoch-60 and epoch-59 references are preserved in `tests/golden_world_epoch67.json`, `tests/golden_world_epoch66.json`, `tests/golden_world_epoch65.json`, `tests/golden_world_epoch64.json`, `tests/golden_world_epoch63.json`,
`tests/golden_world_epoch62.json`, `tests/golden_world_epoch61.json`, `tests/golden_world_epoch60.json` and `tests/golden_world_epoch59.json`. The layer check compares land/resources/peoples
rerolls. They take substantially longer than synthetic tests and need the local
game inputs; use them when those outputs are affected. Do not rewrite a frozen
epoch's reference to make a failure pass. See [ADR 0003](adr/0003-versioning.md).

Tests use synthetic fixtures in Git. Actual game rasters, saves, logs and exports
stay local. `tests/test_native.py` compares native kernels with independent
references. Content, localization, world-code, library/recovery, path safety and
packaging have subsystem tests in `tests/`; consult current test files rather
than a historical catalogue of file names. `docs/build_content_reference.py --check`
checks the generated content reference.

## Packages and engine observations

The generator's `--self-test` exercises the window, native kernels and world
codes without launching EU5. The release workflow runs native and Windows-layout
self-tests and archive allowlist/checksum checks. Self-tests do not establish all
engine behavior; manual in-game sessions and their logs supply that separate evidence.
Synthetic cross-platform goldens are checked in CI. Real-world reproduction also
records the game inputs and image encoding/pixel digests; do not broaden a result
beyond what its actual comparison measured.

The hub's classic window is checked under Valve's, GE and CachyOS Proton from a built hub in a
fresh prefix (`proton run` with a new `STEAM_COMPAT_DATA_PATH`): start `generator/python/pythonw.exe`
by its absolute path with a short script that sets `QT_QPA_PLATFORM=offscreen` (Proton drops that
variable), points `sys.stdout` at a file and runs `rnw.gui --self-test` with `runpy`. Do not use the
launcher, whose error box opens on the desktop. [C553](research/claims-ledger.md) lists the results.

Agents must not launch or control EU5, its console or its playsets. If new game
observation is necessary, prepare a normal generated world with its library and
recovery receipt. Provide a concise manual verification session with console shortcuts
where practical, then read the complete relevant logs yourself. Capture the exact
RNW version/code, EU5 build and scope of the observation. Preserve existing worlds
and saves. No standalone probe/companion mods, campaign-length requests or automatic
manual-test backlog follows from an `UNKNOWN` entry.

A log warning is a lead until attributed: compare a suitable vanilla/session
baseline and reproduce the affected behavior. A concrete failing invariant or
reproducible RNW defect needs a fix; an unrelated inherited warning does not prove
one. Historical reproductions remain in [experiments](../experiments/README.md),
[research](README.md#research-and-evidence) and the
[archived validation protocol](archive/validation-protocol-0.x.md).
