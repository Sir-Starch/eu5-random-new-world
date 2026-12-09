# EU5 1.4.10 compatibility check

Audit date 2026-12-09. The installed public branch reports Steam build **27086590**
(`binaries/checksum.txt` `f725c00105c8073fba64ecb18a8f49df`, commit `85ed39f3448d73faff9fff75502de4b16080401f`). [V-LOCAL]

Of the ten map-contract files, only `game/in_game/map_data/location_templates.txt` changed
(`3,754,048` bytes, SHA-256 `e2aa09feeb4416a0599b0b39b225c533e2e5b2dfb4f99ea778f7ea99a203af61`).
The exact 1.4.10 map-contract fingerprint is
`b3fc6ef059f230ca648958a5fa6a52d5eef2a33c346dd06574fdedcb60424f80`, added to `KNOWN_BUILDS` in
`src/rnw/eu5_export.py`. Selection-screen shader and GUI anchors (`00_graphics.txt`,
`map_markers.gui`, `terra_incognita.shader` and `.fxh` targets) were unchanged. [V-LOCAL] [V-EXEC]

Across the game tree, Steam committed `1,340` updated files and `12` deletions, including
`game/main_menu/setup/1337/07_cities_and_buildings.txt`, `common/`, `events/`, localization,
and `Across the Pillars` (`D009_across_the_pillars`). In
`game/dlc/D009_across_the_pillars/in_game/common/scripted_geography/d009_golden_century.txt`,
EU5 1.4.10 added `trans_saharan_trade_geography` (covering `maghreb_region`, `sahel_region`,
`guinea_region`, and `egypt_region`, referenced by `adu_charter_saharan_trade_house`). Adding
`trans_saharan_trade_geography` as `KEEP` (`positional`) in `_regional_table`
(`src/rnw/content_decisions.py`) resolves the regional African realm decision checks. [V-LOCAL] [V-EXEC]

## Offline verification

- **Locked suite (`make check`):** `4,396` Python tests passed (`30` optional skips) and `58` Rust
  tests passed; `ruff format`, `ruff check`, `basedpyright`, `cargo fmt`, and `cargo clippy`
  passed cleanly. [V-EXEC]
- **Installed-game suite (`tests/test_local_install.py` with `RNW_REPRODUCE=1`):** `23` passed,
  `5` skipped (4 older-epoch goldens pinned to prior game fingerprints and `RNW_LAYERS=1`).
  The epoch-65 reference world reproduced byte for byte (`884` files, SHA-256
  `76da1bd4808bb09633344ae179b97d36ca23c12d5cc17e01adcf280cb0982139`, pinned in
  `tests/golden_world.json`). [V-EXEC]
- **Additional full exports on 1.4.10:** A combined America + Africa + Oceania export under the
  `1444 — The Dawn of Discovery` scenario (`1,475` files, SHA-256
  `b5205b0b7ef6543ff623a9eb7d59dd09dc46d4568ad02714cbb98f1192eba5c1`) and a `Keep the real
  Americas` export (`109` files, SHA-256
  `0a8dcd2751f40912a45f4f908d29fbc5155706207269db07f570015031845422`) completed with all
  validators passing. [V-EXEC]
- **First-launch crash log check (`2026-12-09 14:12`):** The crash dump
  (`EXCEPTION_ACCESS_VIOLATION` `C0000005` in `eu5.exe` at `0x00000001406B2237`) occurred
  after `[application.cpp:1349]: Quit: Quit event from OS` while `dlc_reloadable` was scanning
  playset metadata (`Switching to playset index 2, Name: RNW`) before mounting any mod files,
  while Steam had suspended a shader pre-cache update (`steam_pipeline_cache.foz`). The second
  launch after shader cache completion mounted `1444` and `RNW: Combined world CMTS` cleanly with
  no RNW errors in `error.log`. [V-LOCAL]
