<script lang="ts">
  // The inspector's edit tab: give locations another raw material by painting them on the map,
  // rename the places of the location the map has pinned, and apply it all as a new version of the
  // world on the very same land. Nothing is written until then; the list shows what is waiting.
  import { app, t } from "../lib/app.svelte";
  import { pendingRows, pinColour, type PendingRow } from "../lib/editing";
  import { map } from "../lib/mapSession.svelte";
  import Icon from "./Icon.svelte";
  import Check from "./ui/Check.svelte";

  const w = $derived(app.now?.world);
  const edits = $derived(w?.edits);
  const busy = $derived(!!app.now?.busy);
  const materials = $derived(app.info?.materials ?? []);
  const families = $derived(app.info?.resource_families ?? []);
  const atlas = $derived(map.atlas);
  const rows = $derived<PendingRow[]>(atlas && edits ? pendingRows(atlas, edits, materials) : []);
  const places = $derived(atlas && map.pinned >= 0 ? (atlas.facts(map.pinned)?.places ?? []) : []);
  const changed = $derived(!!edits?.changed);
  let keepBoth = $state(false);
  // How the changes are applied: written into the world's own files, or the world made again. The
  // player's choice stands unless the files cannot take it.
  let chosen = $state<"patch" | "rebuild">("patch");
  const patchProblem = $derived(edits?.patch_problem ?? null);
  const mode = $derived<"patch" | "rebuild">(patchProblem ? "rebuild" : chosen);
  // What the player typed in a rename box and has not sent, by place key.
  let typed = $state<Record<string, string | undefined>>({});

  // A state update replaces the world's object but keeps its id; only another world resets this.
  const worldId = $derived(w?.id);
  $effect(() => {
    // Another world has other places: forget what was typed, and put the brush down.
    void worldId;
    typed = {};
    map.brush = "";
  });

  const labelOf = (key: string): string => materials.find((m) => m.key === key)?.label ?? key;

  function choose(key: string): void {
    map.brush = map.brush === key ? "" : key;
  }

  async function rename(key: string, shown: string): Promise<void> {
    const value = typed[key];
    typed[key] = undefined;
    if (value === undefined || value.trim() === shown) return;
    await app.act("rename_place", { key, name: value.trim() || null });
  }

  const back = (row: PendingRow): Promise<boolean> =>
    row.kind === "mark"
      ? app.act("mark_locations", { keys: [row.key], material: null })
      : app.act("rename_place", { key: row.key, name: null });

  function locate(row: PendingRow): void {
    map.pinned = row.cell;
    map.zoomTo([row.cell]);
  }
</script>

