<script lang="ts">
  // The middle of the window for the new world: its land (continent sketches to choose from, an
  // image of the land, or nothing yet), the progress of a world being made and how it ended.
  import { app, clock, t } from "../lib/app.svelte";
  import { copyText } from "../lib/native";
  import { GAP, sketchGrid } from "../lib/sketchGrid";
  import Icon from "./Icon.svelte";
  import QueueList from "./QueueList.svelte";

  const s = $derived(app.now);
  const n = $derived(s?.new);
  const busy = $derived(!!s?.busy);
  const running = $derived(busy && (s?.task === "generate" || s?.task === "queue"));
  const sketching = $derived(busy && s?.task === "candidates");
  // The sketches still being made: each shows as a card with its progress, the finished ones
  // first.
  const unfinished = $derived(s?.sketch?.pending ?? []);
  const percent = $derived(Math.round((s?.fraction ?? 0) * 100));
  const ours = $derived(s?.task === "generate" || s?.task === "queue");
  // While a world is made the next one can be prepared: the controls stay free for it.
  const locked = $derived(busy && !n?.preparable);
  // Sketches of several continents show the whole map, a drawn America on it too.
  const composedSketches = $derived(!!(s?.sketch?.composed ?? s?.candidates[0]?.composed));
  // The continents whose land is drawn in an image, by key.
  const drawn = $derived(Object.entries(n?.drawn ?? {}));
  const sketched = $derived((sketching || !!s?.candidates.length) && (!drawn.length || composedSketches));
  // A world of one continent says it as it always did; with several each is named.
  function drawnText(key: string, id: string): string {
    return (n?.drawable.length ?? 0) > 1 ? t("land_image_of", { continent: t(`continent.${key}`), id }) : (n?.land_mask_text ?? "");
  }
  // The continents the world generates: America by its type, or kept as the game has it.
  const continentsText = $derived(
    Object.entries(n?.continents ?? {})
      .filter(([, on]) => on)
      .map(([key]) =>
        key === "america"
          ? n?.keeps_geography
            ? t("continent.america_real")
            : `${t("continent.america")} (${t(`type.${n?.choice}`)})`
          : `${t(`continent.${key}`)} (${t(`type.${n?.regions[key]?.preset}`)})`,
      )
      .join(", "),
  );
  // A failed sketch run says why here too: its message passes, and its unfinished cards go.
  const sketchFailed = $derived(s?.task === "candidates" && s?.phase === "failed");
  const outcome = $derived(
    !busy && (ours || sketchFailed) && (s?.phase === "finished" || s?.phase === "failed" || s?.phase === "cancelled") ? s.phase : null,
  );
  const phaseRows = $derived(s?.stages ?? []);
  // The first phase that is not done yet, counted from 1; none when every phase is.
  const phaseNumber = $derived.by(() => {
    const index = phaseRows.findIndex((row) => row.state !== "done");
    return index < 0 ? 0 : index + 1;
  });
  // The sketches take the pane: as many columns as make the pictures largest. What the queue
  // needs is kept below them, whatever it holds, so that the grid does not move with each world
  // added.
  const QUEUE_ROOM = 120;
  let stageWidth = $state(0);
  let stageHeight = $state(0);
  let hintHeight = $state(0);
  let headHeight = $state(0);
  const grid = $derived(
    sketchGrid(
      (s?.candidates.length ?? 0) + unfinished.length,
      stageWidth,
      stageHeight - headHeight - hintHeight - QUEUE_ROOM - 20,
    ),
  );
  const sketchDone = $derived(s?.sketch ? s.sketch.total - unfinished.length : (s?.candidates.length ?? 0));
  let dismissed = $state(-1);
  let pictures = $state<string[]>([]);
  let sketches = "";
  // The map an unfinished sketch has so far (several continents), by seed.
  let partial = $state<Record<string, string>>({});
  let partials = "";

  $effect(() => {
    const key = (s?.candidates ?? []).map((c) => c.seed).join(",");
    if (key === sketches) return;
    sketches = key;
    // A sketch finished beside the ones shown keeps them on screen while its picture comes.
    if (!key) pictures = [];
    else void app.call<string[]>("candidate_pictures").then((found) => sketches === key && (pictures = found ?? []));
  });

  $effect(() => {
    const key = unfinished
      .filter((one) => one.picture)
      .map((one) => `${one.seed}:${one.picture}`)
      .join(",");
    if (key === partials) return;
    partials = key;
    if (!key) partial = {};
    else void app.call<Record<string, string>>("sketch_pictures").then((found) => partials === key && (partial = found ?? {}));
  });
</script>

