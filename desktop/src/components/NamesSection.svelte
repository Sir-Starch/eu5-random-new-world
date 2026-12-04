<script lang="ts">
  // The player's own names for the new world: one list for each kind of place, typed or imported
  // from a text file, one name on each line. A list is sent when the box loses focus, so the text
  // is never rewritten under the player's hands; a name the generator cannot write is explained
  // under the box and the list stays as it was. The page also says when it carries marks and
  // renames from a world the player opened, and lets them go.
  import { app, t } from "../lib/app.svelte";
  import Icon from "./Icon.svelte";
  import Section from "./ui/Section.svelte";
  import Tabs from "./ui/Tabs.svelte";

  let { locked = false }: { locked?: boolean } = $props();

  const n = $derived(app.now?.new);
  const custom = $derived(n?.customs);
  const kinds = $derived(app.info?.name_kinds ?? []);
  let kind = $state("locations");
  // What the player has typed and not yet sent, by kind; undefined follows the held list.
  let drafts = $state<Record<string, string | undefined>>({});
  let problems = $state<Record<string, string>>({});
  let importer = $state<HTMLInputElement>();

  const held = (which: string): string => (custom?.lists[which] ?? []).join("\n");
  const shown = $derived(drafts[kind] ?? held(kind));
  const total = $derived(Object.values(custom?.lists ?? {}).reduce((sum, names) => sum + names.length, 0));
  const tabs = $derived(
    kinds.map((value) => ({
      value,
      label: t(`names.kind.${value}`),
      count: custom?.lists[value]?.length || undefined,
    })),
  );
  const carried = $derived((custom?.edits.marks ?? 0) + (custom?.edits.renames ?? 0));

  async function send(which: string, text: string): Promise<boolean> {
    const problem = await app.call<string | null>("set_name_list", { kind: which, text });
    if (typeof problem === "string" && problem) {
      problems[which] = problem;
      return false;
    }
    problems[which] = "";
    drafts[which] = undefined;
    return true;
  }

  async function commit(): Promise<void> {
    const draft = drafts[kind];
    if (draft !== undefined && draft !== held(kind)) await send(kind, draft);
    else if (draft !== undefined) drafts[kind] = undefined;
  }

  async function imported(event: Event): Promise<void> {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    const text = await file.text();
    const before = drafts[kind] ?? held(kind);
    await send(kind, before ? `${before}\n${text}` : text);
  }

  async function clear(): Promise<void> {
    drafts = {};
    problems = {};
    await app.call("clear_name_lists");
  }
</script>

{#if n && custom}
  <Section id="new.names" title={t("customs.title")} closed>
    {#snippet aside()}{#if total || carried}<span class="num">{total + carried}</span>{/if}{/snippet}
    {#if custom.problem}
      <div class="msg info"><Icon name="info" /><p>{custom.problem}</p></div>
    {:else}
      <p class="hint">{t("names.intro")}</p>
      <Tabs label={t("customs.title")} options={tabs} value={kind} onchange={(value) => (kind = value)} />
      <textarea
        class="input list"
        value={shown}
        disabled={locked}
        spellcheck="false"
        placeholder={t("names.placeholder")}
        aria-label={t(`names.kind.${kind}`)}
        title={t("names.rules", { limit: app.info?.custom_name_limit ?? 32 })}
        oninput={(event) => (drafts[kind] = event.currentTarget.value)}
        onblur={commit}
      ></textarea>
      {#if problems[kind]}
        <div class="msg warn"><Icon name="warning" /><p>{problems[kind]}</p></div>
      {/if}
      <div class="foot">
        <span class="faint num">{t("names.count", { count: custom.lists[kind]?.length ?? 0 })}</span>
        <span class="spacer"></span>
        <button class="btn small" disabled={locked} title={t("names.import_tip")} onclick={() => importer?.click()}>{t("names.import")}</button>
        <button class="btn small ghost" disabled={locked || !total} onclick={clear}>{t("names.clear")}</button>
      </div>
      <input bind:this={importer} class="file" type="file" accept=".txt,text/plain" onchange={imported} tabindex="-1" aria-hidden="true" />
      <p class="hint">{t("names.rules", { limit: app.info?.custom_name_limit ?? 32 })}</p>
    {/if}
    {#if carried}
      <div class="carried msg info">
        <Icon name="info" />
        <p>{custom.edits_left_out ? t("customs.left_out") : t("customs.carried", { marks: custom.edits.marks, renames: custom.edits.renames })}</p>
      </div>
      <div><button class="btn small" disabled={locked} onclick={() => app.call("clear_edits")}>{t("customs.drop")}</button></div>
    {/if}
  </Section>
{/if}

<style>
  .list {
    width: 100%;
    min-height: 120px;
    padding: 6px 8px;
    resize: vertical;
    font: 12.5px/1.45 var(--font);
  }
  .foot {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .spacer {
    flex: 1;
  }
  .file {
    display: none;
  }
</style>
