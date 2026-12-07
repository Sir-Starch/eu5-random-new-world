# Product specification

Random New World generates procedural geography and societies for Europa Universalis V —
centered on the New World first, with optional generation of Africa and Oceania (1.3.0+) and
Eurasia in progress — while preserving ungenerated continents as vanilla. The shipped baseline was
established at 1.0.0–1.3.0; the [roadmap](roadmap.md) separates released scope from active `1.4.0`
development (pending epoch 65) and future candidates.

## Player journey

1. Get the standalone application or subscribe to the Workshop hub. In EU5 use
   **Open in folder** on Random New World and launch **Random New World Generator**.
2. Choose a start scenario (**Vanilla (1337)**, or **1444 — The Dawn of Discovery** in `1.4.0` dev),
   select the continents to generate (America by default; optional Africa and Oceania), pick a
   landmass type and settings for each (or paste a World Code), optionally provide custom place
   names or edit a drawn/generated continent mask in the layered land editor, and watch progress
   in phases. Previews start covered; reveal the world only when wanted. The atlas supports
   geography, societies, resources and comparison.
3. Generate one local world mod. The application validates it and can install it
   into the profile. Enable that world in the playset (below **1444 — The Dawn of Discovery** when
   using that scenario) and start a new campaign matching the scenario.
   The generator hub itself is not enabled. Keep the world's mod with its saves.
4. Reuse the code, export a compact world file, paint resource marks / rename places on the **Edit**
   tab (`1.4.0` dev), or reroll peoples/resources while retaining the land. A different algorithm
   epoch or changed game inputs can change regeneration; the application reports the distinction.

See the [guide](generator-guide.md) for operations and
[known limitations](known-limitations.md) for save and game compatibility.

## Shipping scope

- Classic landmass archetypes (*Supercontinent*, *Continents*, *Small Continents*, *Archipelago*, *Scattered Islands*, *The Wall*), **Fantasy continent** / per-continent **Fantasy shape** (`1.4.0` dev, [ADR 0014](adr/0014-fantasy-lands.md)), Random/Total Chaos choices, adjustable geography,
  continent sketches, layered land editor (with **Invent a fantasy continent** and painted wastelands on `1.4.0` dev), and optional larger ocean canvas. From 1.3.0 America,
  Africa and Oceania each have a switch, their own presets and settings (plus optional kept African realms `ETH`/`MAL`/`ZAN`, and `MOR` in the 1444 start, on `1.4.0` dev), and make one world
  and one mod together ([plan](continent-generation-plan.md)).
- Coherent relief, climate, biomes, rivers and sea geography from shared models.
- New location hierarchy, native countries and tribes, cultures, religions,
  demographics, economy and technology; optional extraordinary societies have
  geographic/social causes and trade-offs.
- Stories, formable countries, colonial names, exceptional resource places and
  explicit adaptations of vanilla content tied to the removed Americas.
- A desktop generator (Tauri window, classic Qt fallback), independent CLI, library, atlas, recovery, layer
  variants, portable mode, progress and cancellation.
- Player-visible text in every official language of the installed target build.

Actual control ranges and presets live in `settings.py` and `app/controls.py`;
this document does not invent a second list of presets or odds. Content definitions
are indexed by the [catalogue](content-catalog.md).

## Major update: history and geopolitics (1.2.0)

RNW 1.2.0 introduced three centuries of simulated causal prehistory (1037–1337)
to shape complex starting relationships between countries, starting laws and diplomatic
budgets, narrative *Our History* storytelling, regional formable goals with missions and cores,
substantial enclosed inland seas, and responsive generator workbench features.
The [1.2.0 notes](releases/1.2.0.md), the [roadmap](roadmap.md#released-in-120-history-and-geopolitics)
and the accepted [1.2.0 plan](history-plan.md) hold the design, implementation phases and acceptance criteria.

## Engineering requirements

Generate valid content at construction; reject failed invariants explicitly.
Preserve the Old World's pixels, identities and references. Derive visual layers
and gameplay templates from the same model. Keep generation deterministic across
supported platforms/thread counts under the recorded epoch and game inputs.
Use tests and reference exports as described in [testing](testing.md); preserve
the scope of engine observations without turning every research unknown into a gate.

Ship the generator and original/licensed assets; derive the built world on the
player's machine. Strength comes from land, population, technology and organization
rather than arbitrary superpower modifiers. Use vanilla mechanisms where they fit.
The accepted world-edge rendering limitation and deliberate optional selection
cover are described in the current architecture and limitations.

The [initial product proposal](archive/product-spec-initial.md) preserves early
control ideas and capability questions. They are historical design material.