<div class="view">
  <div class="pane-head">
    <span class="pane-title">{t("new_world")}</span>
    <span class="pane-sub" title={continentsText}>{continentsText}</span>
    <span class="spacer"></span>
    <div class="land-tools">
      <button class="btn small" disabled={locked || !n?.candidates_enabled} title={n?.sketch_problem ?? t("sketch.open_tip")}
        onclick={() => app.act("sketch_candidates")}>{t("sketch.open")}</button>
      <button class="btn small" disabled={locked || !n?.template_enabled} title={n?.editor_problem ?? t("editor.open_tip")} onclick={() => app.openEditor()}>{t("editor.open")}</button>
    </div>
  </div>

  <div class="stage scroll" bind:clientWidth={stageWidth} bind:clientHeight={stageHeight}>
    {#if running}
      <div class="run" aria-live="polite">
        <div class="run-top">
          <span class="spinner"></span>
          <div class="run-title">
            <h2>{s?.phase === "cancelling" ? t("cancelling") : t("dock.forging")}</h2>
            {#if s?.making}<p class="making">{s.making}</p>{/if}
          </div>
          <span class="num percent">{percent} %</span>
        </div>
        <div class="progress"><span style:width={`${percent}%`}></span></div>
        <div class="run-meta">
          {#if phaseNumber}<span>{t("progress.phase_of", { number: phaseNumber, count: phaseRows.length })}</span>{/if}
          {#if s?.eta}<span class="num">{t("eta", { time: clock(s.eta) })}</span>{/if}
          {#if s?.task === "queue" && n?.queue.length}<span>{t("queue_count", { count: n.queue.length - n.queue_failed })}</span>{/if}
        </div>
        <ol class="phases">
          {#each phaseRows as row, index (index)}
            <li class={row.state}>
              <span class="mark" aria-hidden="true">
                {#if row.state === "done"}<Icon name="check" />{:else if row.state === "running"}<span class="spinner"></span>{:else}<span class="dot"></span>{/if}
              </span>
              <span class="name">{row.label}</span>
              <span class="count num" title={t("progress.steps_tip")}>{row.done}/{row.total}</span>
              {#if row.steps.length}<span class="steps">{row.steps.join(" · ")}</span>{/if}
              <span class="sr-only">{t(`progress.state.${row.state}`)}</span>
            </li>
          {/each}
        </ol>
        <div><button class="btn" disabled={s?.phase !== "running"} onclick={() => app.call("cancel")}>{t("cancel")}</button></div>
      </div>
    {:else if outcome && dismissed !== s?.runs}
      <div class="outcome msg {outcome === 'finished' ? 'ok' : outcome === 'failed' ? 'error' : 'info'}">
        <Icon name={outcome === "finished" ? "check" : outcome === "failed" ? "alert" : "info"} />
        <div class="said">
          <p class:failure={outcome === "failed"} class:selectable={outcome === "failed"}>{s?.status}</p>
          {#if outcome === "finished" && s?.result}
            <div class="buttons">
              <button class="btn small primary" onclick={() => app.call("select", { id: s.result?.world })}>{t("dock.open_world")}</button>
            </div>
          {:else if outcome === "failed"}
            <div class="buttons">
              {#if n?.retry}
                <button class="btn small" disabled={!n.retry_enabled} onclick={() => app.act("retry_new_seed")}>{t("retry_new_seed")}</button>
              {/if}
              <button class="btn small" onclick={() => copyText(s?.status ?? "")}>{t("copy")}</button>
            </div>
          {/if}
        </div>
        <button class="btn icon small ghost" aria-label={t("close")} title={t("close")} onclick={() => (dismissed = s?.runs ?? -1)}><Icon name="x" /></button>
      </div>
    {/if}

    <!-- Under the progress while a world is made; at rest below the sketches, which must not
         move down with every world added. -->
    {#if running}<QueueList />{/if}

    {#if sketched}
      <div class="sketches">
        {#if sketching}
          <div class="sketching" aria-live="polite" bind:clientHeight={headHeight}>
            <div class="run-top">
              <span class="spinner"></span>
              <div class="run-title">
                <h2>{s?.phase === "cancelling" ? t("cancelling") : t("stage.candidates")}</h2>
              </div>
              <span class="num count">{sketchDone} / {s?.sketch?.total ?? sketchDone}</span>
              <span class="num percent">{percent} %</span>
              <button class="btn small" disabled={s?.phase !== "running"} onclick={() => app.call("cancel")}>{t("cancel")}</button>
            </div>
            <div class="progress"><span style:width={`${percent}%`}></span></div>
          </div>
        {/if}
        <p class="hint" bind:clientHeight={hintHeight}>{t("candidates_hint")}</p>
        <div
          class="grid"
          role="listbox"
          aria-label={t("candidates")}
          style:grid-template-columns={`repeat(${grid.columns}, minmax(0, 1fr))`}
          style:max-width={`${grid.columns * grid.card + (grid.columns - 1) * GAP}px`}
        >
          {#each s?.candidates ?? [] as candidate, index (candidate.seed)}
            {@const chosen = candidate.seed === n?.seed}
            <div class="card" class:on={chosen}>
              <button
                class="sketch"
                role="option"
                aria-selected={chosen}
                disabled={busy && !sketching}
                title={t("candidates.use")}
                onclick={() => app.call("choose_candidate", { index })}
              >
                <span class="picture">{#if pictures[index]}<img src={pictures[index]} alt="" />{/if}</span>
                <span class="caption">
                  <span class="num">{index + 1}</span>
                  <span class="num faint">{candidate.land.toFixed(1)} %</span>
                  {#if chosen}<span class="chosen"><Icon name="check" />{t("candidates.chosen")}</span>{/if}
                  <code class="faint seed">{candidate.seed}</code>
                </span>
              </button>
              <button
                class="btn small add"
                class:queued={candidate.queued}
                disabled={candidate.queued || !(n?.preparable || sketching)}
                title={t("queue_hint")}
                onclick={() => app.enqueue(index)}
              >
                <Icon name={candidate.queued ? "check" : "plus"} />
                <span>{candidate.queued ? t("candidates.queued") : t("enqueue")}</span>
              </button>
            </div>
          {/each}
          {#each unfinished as one, place (one.seed)}
            <div class="card pending" aria-busy="true">
              <div class="sketch">
                <span class="picture">
                  {#if partial[one.seed]}<img src={partial[one.seed]} alt="" />{/if}
                  <span class="veil" class:over={!!partial[one.seed]}><span class="pill"><span class="spinner"></span><span class="num">{Math.round(one.share * 100)} %</span></span></span>
                </span>
                <span class="caption">
                  <span class="num">{(s?.candidates.length ?? 0) + place + 1}</span>
                  <code class="faint seed">{one.seed}</code>
                </span>
              </div>
              <div class="wait"><div class="progress"><span style:width={`${Math.round(one.share * 100)}%`}></span></div></div>
            </div>
          {/each}
        </div>
      </div>
    {:else if !running}
      <!-- The New World before it has land: a blank sheet ruled like a map. -->
      <div class="land">
        <div class="sheet">
          {#if sketching}
            <span class="spinner"></span>
            <p class="dim">{s?.running || t("stage.candidates")}</p>
          {:else if drawn.length}
            <Icon name="image" />
            {#each drawn as [key, id] (key)}
              <div class="drawn">
                <p>{drawnText(key, id)}</p>
                <div class="row">
                  <button class="btn small" disabled={locked || !n?.template_enabled} onclick={() => app.openEditor(key)}>{t("editor.edit")}</button>
                  <button class="btn small" disabled={locked} onclick={() => app.call("clear_land_image", { continent: key })}>{t("land_image_clear")}</button>
                </div>
              </div>
            {/each}
          {:else}
            <h2>{t("editor.title")}</h2>
            <p class="dim">{n?.template_enabled || !n?.editor_problem ? t("editor.open_tip") : n.editor_problem}</p>
            <div class="row">
              <button class="btn" disabled={locked || !n?.candidates_enabled} title={n?.sketch_problem ?? t("sketch.open_tip")}
                onclick={() => app.act("sketch_candidates")}>{t("sketch.open")}</button>
              <button class="btn primary" disabled={locked || !n?.template_enabled} title={n?.editor_problem ?? t("editor.open_tip")} onclick={() => app.openEditor()}>{t("editor.open")}</button>
            </div>
          {/if}
        </div>
      </div>
    {/if}

    {#if !running}<QueueList />{/if}
  </div>
</div>

<style>
  .view {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
  .pane-head {
    overflow: hidden;
    container-type: inline-size;
  }
  .land-tools {
    flex: 0 1 auto;
    display: flex;
    gap: 4px;
    min-width: 0;
  }
  .land-tools .btn {
    display: block;
    flex: 0 1 auto;
    min-width: 0;
    line-height: 20px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .stage {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    background: var(--canvas);
  }
  .land {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }
  .sheet {
    --rule: rgba(255, 255, 255, 0.045);
    width: min(100%, 720px);
    aspect-ratio: 2 / 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 24px 12%;
    border: 1px solid var(--line-2);
    background:
      repeating-linear-gradient(90deg, var(--rule) 0 1px, transparent 1px 12.5%),
      repeating-linear-gradient(180deg, var(--rule) 0 1px, transparent 1px 25%),
      var(--map-bg);
    background-position: -1px -1px;
    color: var(--text-2);
    text-align: center;
  }
  :global(:root[data-theme="light"]) .sheet {
    --rule: rgba(0, 0, 0, 0.06);
  }
  @media (prefers-color-scheme: light) {
    :global(:root:not([data-theme="dark"]):not([data-theme="incognita"])) .sheet {
      --rule: rgba(0, 0, 0, 0.06);
    }
  }
  .sheet p {
    max-width: 460px;
    font-size: 12.5px;
    line-height: 1.5;
  }
  .sheet h2 {
    color: var(--text);
  }
  .drawn {
    display: grid;
    justify-items: center;
    gap: 4px;
  }
  .row {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
    justify-content: center;
  }
  .outcome {
    flex: none;
    align-items: flex-start;
    margin: 12px 12px 0;
  }
  .said {
    flex: 1;
    min-width: 0;
    display: grid;
    gap: 6px;
    padding-top: 1px;
  }
  .failure {
    max-height: 120px;
    overflow: auto;
    white-space: pre-line;
    overflow-wrap: anywhere;
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .run {
    display: grid;
    gap: 10px;
    width: min(100%, 620px);
    margin: 0 auto;
    padding: 32px 24px;
  }
  .stage > .run:only-child {
    margin: auto;
  }
  .run-top {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .run-title {
    flex: 1;
    min-width: 0;
  }
  .making {
    margin-top: 2px;
    color: var(--text-2);
    font-size: 12px;
  }
  .percent {
    font-size: 15px;
    font-weight: 600;
  }
  .run-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 14px;
    color: var(--text-2);
    font-size: 12px;
  }
  .phases {
    display: grid;
    gap: 1px;
    margin: 4px 0;
    padding: 6px 0;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: var(--panel);
    list-style: none;
    font-size: 12.5px;
  }
  .phases li {
    display: grid;
    grid-template-columns: 22px minmax(0, 1fr) auto;
    align-items: center;
    column-gap: 6px;
    min-height: 26px;
    padding: 3px 12px 3px 8px;
    color: var(--text-3);
  }
  .phases .mark {
    display: flex;
    justify-content: center;
  }
  .phases .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .phases .count {
    color: var(--text-3);
    font-size: 11.5px;
  }
  .phases .steps {
    grid-column: 2 / -1;
    overflow: hidden;
    color: var(--text-2);
    font-size: 11.5px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .phases li.done {
    color: var(--text-2);
  }
  .phases li.done :global(svg) {
    color: var(--ok);
  }
  .phases li.running {
    background: var(--field);
    color: var(--text);
    font-weight: 500;
  }
  .phases li.running .count,
  .phases li.partial .count {
    color: var(--accent-text);
  }
  .phases li.partial {
    color: var(--text-2);
  }
  .dot {
    width: 7px;
    height: 7px;
    border: 1px solid var(--line-3);
    border-radius: 50%;
  }
  .partial .dot {
    border-color: var(--accent);
    background: linear-gradient(90deg, var(--accent) 50%, transparent 50%);
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
  .sketches {
    display: grid;
    gap: 10px;
    padding: 12px;
  }
  .sketching {
    display: grid;
    gap: 8px;
    width: min(100%, 620px);
    margin: 0 auto;
  }
  .sketching .count {
    color: var(--text-2);
    font-size: 12px;
  }
  .grid {
    display: grid;
    width: 100%;
    margin: 0 auto;
    gap: 8px;
  }
  .card {
    display: grid;
    gap: 4px;
    align-content: start;
    padding: 4px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: var(--panel);
  }
  .card:hover:not(:has(.sketch:disabled)) {
    border-color: var(--line-3);
  }
  .card.on {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .sketch {
    display: grid;
    gap: 4px;
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--text);
    font: inherit;
    text-align: left;
  }
  .add {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    min-width: 0;
  }
  .add span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .add.queued {
    color: var(--accent-text);
  }
  .picture {
    position: relative;
    display: block;
    aspect-ratio: 2 / 1;
    overflow: hidden;
    background: var(--map-bg);
  }
  .picture img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: contain;
    image-rendering: pixelated;
  }
  .veil {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background: color-mix(in srgb, var(--map-bg) 55%, transparent);
    color: var(--text);
    font-size: 13px;
  }
  /* A map shown so far stays clear: only the percentage sits on it. */
  .veil.over {
    background: transparent;
  }
  .pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 3px 10px;
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    background: color-mix(in srgb, var(--panel) 85%, transparent);
  }
  .pending .wait {
    display: flex;
    align-items: center;
    height: 26px;
    padding: 0 2px;
  }
  .pending .wait .progress {
    flex: 1;
  }
  .caption {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    height: 20px;
    padding: 0 2px;
    font-size: 12px;
  }
  .caption > span {
    flex: none;
    white-space: nowrap;
  }
  .chosen {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    color: var(--accent-text);
  }
  .seed {
    margin-left: auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    font-size: 11px;
  }
  @container (max-width: 560px) {
    .pane-title,
    .pane-sub {
      display: none;
    }
  }
</style>