{#if w && edits}
  <div class="body scroll">
    {#if edits.problem}
      <div class="pad"><div class="msg info"><Icon name="info" /><p>{edits.problem}</p></div></div>
    {:else if !w.atlas || !w.revealed}
      <div class="pad">
        <p class="hint">{w.atlas ? t("covered_maps") : t("no_atlas")}</p>
        {#if w.atlas}
          <div><button class="btn" title={t("reveal_world_tip")} onclick={() => app.call("reveal", { id: w.id })}>{t("reveal_world")}</button></div>
        {/if}
      </div>
    {:else}
      <div class="pad">
        <p class="hint">{t("edit.intro")}</p>

        <section>
          <h3>{t("edit.brush")}</h3>
          <div class="brush">
            <select
              class="input"
              value={map.brush}
              aria-label={t("edit.brush")}
              onchange={(event) => (map.brush = event.currentTarget.value)}
            >
              <option value="">{t("edit.brush_none")}</option>
              {#each families as family (family)}
                <optgroup label={t(`family.${family}`)}>
                  {#each materials.filter((m) => m.family === family) as material (material.key)}
                    <option value={material.key}>{material.label}</option>
                  {/each}
                </optgroup>
              {/each}
            </select>
            {#if map.brush}
              <span class="swatch" style:background={pinColour(materials, map.brush)}></span>
              <button class="btn small ghost" onclick={() => (map.brush = "")}>{t("edit.stop_paint")}</button>
            {/if}
          </div>
          <p class="hint">{t("edit.paint_hint")}</p>
          <p class="hint">{t("edit.pins")}</p>
        </section>

        <section>
          <h3>{t("edit.names")}</h3>
          {#if places.length}
            <div class="names">
              {#each places as place (place.key)}
                {@const mine = edits.names[place.key]}
                <label class="field">
                  <span class="key">{t(`edit.place.${place.kind}`)}{#if mine}<span class="faint">{" · "}{t("edit.renamed")}</span>{/if}</span>
                  <span class="row">
                    <input
                      class="input"
                      value={typed[place.key] ?? mine ?? place.name}
                      maxlength={app.info?.custom_name_limit ?? 32}
                      disabled={busy}
                      aria-label={t("edit.rename_field", { place: place.name })}
                      oninput={(event) => (typed[place.key] = event.currentTarget.value)}
                      onblur={() => rename(place.key, mine ?? place.name)}
                      onkeydown={(event) => {
                        if (event.key === "Enter") event.currentTarget.blur();
                        if (event.key === "Escape") {
                          typed[place.key] = undefined;
                          event.currentTarget.blur();
                        }
                      }}
                    />
                    {#if mine}
                      <button class="btn icon small ghost" title={t("edit.rename_back")} aria-label={t("edit.rename_back")}
                        onclick={() => app.act("rename_place", { key: place.key, name: null })}><Icon name="undo" /></button>
                    {/if}
                  </span>
                </label>
              {/each}
            </div>
          {:else}
            <p class="hint">{t("edit.names_hint")}</p>
          {/if}
        </section>

        <section>
          <h3>{t("edit.pending")}{#if rows.length}<span class="count num">{rows.length}</span>{/if}</h3>
          {#if rows.length}
            <ul class="rows">
              {#each rows as row (`${row.kind}:${row.key}`)}
                <li>
                  <button class="where" title={t("edit.locate")} onclick={() => locate(row)}>
                    <Icon name={row.kind === "mark" ? "pin" : "pencil"} />
                    <span class="what">
                      <strong>{row.name}</strong>
                      <span class="faint">
                        {#if row.kind === "mark"}{row.from} → {row.to ?? t("edit.take_back")}{:else}{t(`edit.place.${row.place}`)} → {row.to ?? t("edit.take_back")}{/if}
                      </span>
                    </span>
                  </button>
                  <button class="btn icon small ghost" title={t("edit.take_back")} aria-label={t("edit.take_back")} onclick={() => back(row)}><Icon name="x" /></button>
                </li>
              {/each}
            </ul>
          {:else}
            <p class="hint">{t("edit.pending_none")}</p>
          {/if}
        </section>

        {#if changed}
          <section>
            <h3>{t("edit.how")}</h3>
            <div class="choices" role="radiogroup" aria-label={t("edit.how")}>
              <label class="check" class:disabled={!!patchProblem}>
                <input type="radio" name="how" checked={mode === "patch"} disabled={!!patchProblem || busy} onchange={() => (chosen = "patch")} />
                <span>{t("edit.mode_patch")}<span class="about">{t("edit.mode_patch_tip")}</span>{#if patchProblem}<span class="about reason">{patchProblem}</span>{/if}</span>
              </label>
              <label class="check">
                <input type="radio" name="how" checked={mode === "rebuild"} disabled={busy} onchange={() => (chosen = "rebuild")} />
                <span>{t("edit.mode_rebuild")}<span class="about">{t("edit.mode_rebuild_tip")}</span></span>
              </label>
            </div>
            <p class="hint">{t("edit.how_note")}</p>
          </section>
        {/if}
      </div>
    {/if}
  </div>

  {#if !edits.problem && w.atlas && w.revealed}
    <div class="foot">
      <span class="faint num">{edits.counts ? t("edit.summary", { marks: edits.counts.marks, renames: edits.counts.renames }) : ""}</span>
      {#if w.placement === "in_game"}
        <Check checked={keepBoth} label={t("keep_both")} hint={t("keep_both_tip")} onchange={(value) => (keepBoth = value)} />
      {/if}
      <div class="acts">
        <button class="btn" disabled={!changed || busy} onclick={() => app.act("discard_edits")}>{t("edit.discard")}</button>
        <button class="btn primary" disabled={!changed || busy} title={t("edit.apply_tip")} onclick={() => app.act("apply_edits", { keep_both: keepBoth, rebuild: mode === "rebuild" })}>{t("edit.apply")}</button>
      </div>
    </div>
  {/if}
{/if}

<style>
  .body {
    flex: 1;
    min-height: 0;
  }
  .pad {
    display: grid;
    gap: 14px;
    padding: 12px;
  }
  section {
    display: grid;
    gap: 6px;
  }
  h3 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0;
    color: var(--text-2);
    font: 600 11px var(--font);
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .count {
    padding: 0 5px;
    border-radius: 8px;
    background: var(--accent-soft);
    color: var(--accent-text);
    font-size: 11px;
    letter-spacing: 0;
  }
  .brush {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .brush select {
    flex: 1;
    min-width: 0;
  }
  .swatch {
    flex: none;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.35);
  }
  .choices {
    display: grid;
    gap: 8px;
  }
  .reason {
    color: var(--text-2);
  }
  .names {
    display: grid;
    gap: 8px;
  }
  .field {
    display: grid;
    gap: 2px;
  }
  .row {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .row .input {
    flex: 1;
    min-width: 0;
  }
  .rows {
    display: grid;
    gap: 2px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .rows li {
    display: flex;
    align-items: center;
    gap: 2px;
  }
  .where {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 6px;
    border: 0;
    border-radius: var(--radius);
    background: transparent;
    color: var(--text);
    text-align: left;
    cursor: pointer;
  }
  .where:hover {
    background: var(--field);
  }
  .what {
    display: grid;
    min-width: 0;
    font-size: 12.5px;
  }
  .what strong,
  .what span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .foot {
    display: grid;
    gap: 8px;
    padding: 10px 12px;
    border-top: 1px solid var(--line);
  }
  .acts {
    display: flex;
    justify-content: flex-end;
    gap: 6px;
  }
</style>
