<script lang="ts">
  import { app, t } from "../lib/app.svelte";
  import { openUrl } from "../lib/native";
  import Check from "./ui/Check.svelte";
  import Modal from "./ui/Modal.svelte";

  const version = $derived(app.info?.version ?? "");
  const patchNotesUrl = $derived(
    app.info?.release_notes_url ?? "https://github.com/Sir-Starch/eu5-random-new-world/releases",
  );
  const enabled = $derived(app.now?.preferences.update_notice ?? true);
</script>

<Modal title={t("update.title", { version })} width={560} onclose={() => (app.modal = null)}>
  <div class="whats-new">
    <p class="heading">{t("update.heading", { version })}</p>
    <p class="summary">{t("update.summary")}</p>
    <div class="toggle">
      <Check
        checked={enabled}
        label={t("settings.update_notice")}
        onchange={(value) => app.call("set_update_notice", { value })}
      />
    </div>
  </div>
  {#snippet footer()}
    <button class="btn" onclick={() => openUrl(patchNotesUrl)}>{t("update.patch_notes")}</button>
    <span class="spacer"></span>
    <button class="btn primary" onclick={() => (app.modal = null)}>{t("close")}</button>
  {/snippet}
</Modal>

<style>
  .whats-new {
    display: grid;
    gap: 12px;
  }
  .heading {
    margin: 0;
    font-weight: 600;
  }
  .summary {
    margin: 0;
    white-space: pre-line;
    line-height: 1.55;
    color: var(--text-2);
  }
  .toggle {
    padding-top: 8px;
    border-top: 1px solid var(--line);
  }
  .spacer {
    flex: 1;
  }
</style>
