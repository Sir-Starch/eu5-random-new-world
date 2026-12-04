<script lang="ts" module>
  // Which folds are closed, kept per machine like the inspector's sections.
  const STORE = "rnw.folds";

  function stored(): Record<string, boolean> {
    try {
      return JSON.parse(localStorage.getItem(STORE) ?? "{}") as Record<string, boolean>;
    } catch {
      return {};
    }
  }

  const open = $state<Record<string, boolean>>(stored());
</script>

<script lang="ts">
  // A small titled block inside a section: a caption with a count, an optional action beside it,
  // and its rows under it. It folds away like a section, and is open until the player closes it.
  import type { Snippet } from "svelte";
  import Icon from "../Icon.svelte";

  let {
    id,
    title,
    count = 0,
    forced = false,
    aside,
    children,
  }: {
    id: string;
    title: string;
    /** What the caption counts (the rows that differ from the default), shown when above zero. */
    count?: number;
    /** Open whatever the player chose (a filter is showing what it found). */
    forced?: boolean;
    aside?: Snippet;
    children: Snippet;
  } = $props();

  const shown = $derived(forced || (open[id] ?? true));

  function flip(): void {
    open[id] = !(open[id] ?? true);
    try {
      localStorage.setItem(STORE, JSON.stringify(open));
    } catch {
      // Storage is a convenience.
    }
  }
</script>

<div class="fold">
  <div class="head">
    <button type="button" class="title" aria-expanded={shown} onclick={flip}>
      <Icon name={shown ? "chevronDown" : "chevronRight"} />
      <span>{title}</span>
      {#if count}<span class="count num">{count}</span>{/if}
    </button>
    {#if aside}<div class="aside">{@render aside()}</div>{/if}
  </div>
  {#if shown}<div class="rows">{@render children()}</div>{/if}
</div>

<style>
  .fold {
    display: grid;
    gap: 2px;
  }
  :global(.fold + .fold) {
    margin-top: 6px;
    padding-top: 6px;
    border-top: 1px solid var(--line);
  }
  .head {
    display: flex;
    align-items: center;
    gap: 4px;
    min-height: 24px;
  }
  .title {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 4px;
    height: 24px;
    margin-left: -3px;
    padding: 0 3px;
    border: 0;
    background: transparent;
    color: var(--text-2);
    font: 600 11px var(--font);
    letter-spacing: 0.04em;
    text-align: left;
    text-transform: uppercase;
    cursor: pointer;
  }
  .title:hover {
    color: var(--text);
  }
  .title span:not(.count) {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .title :global(svg) {
    flex: none;
    color: var(--text-3);
  }
  .count {
    padding: 0 5px;
    border-radius: 8px;
    background: var(--accent-soft);
    color: var(--accent-text);
    font-size: 11px;
    letter-spacing: 0;
  }
  .aside {
    flex: none;
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .rows {
    display: grid;
    gap: 4px;
    padding-top: 2px;
  }
</style>
