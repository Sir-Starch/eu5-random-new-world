<script lang="ts">
  // The resources of one continent: a filter, then the sliders in families (food, luxuries, mines,
  // what is gathered, the precious goods). Each family folds, counts what differs from the world
  // type and puts it back in one click; the resources the continent does not have in the base game
  // wait behind a fold of their own inside their family, counted when some are switched on.
  import { app, t } from "../lib/app.svelte";
  import { familyBlocks } from "../lib/resources";
  import type { ControlInfo, ValueState } from "../lib/types";
  import Icon from "./Icon.svelte";
  import Fold from "./ui/Fold.svelte";
  import ValueField from "./ui/ValueField.svelte";

  let {
    scope,
    members,
    values,
    disabled = false,
    region,
  }: {
    /** The continent whose sliders these are (it keys the folds). */
    scope: string;
    members: ControlInfo[];
    values: Record<string, ValueState>;
    disabled?: boolean;
    region?: string;
  } = $props();

  let query = $state("");
  let extrasOpen = $state<Record<string, boolean>>({});

  const label = (control: ControlInfo): string => control.label ?? t(`control.${control.key}`);
  const blocks = $derived(familyBlocks(members, values, app.info?.resource_families ?? [], label, query));
  const filtering = $derived(query.trim().length > 0);

  async function reset(keys: string[]): Promise<void> {
    for (const key of keys) {
      if (region) await app.call("reset_region_value", { region, key });
      else await app.call("reset_value", { key });
    }
  }
</script>

<div class="find">
  <Icon name="search" />
  <input
    class="input"
    type="search"
    value={query}
    placeholder={t("resources.find")}
    aria-label={t("resources.find")}
    oninput={(event) => (query = event.currentTarget.value)}
    onkeydown={(event) => {
      if (event.key === "Escape" && query) {
        event.stopPropagation();
        query = "";
      }
    }}
  />
</div>

{#each blocks as block (block.family)}
  {@const changed = [...block.native, ...block.extra].filter((c) => values[c.key]?.changed).map((c) => c.key)}
  {@const extraKey = `${scope}.${block.family}`}
  {@const extraShown = filtering || !!extrasOpen[extraKey]}
  <Fold id={`resources.${scope}.${block.family}`} title={t(`family.${block.family}`)} count={block.changed} forced={filtering}>
    {#snippet aside()}
      {#if changed.length}
        <button type="button" class="btn icon small ghost" disabled={disabled} title={t("resources.reset_family")}
          aria-label={`${t("resources.reset_family")}: ${t(`family.${block.family}`)}`} onclick={() => reset(changed)}>
          <Icon name="undo" />
        </button>
      {/if}
    {/snippet}
    {#each block.native as control (control.key)}
      <ValueField {control} value={values[control.key]} {disabled} {region} />
    {/each}
    {#if block.extra.length}
      <button type="button" class="more" aria-expanded={extraShown}
        onclick={() => (extrasOpen[extraKey] = !extraShown)} title={t("resources.missing.about")}>
        <Icon name={extraShown ? "chevronDown" : "chevronRight"} />
        <span>{t("resources.missing")}</span>
        {#if block.active}<span class="count num">{block.active}</span>{/if}
      </button>
      {#if extraShown}
        {#each block.extra as control (control.key)}
          <ValueField {control} value={values[control.key]} {disabled} {region} />
        {/each}
      {/if}
    {/if}
  </Fold>
{:else}
  <p class="hint">{t("resources.find_none", { query: query.trim() })}</p>
{/each}

<style>
  .find {
    position: relative;
    display: flex;
    align-items: center;
  }
  .find :global(svg) {
    position: absolute;
    left: 7px;
    color: var(--text-3);
    pointer-events: none;
  }
  .find .input {
    width: 100%;
    height: 26px;
    padding-left: 26px;
    font-size: 12.5px;
  }
  .more {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: 2px;
    padding: 2px 0;
    border: 0;
    background: transparent;
    color: var(--text-2);
    font: 500 12px var(--font);
    text-align: left;
    cursor: pointer;
  }
  .more:hover {
    color: var(--text);
  }
  .more :global(svg) {
    color: var(--text-3);
  }
  .count {
    padding: 0 5px;
    border-radius: 8px;
    background: var(--field);
    color: var(--text-2);
    font-size: 11px;
  }
</style>
