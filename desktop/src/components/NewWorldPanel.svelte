<script lang="ts">
  // The inspector of the new world: its continents, each with its type and own choices, what
  // holds for the whole world, seed and code; the exact values of each continent; where it goes
  // and the queue. Under every tab: the location budget and Generate.
  import { app, grouped, t, type NewTab } from "../lib/app.svelte";
  import type { ControlInfo, ValueState } from "../lib/types";
  import { copyText, pickFolder, readText, saveFile } from "../lib/native";
  import Icon from "./Icon.svelte";
  import Check from "./ui/Check.svelte";
  import Section from "./ui/Section.svelte";
  import Tabs from "./ui/Tabs.svelte";
  import ValueField from "./ui/ValueField.svelte";

  const s = $derived(app.now);
  const n = $derived(s?.new);
  const busy = $derived(!!s?.busy);
  // While a world is made the next one can be prepared, so only other work locks the controls.
  const locked = $derived(busy && !n?.preparable);
  let seedText = $state<string | null>(null);
  let codeText = $state<string | null>(null);

  const tabs = $derived<{ value: NewTab; label: string; count?: number }[]>([
    { value: "world", label: t("new_tab.world") },
    { value: "advanced", label: t("new_tab.advanced"), count: n?.changed || undefined },
    { value: "output", label: t("new_tab.output"), count: n?.queue.length || undefined },
  ]);

  const budget = $derived(app.info?.budget ?? 31200);
  const share = $derived(Math.min(1, (n?.estimate ?? 0) / 32000));
  const level = $derived(!n?.estimate ? "" : n.over_budget ? "over" : n.estimate > budget * 0.94 ? "near" : "ok");
  const running = $derived(busy && (s?.task === "generate" || s?.task === "queue"));
  const percent = $derived(Math.round((s?.fraction ?? 0) * 100));
  const groups = $derived(app.info?.groups ?? []);
  // The continents in their order, and those switched on (whose exact values the Advanced tab
  // holds); the lobby cover applies while any land is generated.
  const continentKeys = $derived(Object.keys(n?.continents ?? {}));
  const enabledKeys = $derived(Object.keys(n?.changed_by ?? {}));
  const showCover = $derived(!!n && (!n.keeps_geography || Object.keys(n.regions ?? {}).length > 0));
  let pickedContinent = $state("america");
  let extraResourcesOpen = $state<Record<string, boolean>>({});
  const advancedContinent = $derived(
    enabledKeys.includes(pickedContinent) ? pickedContinent : (enabledKeys[0] ?? "america"),
  );
  const controls = $derived(app.info?.controls.filter((c) => c.advanced) ?? []);

  async function seedDone(): Promise<void> {
    if (seedText === null) return;
    const value = seedText;
    seedText = null;
    if (value.trim() && value.trim() !== n?.seed) await app.act("set_seed", { value });
  }

  async function codeDone(): Promise<void> {
    if (codeText === null) return;
    const value = codeText;
    codeText = null;
    if (value.trim() && value.trim() !== n?.code) await app.act("use_code", { value });
  }

  async function paste(): Promise<void> {
    const text = (await readText()).trim();
    if (text) await app.act("set_seed", { value: text });
  }

  async function copyCode(): Promise<void> {
    if (!n) return;
    await copyText(n.code);
    app.toast("success", t("copied"));
  }

  async function destination(kind: string): Promise<void> {
    if (kind === n?.destination) return;
    await app.call("set_destination", { kind });
    if (kind !== "library") await chooseTarget(kind);
  }

  async function chooseTarget(kind = n?.destination ?? "library"): Promise<void> {
    const path =
      kind === "mod"
        ? await pickFolder(t("destination_choose"))
        : await saveFile(t("export_file"), "world.rnworld", [{ name: "World", extensions: ["rnworld"] }]);
    if (path) await app.call("set_destination", { kind, path });
  }

  function blurOnEnter(event: KeyboardEvent): void {
    if (event.key === "Enter") (event.currentTarget as HTMLInputElement).blur();
  }
</script>

{#snippet quickRows(
  owner: string,
  levels: Record<string, string | null>,
  choose: (name: string, level: string) => void,
  hideGeography: boolean,
  preset: string,
)}
  <!-- The same questions for every continent; a world that keeps the real Americas hides the
       ones about land it does not make (America's only), and the Fantasy world type the one
       about the land's amount (its land is the fantasy continent's). -->
  <div class="props">
    {#each (app.info?.quick ?? []).filter((item) => !(hideGeography && item.geography) && !(preset === "fantasy" && item.fantasy)) as item (item.name)}
      <label class="key" for={`quick-${owner}-${item.name}`} title={t(`quick.${item.name}.about`)}>{t(`quick.${item.name}`)}</label>
      <select
        id={`quick-${owner}-${item.name}`}
        class="input val"
        class:custom={levels[item.name] === null}
        title={t(`quick.${item.name}.about`)}
        value={levels[item.name] ?? ""}
        disabled={locked}
        onchange={(event) => choose(item.name, event.currentTarget.value)}
      >
        {#if levels[item.name] === null}<option value="" disabled>{t("quick.custom")}</option>{/if}
        {#each item.levels as level (level)}
          <option value={level}>{t(`quick.${item.name}.${level}`)}</option>
        {/each}
      </select>
    {/each}
  </div>
{/snippet}

{#snippet controlFields(
  continent: string,
  members: ControlInfo[],
  values: Record<string, ValueState>,
  region?: string,
)}
  {@const nativeMembers = members.filter((c) => !c.extra)}
  {@const extraMembers = members.filter((c) => c.extra)}
  {@const extraActive = extraMembers.filter((c) => (values[c.key]?.shown ?? 0) > 0).length}
  {@const extraOpen = !!extraResourcesOpen[continent]}
  <div class="values">
    {#each nativeMembers as control (control.key)}
      {#if values[control.key]}
        {#if control.toggle}
          <Check checked={values[control.key].shown > 0} disabled={locked}
            label={control.label ?? t(`control.${control.key}`)} hint={control.help ?? t(`control.${control.key}.about`)}
            onchange={(value) => region ? app.call("set_region_value", { region, key: control.key, value: value ? 1 : 0 }) : app.call("set_value", { key: control.key, value: value ? 1 : 0 })} />
        {:else}
          <ValueField {control} value={values[control.key]} disabled={locked} {region} />
        {/if}
      {/if}
    {/each}
  </div>
  {#if extraMembers.length}
    <div class="extra-resources">
      <button type="button" class="extra-toggle" aria-expanded={extraOpen}
        onclick={() => (extraResourcesOpen[continent] = !extraOpen)}>
        <Icon name={extraOpen ? "chevronDown" : "chevronRight"} />
        <span>{t("resources.missing")}</span>
        {#if extraActive}<span class="count num">{extraActive}</span>{/if}
      </button>
      {#if extraOpen}
        <p class="hint">{t("resources.missing.about")}</p>
        <div class="values">
          {#each extraMembers as control (control.key)}
            {#if values[control.key]}
              <ValueField {control} value={values[control.key]} disabled={locked} {region} />
            {/if}
          {/each}
        </div>
      {/if}
    </div>
  {/if}
{/snippet}

<div class="pane-head">
  <Tabs label={t("new_world")} options={tabs} value={app.newTab} onchange={(tab) => (app.newTab = tab)} />
</div>

<div class="body scroll">
  {#if n?.notice}
    <div class="notice msg warn"><Icon name="warning" /><p>{n.notice}</p></div>
  {/if}

  {#if app.newTab === "world"}
    <Section id="new.continents" title={t("continent.title")}>
      {#if n?.has_scenario}
        <div class="continent">
          <div class="continent-head">
            <span class="key">{t("scenario.title")}</span>
            <select
              class="input type"
              aria-label={t("scenario.title")}
              title={t("scenario.about")}
              value={String(n.scenario ?? 0)}
              disabled={locked}
              onchange={(event) => app.call("set_value", { key: "new_world.scenario", value: Number(event.currentTarget.value) })}
            >
              {#each n.scenarios ?? [] as item (item.code)}
                <option value={String(item.code)}>{item.label}</option>
              {/each}
            </select>
          </div>
          {#if n.scenario_about}<p class="hint">{n.scenario_about}</p>{/if}
        </div>
      {/if}
      {#each continentKeys as key (key)}
        {@const enabled = !!n?.continents[key]}
        {@const region = n?.regions[key]}
        <div class="continent" class:off={!enabled}>
          <div class="continent-head">
            <Check checked={enabled} disabled={locked || (n?.scenario ?? 0) !== 0} label={t(`continent.${key}`)}
              onchange={(value) => app.call("set_continent", { key, value })} />
            {#if enabled && key === "america"}
              <select class="input type" aria-label={t("type")} title={t("type")} value={n?.choice} disabled={locked}
                onchange={(event) => app.call("set_choice", { choice: event.currentTarget.value })}>
                {#each n?.choices ?? app.info?.choices ?? [] as choice (choice)}
                  <option value={choice}>{t(`type.${choice}`)}</option>
                {/each}
              </select>
            {:else if enabled && region}
              <select class="input type" aria-label={t("type")} title={t("type")} value={region.preset} disabled={locked}
                onchange={(event) => app.call("set_region_preset", { key, preset: event.currentTarget.value })}>
                {#each n?.regional_types ?? [] as type (type)}
                  <option value={type}>{t(`type.${type}`)}</option>
                {/each}
              </select>
            {/if}
          </div>
          {#if enabled && key === "america" && n}
            <div class="continent-body">
              <p class="hint">
                {t(`type.${n.choice}.about`)}
                {#if n.mode}{t("forge.drawn", { type: t(`type.${n.preset}`) })}{/if}
              </p>
              {#if n.mode === "chaos"}
                <div>
                  <button class="btn small" disabled={locked} title={t("randomize_settings.about")}
                    onclick={() => app.call("randomize_settings")}>{t("randomize_settings")}</button>
                </div>
              {/if}
              {@render quickRows(
                "america",
                n.quick,
                (name, level) => app.call("set_quick", { name, level }),
                !!n.keeps_geography,
                n.preset,
              )}
              {#if n.values["new_world.keep_geography"]}
                <Check
                  checked={(n.values["new_world.keep_geography"].shown ?? 0) > 0}
                  disabled={locked}
                  label={t("control.new_world.keep_geography")}
                  hint={t("control.new_world.keep_geography.about")}
                  info={t("control.new_world.keep_geography.info")}
                  onchange={(value) => app.call("set_value", { key: "new_world.keep_geography", value: value ? 1 : 0 })}
                />
              {/if}
              {#if n.values["new_world.expand_oceans"]}
                <Check
                  checked={(n.values["new_world.expand_oceans"].shown ?? 0) > 0}
                  disabled={locked}
                  label={t("control.new_world.expand_oceans")}
                  hint={t("control.new_world.expand_oceans.about")}
                  info={t("control.new_world.expand_oceans.info")}
                  onchange={(value) => app.call("set_value", { key: "new_world.expand_oceans", value: value ? 1 : 0 })}
                />
              {/if}
              {#if n.values["new_world.world_resources"]}
                <Check
                  checked={(n.values["new_world.world_resources"].shown ?? 0) > 0}
                  disabled={locked}
                  label={t("control.new_world.world_resources")}
                  hint={t("control.new_world.world_resources.about")}
                  info={t("control.new_world.world_resources.info")}
                  onchange={(value) => app.call("set_value", { key: "new_world.world_resources", value: value ? 1 : 0 })}
                />
              {/if}
              <Check
                checked={(n.values["new_world.reveal_at_start"]?.shown ?? 0) > 0}
                disabled={locked}
                label={t("control.new_world.reveal_at_start")}
                hint={t("control.new_world.reveal_at_start.about")}
                info={t("control.new_world.reveal_at_start.info")}
                onchange={(value) => app.call("set_value", { key: "new_world.reveal_at_start", value: value ? 1 : 0 })}
              />
            </div>
          {:else if enabled && region}
            <div class="continent-body">
              <p class="hint">{t(`type.${region.preset}.about`)}</p>
              {@render quickRows(
                key,
                region.quick,
                (name, level) => app.call("set_region_quick", { region: key, name, level }),
                false,
                region.preset,
              )}
              {#if region.morocco}
                <label class="field">
                  <span class="key">{t("continent.morocco")}</span>
                  <select class="input" disabled={locked} value={region.morocco}
                    onchange={(event) => app.call("set_morocco", { policy: event.currentTarget.value })}>
                    {#each ["restore", "emirate", "castile", "granada"] as policy (policy)}
                      <option value={policy}>{t(`continent.morocco.${policy}`)}</option>
                    {/each}
                  </select>
                </label>
              {/if}
              {#if region.mamluks}
                <label class="field">
                  <span class="key">{t("continent.mamluks")}</span>
                  <select class="input" disabled={locked} value={region.mamluks}
                    onchange={(event) => app.call("set_mamluks", { policy: event.currentTarget.value })}>
                    {#each ["restore", "damascus"] as policy (policy)}
                      <option value={policy}>{t(`continent.mamluks.${policy}`)}</option>
                    {/each}
                  </select>
                </label>
              {/if}
              {#if region.realm_options.length}
                <div class="field realms">
                  <span class="key">{t("continent.realms")}</span>
                  <p class="hint">{t("continent.realms.about")}</p>
                  {#each region.realm_options as tag (tag)}
                    <Check checked={region.keep.includes(tag)} disabled={locked}
                      label={region.realm_names[tag] ?? tag}
                      onchange={(kept) => app.call("set_african_realms", {
                        tags: kept ? [...region.keep, tag] : region.keep.filter((other) => other !== tag),
                      })} />
                  {/each}
                </div>
              {/if}
              {#if key === "africa"}
                <Check checked={region.require_asia_connection} disabled={locked}
                  label={t("continent.africa.asia_connection")}
                  info={t("continent.africa.asia_connection.info")}
                  onchange={(required) => app.call("set_asia_connection", { required })} />
                {#if region.require_asia_connection}
                  <div class="sub">
                    <Check checked={region.require_vanilla_asia_connection} disabled={locked}
                      label={t("continent.africa.asia_connection.vanilla")}
                      info={t("continent.africa.asia_connection.vanilla.info")}
                      onchange={(required) => app.call("set_vanilla_asia_connection", { required })} />
                  </div>
                {/if}
                <Check checked={region.iberia_connection !== "off"} disabled={locked}
                  label={t("continent.africa.iberia_connection")}
                  hint={t("continent.africa.iberia_connection.about")}
                  info={t("continent.africa.iberia_connection.info")}
                  onchange={(allowed) => app.call("set_iberia_connection", { mode: allowed ? "allowed" : "off" })} />
                {#if region.iberia_connection !== "off"}
                  <div class="sub">
                    <Check checked={region.iberia_connection === "required"} disabled={locked}
                      label={t("continent.africa.iberia_connection.required")}
                      onchange={(required) => app.call("set_iberia_connection", { mode: required ? "required" : "allowed" })} />
                  </div>
                {/if}
              {/if}
              {#if region.has_world_resources}
                <Check
                  checked={!!region.world_resources}
                  disabled={locked}
                  label={t("control.new_world.world_resources")}
                  hint={t("control.new_world.world_resources.about")}
                  info={t("control.new_world.world_resources.info")}
                  onchange={(value) => app.call("set_region_value", { region: key, key: "new_world.world_resources", value: value ? 1 : 0 })}
                />
              {/if}
              <Check
                checked={region.reveal}
                disabled={locked}
                label={t("control.new_world.reveal_at_start")}
                hint={t("control.new_world.reveal_at_start.about")}
                info={t("control.new_world.reveal_at_start.info")}
                onchange={(value) => app.call("set_region_value", { region: key, key: "new_world.reveal_at_start", value: value ? 1 : 0 })}
              />
            </div>
          {/if}
        </div>
      {/each}
    </Section>

    {#if n && (n.sea_circumnavigation != null || showCover)}
      <Section id="new.whole" title={t("whole_world")}>
        <div class="values">
          {#if n.sea_circumnavigation != null}
            <Check checked={n.sea_circumnavigation} disabled={locked}
              label={t("continent.sea_circumnavigation")}
              onchange={(enabled) => app.call("set_sea_circumnavigation", { enabled })} />
          {/if}
          {#if showCover}
            <!-- The stored preference says "shown"; this box says "covered", so it is inverted. -->
            <Check checked={!s?.preferences.show_new_world} disabled={locked}
              label={t("lobby_cover")} hint={t("lobby_cover_about")} info={t("lobby_cover_hint")}
              onchange={(value) => app.call("set_show_new_world", { value: !value })} />
          {/if}
        </div>
      </Section>
    {/if}

    <Section id="new.identity" title={t("world_identity")}>
      <label class="field">
        <span class="key">{t("seed")}</span>
        <span class="row">
          <input
            class="input mono"
            value={seedText ?? n?.seed ?? ""}
            disabled={locked}
            inputmode="numeric"
            oninput={(event) => (seedText = event.currentTarget.value)}
            onblur={seedDone}
            onkeydown={blurOnEnter}
          />
          <button class="btn" disabled={locked} onclick={() => app.call("randomize")}>{t("random")}</button>
        </span>
      </label>
      <label class="field">
        <span class="key">{t("code")}</span>
        <span class="row">
          <input
            class="input mono code"
            value={codeText ?? n?.code ?? ""}
            placeholder={t("code_hint")}
            title={t("code_hint")}
            disabled={locked}
            oninput={(event) => (codeText = event.currentTarget.value)}
            onblur={codeDone}
            onkeydown={blurOnEnter}
          />
          <button class="btn icon" onclick={copyCode} title={t("copy")} aria-label={t("copy")}><Icon name="copy" /></button>
          <button class="btn icon" disabled={locked} onclick={paste} title={t("paste")} aria-label={t("paste")}><Icon name="paste" /></button>
        </span>
      </label>
      <p class="hint">{t("code_hint")}</p>
      {#if n?.algorithms.length}
        <label class="field">
          <span class="key">{t("epoch.title")}</span>
          <select
            class="input"
            value={String(n.algorithm)}
            disabled={locked}
            onchange={(event) => app.act("set_algorithm", { value: Number(event.currentTarget.value) })}
          >
            {#each n.algorithms as item (item.epoch)}<option value={String(item.epoch)}>{item.label}</option>{/each}
          </select>
        </label>
        <p class="hint">{t("epoch.about")}</p>
      {/if}
    </Section>
  {:else if app.newTab === "advanced"}
    <div class="advanced-head">
      <p class="hint">{t("customize_hint")}</p>
      <button class="btn small" disabled={!n?.changed || locked} onclick={() => app.call("reset_values")}>{t("reset_all")}</button>
    </div>
    {#if enabledKeys.length > 1 || (enabledKeys.length === 1 && enabledKeys[0] !== "america")}
      <div class="switch" role="tablist" aria-label={t("continent.title")}>
        {#each enabledKeys as key (key)}
          <button role="tab" class="switch-item" class:active={key === advancedContinent}
            aria-selected={key === advancedContinent} onclick={() => (pickedContinent = key)}>
            <span>{t(`continent.${key}`)}</span>
            {#if n?.changed_by[key]}<span class="count num" title={t("custom_some", { count: n.changed_by[key] })}>{n.changed_by[key]}</span>{/if}
          </button>
        {/each}
      </div>
    {/if}
    {#if advancedContinent === "america" && n}
      {#each groups as group (group)}
        {@const members = controls.filter((c) => c.group === group && n.values[c.key])}
        {@const changed = members.filter((c) => n.values[c.key]?.changed).length}
        {#if members.length}
        <Section id={`new.group.${group}`} title={t(`group.${group}`)}>
          {#snippet aside()}{#if changed}<span class="changed">{t("custom_some", { count: changed })}</span>{/if}{/snippet}
          {#if group === "resources"}<p class="hint">{t("group.resources.about")}</p>{/if}
          {@render controlFields("america", members, n.values)}
        </Section>
        {/if}
      {/each}
    {:else if n?.regions[advancedContinent]}
      {@const name = advancedContinent}
      {@const region = n.regions[advancedContinent]}
      {#each groups as group (group)}
        {@const members = region.controls.filter((control) => control.group === group)}
        {@const changed = members.filter((control) => region.values[control.key]?.changed).length}
        {#if members.length}
          <Section id={`new.advanced.${name}.${group}`} title={t(`group.${group}`)}>
            {#snippet aside()}{#if changed}<span class="changed">{t("custom_some", { count: changed })}</span>{/if}{/snippet}
            {#if group === "resources"}<p class="hint">{t("group.resources.about")}</p>{/if}
            {@render controlFields(name, members, region.values, name)}
          </Section>
        {/if}
      {/each}
    {/if}
  {:else}
    <Section id="new.output" title={t("output")}>
      <div class="choices" role="radiogroup" aria-label={t("output")}>
        {#each app.info?.destinations ?? [] as key (key)}
          <label class="check" class:disabled={locked}>
            <input type="radio" name="destination" checked={(n?.destination ?? "library") === key} disabled={locked} onchange={() => destination(key)} />
            <span>{t(`destination.${key}`)}</span>
          </label>
        {/each}
      </div>
      {#if n && n.destination !== "library"}
        <div class="row">
          <input class="input mono" readonly value={n.target} placeholder={t("destination_missing")} title={n.target} />
          <button class="btn" disabled={locked} onclick={() => chooseTarget()}>{t("destination_choose")}</button>
        </div>
      {:else}
        <Check
          checked={!!n?.install}
          disabled={locked}
          label={t("install")}
          hint={n?.install ? t("generation_install") : t("generation_keep")}
          onchange={(value) => app.call("set_install", { value })}
        />
      {/if}
      <p class="hint">{t("output_hint")}</p>
    </Section>

    <Section id="new.queue" title={t("queue_title")}>
      {#snippet aside()}{#if n?.queue.length}<span class="num">{t("queue_count", { count: n.queue.length - n.queue_failed })}</span>{#if n.queue_failed}<span class="num"> · {t("queue_failed_count", { count: n.queue_failed })}</span>{/if}{/if}{/snippet}
      <p class="hint">{t("queue_hint")}</p>
      {#if n?.queue.length}
        <div class="row">
          <button class="btn" disabled={busy} onclick={() => app.act("start_queue")}>{t("run_queue")}</button>
          <button class="btn ghost" onclick={() => app.call("clear_queue")}>{t("clear_queue")}</button>
        </div>
      {/if}
    </Section>
  {/if}
</div>

<div class="generate">
  <div class="budget {level}" title={t("estimate_tip")}>
    <span class="key">{t("dock.budget")}</span>
    <span class="num value">{n?.estimate ? grouped(n.estimate) : "—"} / ~{grouped(32000)}</span>
    <span class="meter"><span style:width={`${share * 100}%`}></span><i style:left={`${(budget / 32000) * 100}%`}></i></span>
  </div>
  {#if running}
    <p class="note"><span class="spinner"></span><span>{s?.phase === "cancelling" ? t("cancelling") : t("dock.forging")}</span><span class="num">{percent} %</span></p>
  {:else if n?.problem}
    <p class="note problem" title={n.problem}><Icon name="warning" /><span>{n.problem}</span></p>
  {:else}
    <p class="note" title={n?.hint}><span>{n?.hint}</span></p>
  {/if}
  <div class="actions">
    <button class="btn" disabled={!!n?.queue_problem} title={n?.queue_problem ?? t("queue_hint")} onclick={() => app.enqueue()}>
      {t("enqueue")}{#if n?.queue.length}<span class="count num">{n.queue.length}</span>{/if}
    </button>
    {#if running}
      <button class="btn grow" disabled={s?.phase !== "running"} onclick={() => app.call("cancel")}>{t("cancel")}</button>
    {:else}
      <button class="btn primary grow" disabled={!!n?.problem || busy} title={n?.problem ?? "Ctrl+Enter"} onclick={() => app.act("start")}>{t("generate")}</button>
    {/if}
  </div>
</div>

<style>
  .sub {
    margin-left: 22px;
  }
  .realms {
    margin-bottom: 6px;
  }
  .body {
    flex: 1;
    min-height: 0;
  }
  .notice {
    margin: 10px 12px 2px;
  }
  .props {
    padding-top: 2px;
  }
  .props .input {
    height: 24px;
    font-size: 12.5px;
  }
  .custom {
    color: var(--warn);
  }
  .continent {
    display: grid;
    gap: 4px;
    padding: 8px 0;
    border-top: 1px solid var(--line);
  }
  .continent:first-child {
    padding-top: 0;
    border-top: 0;
  }
  .continent:last-child {
    padding-bottom: 0;
  }
  .continent-head {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 26px;
  }
  .continent-head > :global(.check) {
    flex: 1;
    min-width: 0;
    font-weight: 600;
  }
  .continent.off > .continent-head > :global(.check) {
    font-weight: 400;
    color: var(--text-2);
  }
  .continent-head > .type {
    flex: none;
    width: 52%;
    height: 24px;
    font-size: 12.5px;
  }
  .continent-body {
    display: grid;
    gap: 6px;
    padding-left: 22px;
  }
  .switch {
    display: flex;
    gap: 2px;
    margin: 10px 12px 2px;
    padding: 2px;
    border-radius: 6px;
    background: var(--field);
    box-shadow: inset 0 0 0 1px var(--line-2);
  }
  .switch-item {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    min-width: 0;
    height: 24px;
    padding: 0 6px;
    border: 0;
    border-radius: 4px;
    background: transparent;
    color: var(--text-2);
    font: inherit;
    font-size: 12.5px;
    cursor: pointer;
  }
  .switch-item > span:first-child {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .switch-item:hover:not(.active) {
    color: var(--text);
  }
  .switch-item.active {
    background: var(--accent-soft);
    color: var(--text);
    font-weight: 600;
  }
  .switch-item .count {
    margin-left: 0;
    background: var(--panel);
    color: var(--accent-text);
    font-weight: 400;
  }
  .continent-body .field .input {
    height: 24px;
    font-size: 12.5px;
  }
  .row {
    display: flex;
    align-items: center;
    gap: 4px;
    min-width: 0;
  }
  .row > .input {
    flex: 1;
    min-width: 0;
  }
  .code {
    font-size: 11px;
  }
  .advanced-head {
    display: grid;
    justify-items: start;
    gap: 8px;
    padding: 10px 12px;
    border-bottom: 1px solid var(--line);
  }
  .values {
    display: grid;
    gap: 4px;
  }
  .extra-resources {
    display: grid;
    gap: 6px;
    margin-top: 4px;
    padding-top: 6px;
    border-top: 1px solid var(--line);
  }
  .extra-toggle {
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 2px 0;
    border: 0;
    background: transparent;
    color: var(--text-2);
    font: 600 12px var(--font);
    text-align: left;
    cursor: pointer;
  }
  .extra-toggle:hover {
    color: var(--text);
  }
  .extra-toggle :global(svg) {
    color: var(--text-3);
  }
  .changed {
    color: var(--accent-text);
  }
  .choices {
    display: grid;
    gap: 4px;
  }
  .generate {
    flex: none;
    display: grid;
    gap: 6px;
    padding: 10px 12px 12px;
    border-top: 1px solid var(--line);
    background: var(--panel);
  }
  .budget {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: baseline;
    gap: 3px 8px;
    font-size: 12px;
  }
  .budget .key {
    color: var(--text-2);
  }
  .meter {
    position: relative;
    grid-column: 1 / -1;
    height: 4px;
    background: var(--field);
    box-shadow: inset 0 0 0 1px var(--line-2);
  }
  .meter span {
    display: block;
    height: 100%;
    background: var(--ok);
  }
  .meter i {
    position: absolute;
    top: -2px;
    width: 1px;
    height: 8px;
    background: var(--text-2);
  }
  .near .meter span {
    background: var(--warn);
  }
  .over .meter span {
    background: var(--danger);
  }
  .over .value {
    color: var(--danger);
  }
  .note {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    min-height: 34px;
    color: var(--text-3);
    font-size: 12px;
    line-height: 1.4;
  }
  .note span:not(.spinner):not(.num) {
    flex: 1;
    min-width: 0;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .note .spinner {
    margin-top: 2px;
  }
  .note.problem {
    color: var(--warn);
  }
  .note :global(svg) {
    flex: none;
    margin-top: 1px;
  }
  .actions {
    display: flex;
    gap: 6px;
  }
  .grow {
    flex: 1;
  }
  .count {
    margin-left: 6px;
    padding: 0 5px;
    border-radius: 8px;
    background: var(--field);
    color: var(--text-2);
    font-size: 11px;
  }
</style>
