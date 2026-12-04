<script lang="ts">
  // A world's map: the canvas, its toolbar (overlays, pictures, zoom), the hover card, the card of
  // a location clicked, what is isolated and the minimap. The lens and the legend are chosen in
  // the inspector through the shared session.
  import { onDestroy, onMount, untrack, type Snippet } from "svelte";
  import { app, grouped, t } from "../lib/app.svelte";
  import { LAND, developmentText, type Facts } from "../lib/atlas";
  import { landKeys, pinColour, placeIndex, strokeMode } from "../lib/editing";
  import { loadAtlas, releaseAtlas } from "../lib/atlasCache";
  import {
    between,
    clamp,
    fit,
    toAtlas,
    toScreen,
    zoomAt,
    type Camera,
  } from "../lib/camera";
  import { profile, PRECIOUS_MARKS } from "../lib/lenses";
  import { createRenderer, paintBox, type Renderer, type Theme } from "../lib/mapgl";
  import type { MapSession } from "../lib/mapSession.svelte";
  import { copyImage, saveFile } from "../lib/native";
  import Chronicle from "./history/Chronicle.svelte";
  import Region from "./history/Region.svelte";
  import Relations from "./history/Relations.svelte";
  import Society from "./history/Society.svelte";
  import "./history/history.css";
  import Icon from "./Icon.svelte";
  import Tabs from "./ui/Tabs.svelte";

  let {
    world,
    session,
    camera = $bindable<Camera | null>(null),
    compact = false,
    lensPicker = false,
    head,
    onCompare,
  }: {
    world: string;
    session: MapSession;
    camera?: Camera | null;
    compact?: boolean;
    /** A lens list in the toolbar, for when the inspector is hidden. */
    lensPicker?: boolean;
    head?: Snippet;
    onCompare?: () => void;
  } = $props();

  const viewer = untrack(() => compact) ? `compare-${crypto.randomUUID()}` : "main";
  let failed = $state(false);
  let generation = 0;
  let loading = $state(true);
  let host: HTMLDivElement;
  let canvas: HTMLCanvasElement;
  let labelCanvas: HTMLCanvasElement;
  let minimap = $state<HTMLCanvasElement>();
  let renderer: Renderer | null = null;
  let rendererKind = $state("");
  let view = $state({ width: 1, height: 1 });
  let cam = $state<Camera>({ x: 0, y: 0, scale: 1 });
  let hover = $state(-1);
  let pointer = $state({ x: 0, y: 0 });
  let frame = 0;
  let animation = 0;
  let drag = $state<{ x: number; y: number; cam: Camera; moved: boolean } | null>(null);
  // A brush stroke: the locations it has crossed (by key), and whether it paints or takes marks back.
  let stroke: { keys: Set<string>; mode: "paint" | "erase"; x: number; y: number } | null = null;
  let observer: ResizeObserver | null = null;
  let theme: Theme = { ink: [10, 12, 16], accent: [220, 174, 90], ground: [20, 23, 27], rule: [85, 88, 94] };

  const atlas = $derived(session.atlas);
  const facts = $derived<Facts | null>(atlas ? atlas.facts(session.pinned >= 0 ? session.pinned : hover) : null);
  const hoverFacts = $derived<Facts | null>(atlas && hover >= 0 ? atlas.facts(hover) : null);

  // Editing a finished world: the edit tab paints raw materials with a brush; the marks stay on the
  // map as pins (applied ones filled, those not applied yet ringed).
  const edits = $derived(!compact && app.worldTab === "edit" ? (app.now?.world?.edits ?? null) : null);
  const editing = $derived(!!edits && !edits.problem);
  // A rich lode or fishery keeps its resource: a stroke passes over it.
  const locked = $derived(new Set(edits?.places ?? []));
  const painting = $derived(editing && !!session.brush);
  const pins = $derived(editing ? edits : null);

  // The card of a pinned location: its facts, and for a revealed world the society behind its
  // country (traits, chronicle, relations) and the history of its region.
  type CardTab = "place" | "society" | "chronicle" | "relations";
  let cardTab = $state<CardTab>("place");
  const dossier = $derived(facts?.country ? (atlas?.data.history?.countries[facts.country.tag] ?? null) : null);
  const regional = $derived(facts ? (atlas?.data.history?.regions[facts.region] ?? null) : null);
  const hasRegional = $derived(
    !!regional && regional.ambitions.length + regional.heritage.length + regional.changes.length > 0,
  );
  const cardTabs = $derived<{ value: CardTab; label: string; count?: number }[]>(
    dossier
      ? [
          { value: "place", label: t("history.tab_place") },
          { value: "society", label: t("history.tab_society") },
          { value: "chronicle", label: t("history.chronicle"), count: dossier.chronicle.length },
          { value: "relations", label: t("history.tab_relations"), count: dossier.partners.length + dossier.more },
        ]
      : [{ value: "place", label: t("history.tab_place") }],
  );
  // A country without a society (or a place with none) shows the place, whichever tab was last chosen.
  const shownTab = $derived<CardTab>(cardTabs.some((tab) => tab.value === cardTab) ? cardTab : "place");
  const swatches = $derived(new Map((atlas?.data.countries ?? []).map((country) => [country.tag, country.color])));

  /** Pin a location a record names and bring it into view. */
  function goTo(cell: number): void {
    session.pinned = cell;
    zoomToCells([cell]);
  }
  const zoomPercent = $derived(Math.round(cam.scale * 100));

  // -- loading -----------------------------------------------------------------------------------

  // Bridge snapshots replace the world object on every progress update. Compare primitive
  // identities before reloading, so a snapshot cannot dismiss the open place/country card.
  const worldId = $derived(world);
  const atlasRevision = $derived(app.now?.library?.find((entry) => entry.id === worldId)?.atlas_revision ?? "");
  const atlasGame = $derived(`${app.now?.game?.directory ?? ""}|${app.now?.game?.build ?? ""}`);
  const atlasLanguage = $derived(app.info?.language ?? "");

  $effect(() => {
    const id = worldId;
    void atlasLanguage;
    void atlasGame;
    const revision = atlasRevision;
    const request = ++generation;
    untrack(() => {
      loading = true;
      failed = false;
      session.pinned = -1;
      session.match = null;
      session.atlas = null;
      hover = -1;
    });
    void untrack(() => loadAtlas(id, viewer, revision)).then((found) => {
      if (request !== generation) return;
      loading = false;
      if (!found) {
        failed = true;
        return;
      }
      session.atlas = found;
      setup(found);
    }).catch((error: unknown) => {
      if (request !== generation) return;
      console.error("Loading the map failed", error);
      loading = false;
      failed = true;
    });
    return () => { generation++; releaseAtlas(viewer); };
  });

  function setup(found: NonNullable<typeof atlas>): void {
    renderer?.dispose();
    renderer = createRenderer(canvas, found);
    rendererKind = renderer.kind;
    canvas = renderer.canvas;
    renderer.setAtlas(found);
    renderer.setLens(session.layer, session.tribes, t("map.tribes"));
    renderer.setFlags(-1, -1, null);
    readTheme();
    resize();
    cam = camera && camera.scale > 0 ? camera : fit(view, found.width, found.height);
    paintMinimap();
    request();
  }

  function readTheme(): void {
    const style = getComputedStyle(host);
    const parse = (name: string, fallback: [number, number, number]): [number, number, number] => {
      const probe = document.createElement("span");
      probe.style.color = style.getPropertyValue(name);
      host.appendChild(probe);
      const rgb = getComputedStyle(probe).color.match(/\d+/g)?.map(Number);
      probe.remove();
      return rgb && rgb.length >= 3 ? [rgb[0], rgb[1], rgb[2]] : fallback;
    };
    const light = document.documentElement.dataset.theme === "light" ||
      (!document.documentElement.dataset.theme &&
        matchMedia("(prefers-color-scheme: light)").matches);
    const incognita = document.documentElement.dataset.theme === "incognita";
    theme = {
      ink: incognita ? [26, 18, 9] : light ? [44, 32, 18] : [8, 10, 14],
      accent: parse("--map-accent", [255, 213, 74]),
      // Beyond the map's edge lies the window's own ground, ruled in the colour of its lines.
      ground: parse("--map-bg", light ? [211, 215, 220] : [20, 23, 27]),
      rule: parse("--line-3", light ? [161, 163, 167] : [85, 88, 94]),
    };
  }

  // -- drawing -----------------------------------------------------------------------------------

  function request(): void {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function draw(): void {
    frame = 0;
    if (!renderer || !atlas) return;
    renderer.draw(cam, session.overlays, theme);
    const context = labelCanvas?.getContext("2d");
    if (context) {
      drawLabels(context, cam, view, window.devicePixelRatio || 1);
      drawPins(context, cam, view);
    }
    drawMinimapView();
  }

  function resize(): void {
    if (!host) return;
    const rect = host.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const before = view;
    view = { width: Math.max(1, rect.width), height: Math.max(1, rect.height) };
    for (const target of [canvas, labelCanvas]) {
      if (!target) continue;
      target.width = Math.round(view.width * dpr);
      target.height = Math.round(view.height * dpr);
    }
    // A pane shown or hidden keeps what was in the middle of the view in the middle.
    if (atlas && before.width > 1 && (before.width !== view.width || before.height !== view.height)) {
      const [ax, ay] = toAtlas(cam, before.width / 2, before.height / 2);
      setCamera({ scale: cam.scale, x: ax - view.width / 2 / cam.scale, y: ay - view.height / 2 / cam.scale });
    }
    request();
  }

  // How each kind of name is written: its largest size, how it grows with what it names (by the
  // square root of its pixels and by how deep its point lies inside), its letters and its ink.
  const NAMES = {
    country: { max: 20, area: 0.34, room: 1.5, upper: true, spacing: 0.06, weight: 600, italic: false, fill: "rgba(30, 24, 16, 0.9)", halo: "rgba(255, 251, 240, 0.62)" },
    tribe: { max: 14, area: 0.26, room: 1.2, upper: false, spacing: 0, weight: 500, italic: true, fill: "rgba(36, 30, 20, 0.82)", halo: "rgba(255, 251, 240, 0.55)" },
    class: { max: 18, area: 0.18, room: 0.9, upper: false, spacing: 0.02, weight: 600, italic: false, fill: "rgba(30, 24, 16, 0.86)", halo: "rgba(255, 251, 240, 0.58)" },
    region: { max: 18, area: 0.16, room: 0.55, upper: true, spacing: 0.24, weight: 500, italic: false, fill: "rgba(52, 40, 24, 0.74)", halo: "rgba(250, 245, 230, 0.42)" },
    sea: { max: 16, area: 0.14, room: 0.6, upper: false, spacing: 0.06, weight: 400, italic: true, fill: "rgba(214, 232, 250, 0.9)", halo: "rgba(10, 26, 54, 0.5)" },
    continent: { max: 30, area: 0.2, room: 0, upper: true, spacing: 0.32, weight: 700, italic: false, fill: "rgba(255, 250, 238, 0.94)", halo: "rgba(16, 14, 10, 0.6)" },
  } as const;
  // The continents' names are for the map seen whole: they fade out between these scales.
  const CONTINENTS_FADE = [0.32, 0.55] as const;
  const FONT = '"Noto Sans Variable", "Noto Sans", sans-serif';

  /** Names, places and notes over the map, drawn on ``context`` for ``camera`` and ``size``. */
  function drawLabels(context: CanvasRenderingContext2D, camera: Camera, size: { width: number; height: number }, ratio: number): void {
    if (!atlas) return;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, size.width, size.height);
    if (!session.overlays.labels) return;
    const layer = session.layer;
    const look = profile(layer);
    const tribes = session.tribes;
    const placed: [number, number, number, number][] = [];
    const free = (box: [number, number, number, number]): boolean =>
      !placed.some((p) => box[0] < p[2] && box[2] > p[0] && box[1] < p[3] && box[3] > p[1]);
    const visible = (sx: number, sy: number, margin: number): boolean =>
      sx > -margin && sy > -margin && sx < size.width + margin && sy < size.height + margin;
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.lineJoin = "round";
    const spacing = (value: number): void => {
      if ("letterSpacing" in context) (context as unknown as { letterSpacing: string }).letterSpacing = `${value.toFixed(1)}px`;
    };

    // Places first, so names make way for them: cities and towns, capitals, riches.
    const marks: (() => void)[] = [];
    if (layer === "land" || layer === "countries") {
      for (const place of atlas.settlements()) {
        if (camera.scale < (place.city ? 0.28 : 0.55)) continue;
        const [sx, sy] = toScreen(camera, place.x, place.y);
        if (!visible(sx, sy, 20)) continue;
        const r = place.city ? 3.6 : 2.4;
        placed.push([sx - r - 1, sy - r - 1, sx + r + 1, sy + r + 1]);
        marks.push(() => {
          context.beginPath();
          context.arc(sx, sy, r, 0, Math.PI * 2);
          context.fillStyle = place.city ? "#fbf6ea" : "#2a2218";
          context.strokeStyle = place.city ? "#2a2218" : "rgba(251, 246, 234, 0.85)";
          context.lineWidth = place.city ? 1.6 : 1.2;
          context.fill();
          context.stroke();
        });
        if (camera.scale >= 1.1) {
          context.font = `${place.city ? 600 : 500} 11px ${FONT}`;
          spacing(0);
          const width = context.measureText(place.name).width;
          const box: [number, number, number, number] = [sx + r + 3, sy - 7, sx + r + 5 + width, sy + 7];
          if (free(box)) {
            placed.push(box);
            marks.push(() => {
              context.font = `${place.city ? 600 : 500} 11px ${FONT}`;
              context.textAlign = "left";
              context.lineWidth = 3;
              context.strokeStyle = "rgba(255, 251, 240, 0.7)";
              context.strokeText(place.name, box[0], sy);
              context.fillStyle = "rgba(30, 24, 16, 0.92)";
              context.fillText(place.name, box[0], sy);
              context.textAlign = "center";
            });
          }
        }
      }
    }
    if (layer === "countries" && camera.scale > 0.45) {
      for (const capital of atlas.capitals(tribes)) {
        const [sx, sy] = toScreen(camera, capital.x, capital.y);
        if (!visible(sx, sy, 10)) continue;
        const r = Math.min(5, 2.5 + camera.scale * 0.6);
        placed.push([sx - r, sy - r, sx + r, sy + r]);
        marks.push(() => {
          context.beginPath();
          context.moveTo(sx, sy - r);
          context.lineTo(sx + r, sy);
          context.lineTo(sx, sy + r);
          context.lineTo(sx - r, sy);
          context.closePath();
          context.fillStyle = "#fbf4e2";
          context.strokeStyle = "rgba(20, 16, 10, 0.85)";
          context.lineWidth = 1.4;
          context.fill();
          context.stroke();
        });
      }
    }
    if (layer === "resources") {
      // Riches marked: from afar gold and silver only, and never one on another.
      const raw = atlas.data.raw.material ?? [];
      const near = camera.scale >= 0.55;
      for (let c = 0; c < atlas.cells; c++) {
        const material = raw[atlas.data.material[c]] ?? "";
        const colour = PRECIOUS_MARKS[material];
        if (!colour || atlas.data.kind[c] !== LAND) continue;
        if (!near && material !== "goods_gold" && material !== "silver") continue;
        const [x, y] = atlas.centre(c);
        const [sx, sy] = toScreen(camera, x, y);
        if (!visible(sx, sy, 10)) continue;
        const r = Math.max(2.6, Math.min(6, 2 + camera.scale * 1.6));
        const box: [number, number, number, number] = [sx - r - 1, sy - r - 1, sx + r + 1, sy + r + 1];
        if (!free(box)) continue;
        placed.push(box);
        marks.push(() => {
          context.beginPath();
          context.moveTo(sx, sy - r);
          context.lineTo(sx + r * 0.8, sy);
          context.lineTo(sx, sy + r);
          context.lineTo(sx - r * 0.8, sy);
          context.closePath();
          context.fillStyle = colour;
          context.strokeStyle = "rgba(20, 16, 10, 0.9)";
          context.lineWidth = 1.2;
          context.fill();
          context.stroke();
        });
      }
    }

    // From afar, the continents the world generates, so the parts of a world of several are
    // told apart; the other names make way for them.
    const near = (camera.scale - CONTINENTS_FADE[0]) / (CONTINENTS_FADE[1] - CONTINENTS_FADE[0]);
    const strength = 1 - Math.min(1, Math.max(0, near));
    // Named only when there are several to tell apart: America alone needs no name.
    const continents = atlas.continentLabels();
    if (strength > 0 && continents.length > 1) {
      const style = NAMES.continent;
      for (const label of continents) {
        // A continent of islands is named over its sea too, so only its land's extent counts.
        const font = Math.min(style.max, Math.sqrt(label.weight) * camera.scale * style.area);
        if (font < 11) continue;
        const [x, sy] = toScreen(camera, label.x, label.y);
        if (!visible(x, sy, 200)) continue;
        const text = label.text.toLocaleUpperCase();
        context.font = `${style.weight} ${font.toFixed(1)}px ${FONT}`;
        spacing(font * style.spacing);
        const width = context.measureText(text).width;
        // A continent at the map's edge keeps its whole name in view.
        const sx = Math.min(Math.max(x, width / 2 + 8), size.width - width / 2 - 8);
        placed.push([sx - width / 2 - 6, sy - font / 2 - 3, sx + width / 2 + 6, sy + font / 2 + 3]);
        context.globalAlpha = strength;
        context.lineWidth = Math.max(3, font * 0.24);
        context.strokeStyle = style.halo;
        context.strokeText(text, sx, sy);
        context.fillStyle = style.fill;
        context.fillText(text, sx, sy);
        context.globalAlpha = 1;
      }
    }

    // Large names: regions and seas, countries, classes; largest first.
    let written = 0;
    for (const label of atlas.labelsFor(layer, look.names, tribes)) {
      const style = NAMES[label.kind];
      const size = Math.min(
        style.max,
        Math.sqrt(label.weight) * camera.scale * style.area,
        label.room * camera.scale * style.room,
      );
      if (size < (label.kind === "country" || label.kind === "tribe" ? 9 : 10)) continue;
      const [sx, pole] = toScreen(camera, label.x, label.y);
      if (!visible(sx, pole, 200)) continue;
      const text = style.upper ? label.text.toLocaleUpperCase() : label.text;
      context.font = `${style.italic ? "italic " : ""}${style.weight} ${size.toFixed(1)}px ${FONT}`;
      spacing(size * style.spacing);
      const width = context.measureText(text).width;
      // At its point, or just under or over it when a capital or a city stands there.
      const sy = [pole, pole + size * 0.95, pole - size * 0.95].find((y) =>
        free([sx - width / 2 - 4, y - size / 2 - 2, sx + width / 2 + 4, y + size / 2 + 2]),
      );
      if (sy === undefined) continue;
      placed.push([sx - width / 2 - 4, sy - size / 2 - 2, sx + width / 2 + 4, sy + size / 2 + 2]);
      context.lineWidth = Math.max(2.5, size * 0.22);
      context.strokeStyle = style.halo;
      context.strokeText(text, sx, sy);
      context.fillStyle = style.fill;
      context.fillText(text, sx, sy);
      if (++written > 260) break;
    }
    spacing(0);
    for (const mark of marks) mark();

    // Up close, what each location holds: its resource, its people, its development.
    if (look.spots) {
      const d = atlas.data;
      context.font = `500 10.5px ${FONT}`;
      for (let c = 0; c < atlas.cells; c++) {
        if (d.kind[c] !== LAND) continue;
        if (Math.sqrt(atlas.area[c]) * camera.scale < 46) continue;
        const [x, y] = atlas.centre(c);
        const [sx, sy] = toScreen(camera, x, y);
        if (!visible(sx, sy, 40)) continue;
        const text =
          look.spots === "resource"
            ? atlas.word("material", d.material[c])
            : look.spots === "population"
              ? d.population[c] > 0 ? grouped(d.population[c]) : ""
              : d.development ? developmentText(d.development[c]) : "";
        if (!text) continue;
        const width = context.measureText(text).width;
        const top = PRECIOUS_MARKS[d.raw.material?.[d.material[c]] ?? ""] && look.spots === "resource" ? 12 : 0;
        const box: [number, number, number, number] = [sx - width / 2 - 2, sy + top - 7, sx + width / 2 + 2, sy + top + 7];
        if (!free(box)) continue;
        placed.push(box);
        context.lineWidth = 3;
        context.strokeStyle = "rgba(255, 251, 240, 0.68)";
        context.strokeText(text, sx, sy + top);
        context.fillStyle = "rgba(26, 20, 12, 0.9)";
        context.fillText(text, sx, sy + top);
      }
    }
  }

  /** The marks of the world being edited, over the map: filled once applied, ringed until then. */
  function drawPins(context: CanvasRenderingContext2D, camera: Camera, size: { width: number; height: number }): void {
    const shown = pins;
    if (!atlas || !shown) return;
    const index = placeIndex(atlas);
    const waiting = new Set(shown.pending?.marks ?? []);
    const materials = app.info?.materials ?? [];
    const r = Math.max(4, Math.min(8, 3 + camera.scale * 1.8));
    context.lineJoin = "round";
    for (const [key, material] of Object.entries(shown.marks)) {
      const at = index.get(key);
      if (!at) continue;
      const [x, y] = atlas.centre(at.cell);
      const [sx, sy] = toScreen(camera, x, y);
      if (sx < -10 || sy < -10 || sx > size.width + 10 || sy > size.height + 10) continue;
      const colour = pinColour(materials, material);
      context.beginPath();
      context.arc(sx, sy, r, 0, Math.PI * 2);
      if (waiting.has(key)) {
        context.fillStyle = "rgba(255, 251, 240, 0.78)";
        context.fill();
        context.lineWidth = 3;
        context.strokeStyle = colour;
      } else {
        context.fillStyle = colour;
        context.fill();
        context.lineWidth = 1.4;
        context.strokeStyle = "rgba(20, 16, 10, 0.9)";
      }
      context.stroke();
    }
  }

  // -- the minimap -------------------------------------------------------------------------------

  const MINI = 196;
  let miniImage: HTMLCanvasElement | null = null;

  function paintMinimap(): void {
    if (!atlas) return;
    const found = atlas;
    const w = MINI;
    const h = Math.max(1, Math.round(MINI * (found.height / found.width)));
    miniImage = document.createElement("canvas");
    miniImage.width = w;
    miniImage.height = h;
    miniImage.getContext("2d")?.putImageData(paintBox(found, found.lens(session.layer, session.tribes, t("map.tribes")), w, h), 0, 0);
  }

  function drawMinimapView(): void {
    if (!minimap || !miniImage || !atlas) return;
    const dpr = window.devicePixelRatio || 1;
    const w = miniImage.width;
    const h = miniImage.height;
    if (minimap.width !== w * dpr) {
      minimap.width = w * dpr;
      minimap.height = h * dpr;
    }
    const context = minimap.getContext("2d");
    if (!context) return;
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.clearRect(0, 0, w, h);
    context.drawImage(miniImage, 0, 0);
    const k = w / atlas.width;
    const x = cam.x * k;
    const y = cam.y * k;
    const vw = (view.width / cam.scale) * k;
    const vh = (view.height / cam.scale) * k;
    context.fillStyle = "rgba(0,0,0,0.35)";
    context.fillRect(0, 0, w, h);
    context.save();
    context.beginPath();
    context.rect(x, y, vw, vh);
    context.clip();
    context.drawImage(miniImage, 0, 0);
    context.restore();
    context.strokeStyle = `rgb(${theme.accent.join(",")})`;
    context.lineWidth = 1.5;
    context.strokeRect(x + 0.5, y + 0.5, vw - 1, vh - 1);
  }

  function miniPointer(event: PointerEvent): void {
    if (!atlas || !minimap || !miniImage) return;
    if (event.type === "pointermove" && event.buttons !== 1) return;
    const rect = minimap.getBoundingClientRect();
    const ax = ((event.clientX - rect.left) / rect.width) * atlas.width;
    const ay = ((event.clientY - rect.top) / rect.height) * atlas.height;
    setCamera({
      scale: cam.scale,
      x: ax - view.width / 2 / cam.scale,
      y: ay - view.height / 2 / cam.scale,
    });
  }

  // -- the camera --------------------------------------------------------------------------------

  function setCamera(next: Camera): void {
    if (!atlas) return;
    cam = clamp(next, view, atlas.width, atlas.height);
    camera = cam;
    request();
  }

  function animateTo(target: Camera, duration = 420): void {
    cancelAnimationFrame(animation);
    const start = cam;
    const began = performance.now();
    const step = (now: number): void => {
      const share = Math.min(1, (now - began) / duration);
      setCamera(between(start, target, share, view));
      if (share < 1) animation = requestAnimationFrame(step);
    };
    animation = requestAnimationFrame(step);
  }

  function fitAll(): void {
    if (atlas) animateTo(fit(view, atlas.width, atlas.height));
  }

  function zoomBy(factor: number): void {
    const target = zoomAt(cam, factor, view.width / 2, view.height / 2);
    animateTo(target, 220);
  }

  function zoomToCells(cells: Iterable<number>): void {
    if (!atlas) return;
    const box = atlas.bounds(cells);
    if (box) animateTo(fit(view, atlas.width, atlas.height, box, 80, 8));
  }

  // Another viewer moved the shared camera (compare mode).
  $effect(() => {
    const shared = camera;
    if (shared && atlas && (shared.x !== cam.x || shared.y !== cam.y || shared.scale !== cam.scale)) {
      untrack(() => {
        cam = shared;
        request();
      });
    }
  });

  // -- pointer -----------------------------------------------------------------------------------

  function local(event: MouseEvent): [number, number] {
    const rect = host.getBoundingClientRect();
    return [event.clientX - rect.left, event.clientY - rect.top];
  }

  function wheel(event: WheelEvent): void {
    event.preventDefault();
    cancelAnimationFrame(animation);
    const [sx, sy] = local(event);
    const delta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaY;
    setCamera(zoomAt(cam, Math.exp(-delta * 0.0018), sx, sy));
  }

  /** The key of the location under a screen point if it is ordinary land, else null. */
  function landAt(sx: number, sy: number): string | null {
    if (!atlas) return null;
    const [ax, ay] = toAtlas(cam, sx, sy);
    const key = landKeys(atlas, [atlas.cellAt(ax, ay)])[0] ?? null;
    return key && !locked.has(key) ? key : null;
  }

  function down(event: PointerEvent): void {
    // With a brush the left button paints and the right or middle one moves the map.
    const paint = painting && event.button === 0;
    if (event.button !== 0 && !(painting && (event.button === 1 || event.button === 2))) return;
    host.setPointerCapture(event.pointerId);
    cancelAnimationFrame(animation);
    if (paint && edits) {
      const [sx, sy] = local(event);
      const key = landAt(sx, sy);
      stroke = { keys: new Set(), mode: key ? strokeMode(edits.marks, key, session.brush) : "paint", x: sx, y: sy };
      if (key) stroke.keys.add(key);
      session.preview = stroke.keys.size ? paintedCells(stroke.keys) : null;
      return;
    }
    drag = { x: event.clientX, y: event.clientY, cam, moved: false };
  }

  /** The cells to light while a stroke is under way. */
  function paintedCells(keys: Set<string>): Set<number> {
    const index = atlas ? placeIndex(atlas) : null;
    const cells = new Set<number>();
    for (const key of keys) {
      const at = index?.get(key);
      if (at) cells.add(at.cell);
    }
    return cells;
  }

  /** Cross the locations between the last point of the stroke and this one, so a fast drag leaves no gaps. */
  function extend(sx: number, sy: number): void {
    if (!stroke) return;
    const steps = Math.max(1, Math.ceil(Math.hypot(sx - stroke.x, sy - stroke.y) / 3));
    for (let step = 1; step <= steps; step++) {
      const key = landAt(stroke.x + ((sx - stroke.x) * step) / steps, stroke.y + ((sy - stroke.y) * step) / steps);
      if (key) stroke.keys.add(key);
    }
    stroke.x = sx;
    stroke.y = sy;
    session.preview = paintedCells(stroke.keys);
  }

  function finishStroke(): void {
    const done = stroke;
    stroke = null;
    session.preview = null;
    if (!done?.keys.size) return;
    void app.act("mark_locations", { keys: [...done.keys], material: done.mode === "paint" ? session.brush : null });
  }

  function move(event: PointerEvent): void {
    const [sx, sy] = local(event);
    pointer = { x: sx, y: sy };
    if (stroke) {
      extend(sx, sy);
      return;
    }
    if (drag) {
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
      if (drag.moved) {
        setCamera({ ...drag.cam, x: drag.cam.x - dx / cam.scale, y: drag.cam.y - dy / cam.scale });
        return;
      }
    }
    if (!atlas) return;
    const [ax, ay] = toAtlas(cam, sx, sy);
    const cell = atlas.cellAt(ax, ay);
    if (cell !== hover) hover = cell;
  }

  function up(event: PointerEvent): void {
    if (stroke) {
      finishStroke();
      return;
    }
    if (drag && !drag.moved && atlas && !painting) {
      const [sx, sy] = local(event);
      const [ax, ay] = toAtlas(cam, sx, sy);
      const cell = atlas.cellAt(ax, ay);
      session.pinned = cell === session.pinned ? -1 : cell;
    }
    drag = null;
  }

  function leave(): void {
    if (!drag) hover = -1;
  }

  function dblclick(event: MouseEvent): void {
    const [sx, sy] = local(event);
    animateTo(zoomAt(cam, 2.4, sx, sy), 300);
  }

  // -- what is lit -------------------------------------------------------------------------------

  $effect(() => {
    const shown = session.preview ?? session.match?.cells ?? null;
    const h = hover;
    const p = session.pinned;
    if (renderer && atlas) {
      renderer.setFlags(h, p, shown);
      request();
    }
  });

  $effect(() => {
    const current = session.layer;
    const tribes = session.tribes;
    if (renderer && atlas) {
      untrack(() => {
        renderer?.setLens(current, tribes, t("map.tribes"));
        paintMinimap();
        request();
      });
    }
  });

  // A mark painted or taken back, or another set of pins: draw again.
  $effect(() => {
    void $state.snapshot(pins?.marks);
    void $state.snapshot(pins?.pending);
    request();
  });

  $effect(() => {
    $state.snapshot(session.overlays);
    void session.tribes;
    untrack(() => session.remember());
    request();
  });

  const isolate = (label: string, cells: number[], colour?: string, zoom = false): void =>
    session.isolate(label, cells, colour, zoom);

  function highlightOf(kind: "country" | "culture" | "religion" | "material" | "area"): void {
    if (!atlas || !facts) return;
    const d = atlas.data;
    const c = facts.cell;
    if (kind === "country" && facts.country) {
      isolate(facts.country.name, atlas.cellsWhere("owner", d.owner[c]), facts.country.color, true);
    } else if (kind === "culture") {
      isolate(facts.culture, atlas.cellsWhere("culture", d.culture[c]), undefined, true);
    } else if (kind === "religion") {
      isolate(facts.religion, atlas.cellsWhere("religion", d.religion[c]), undefined, true);
    } else if (kind === "material") {
      isolate(facts.material, atlas.cellsWhere("material", d.material[c]));
    } else if (kind === "area") {
      const cells: number[] = [];
      for (let k = 0; k < atlas.cells; k++) if (d.area[k] === facts.area && d.kind[k] === 0) cells.push(k);
      isolate(facts.area, cells, undefined, true);
    }
  }

  // -- pictures ----------------------------------------------------------------------------------

  /** The whole New World in this lens, one pixel per atlas pixel, with what is drawn over it:
   *  the picture saved is the map as it is shown. */
  function picture(): string {
    if (!renderer || !atlas) return "";
    const width = atlas.width;
    const height = atlas.height;
    const target = renderer.canvas;
    const kept = [target.width, target.height];
    const whole: Camera = { x: 0, y: 0, scale: 1 };
    target.width = width;
    target.height = height;
    renderer.draw(whole, session.overlays, theme, 1);
    const out = document.createElement("canvas");
    out.width = width;
    out.height = height;
    const context = out.getContext("2d");
    if (context) {
      context.drawImage(target, 0, 0);
      const names = document.createElement("canvas");
      names.width = width;
      names.height = height;
      const pen = names.getContext("2d");
      if (pen) {
        drawLabels(pen, whole, { width, height }, 1);
        context.drawImage(names, 0, 0);
      }
    }
    [target.width, target.height] = kept;
    draw();
    return context ? out.toDataURL("image/png") : "";
  }

  async function savePicture(): Promise<void> {
    const name = `${(atlas?.data.name ?? "world").replace(/\s+/g, "-")}-${session.layer}.png`;
    const path = await saveFile(t("save_picture"), name, [{ name: "PNG", extensions: ["png"] }]);
    if (!path) return;
    const data = picture();
    if (data) await app.report("save_png", { path, data }, t("picture_saved", { path }));
  }

  async function copyView(): Promise<void> {
    if (!renderer) return;
    renderer.draw(cam, session.overlays, theme);
    const out = document.createElement("canvas");
    out.width = renderer.canvas.width;
    out.height = renderer.canvas.height;
    const context = out.getContext("2d");
    if (!context) return;
    context.drawImage(renderer.canvas, 0, 0);
    context.drawImage(labelCanvas, 0, 0);
    try {
      await copyImage(out.toDataURL("image/png"));
      app.toast("success", t("map.copied"));
    } catch (error) {
      app.toast("warning", String(error));
    }
  }

  // -- keys --------------------------------------------------------------------------------------

  function key(event: KeyboardEvent): void {
    const target = event.target as HTMLElement | null;
    if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) return;
    if (!host?.isConnected || compact) return;
    const layers = app.info?.layers ?? [];
    if (/^[0-9]$/.test(event.key) && !event.ctrlKey && !event.metaKey) {
      const index = event.key === "0" ? 9 : Number(event.key) - 1;
      if (layers[index]) session.layer = layers[index];
    } else if (event.key === "+" || event.key === "=") zoomBy(1.6);
    else if (event.key === "-") zoomBy(1 / 1.6);
    else if (event.key.toLowerCase() === "f" && !event.ctrlKey) fitAll();
    else if (event.key.toLowerCase() === "l" && !event.ctrlKey) session.overlays.labels = !session.overlays.labels;
    else if (event.key.toLowerCase() === "b" && !event.ctrlKey && !event.metaKey) session.overlays.political = !session.overlays.political;
    else if (event.key === "Escape" && (painting || session.pinned >= 0 || session.match)) {
      if (painting) session.brush = "";
      else if (session.pinned >= 0) session.pinned = -1;
      else session.match = null;
    } else return;
    event.preventDefault();
  }

  onMount(() => {
    if (!compact) session.zoomTo = zoomToCells;
    observer = new ResizeObserver(() => resize());
    observer.observe(host);
    window.addEventListener("keydown", key);
    const scheme = matchMedia("(prefers-color-scheme: light)");
    const retheme = (): void => {
      readTheme();
      request();
    };
    scheme.addEventListener("change", retheme);
    const themeWatch = new MutationObserver(retheme);
    themeWatch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => {
      scheme.removeEventListener("change", retheme);
      themeWatch.disconnect();
    };
  });

  onDestroy(() => {
    if (!compact) session.zoomTo = () => {};
    session.atlas = null;
    session.preview = null;
    observer?.disconnect();
    window.removeEventListener("keydown", key);
    cancelAnimationFrame(frame);
    cancelAnimationFrame(animation);
    renderer?.dispose();
  });

  const tooltipStyle = $derived.by(() => {
    const flipX = pointer.x > view.width - 300;
    const flipY = pointer.y > view.height - 220;
    const x = flipX ? pointer.x - 16 : pointer.x + 18;
    const y = flipY ? pointer.y - 16 : pointer.y + 18;
    return `left:${x}px;top:${y}px;transform:translate(${flipX ? "-100%" : "0"},${flipY ? "-100%" : "0"})`;
  });

</script>

<div class="viewer" class:compact data-renderer={rendererKind}>
  {#if !compact}
    <div class="pane-head toolbar">
      {@render head?.()}
      <span class="spacer"></span>
      {#if lensPicker}
        <select class="input lens" bind:value={session.layer} aria-label={t("shortcut.lenses")} title={t("shortcut.lenses")}>
          {#each app.info?.layers ?? [] as name, index (name)}
            <option value={name}>{index === 9 ? 0 : index + 1} · {t(`layer.${name}`)}</option>
          {/each}
        </select>
        <span class="tsep"></span>
      {/if}
      <div class="group">
        <button class="btn icon small ghost" class:active={session.overlays.political} title={`${t("map.political")} (B)`} aria-pressed={session.overlays.political} onclick={() => (session.overlays.political = !session.overlays.political)}>
          <Icon name="borders" />
        </button>
        <button class="btn icon small ghost" class:active={session.overlays.labels} title={`${t("map.labels")} (L)`} aria-pressed={session.overlays.labels} onclick={() => (session.overlays.labels = !session.overlays.labels)}>
          <Icon name="labels" />
        </button>
        <button class="btn icon small ghost" class:active={session.overlays.locations} title={t("map.locations")} aria-pressed={session.overlays.locations} onclick={() => (session.overlays.locations = !session.overlays.locations)}>
          <Icon name="grid" />
        </button>
      </div>
      <span class="tsep"></span>
      <div class="group export">
        <button class="btn icon small ghost" title={t("map.copy_view")} aria-label={t("map.copy_view")} onclick={copyView}><Icon name="image" /></button>
        <button class="btn icon small ghost" title={t("save_picture_tip")} aria-label={t("save_picture")} onclick={savePicture}><Icon name="download" /></button>
        {#if onCompare}
          <button class="btn icon small ghost" title={t("compare_title")} aria-label={t("compare_title")} onclick={onCompare}><Icon name="compare" /></button>
        {/if}
      </div>
      <span class="tsep export"></span>
      <div class="group zoom">
        <button class="btn icon small ghost" title={`${t("map.zoom_out")} (−)`} aria-label={t("map.zoom_out")} onclick={() => zoomBy(1 / 1.6)}><Icon name="zoomOut" /></button>
        <span class="num zoom-value" title={t("zoom_hint")}>{zoomPercent}%</span>
        <button class="btn icon small ghost" title={`${t("map.zoom_in")} (+)`} aria-label={t("map.zoom_in")} onclick={() => zoomBy(1.6)}><Icon name="zoomIn" /></button>
        <button class="btn icon small ghost" title={`${t("map.fit")} (F)`} aria-label={t("map.fit")} onclick={fitAll}><Icon name="fit" /></button>
      </div>
      <span class="tsep"></span>
      <button class="btn icon small ghost" class:active={app.focus} title={t("map.focus")} aria-label={t("map.focus")} aria-pressed={app.focus} onclick={() => (app.focus = !app.focus)}>
        <Icon name={app.focus ? "shrink" : "expand"} />
      </button>
    </div>
  {/if}

  <div class="stage">
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class="canvas-host"
      class:dragging={drag?.moved}
      class:painting
      bind:this={host}
      oncontextmenu={(event) => painting && event.preventDefault()}
      onwheel={wheel}
      onpointerdown={down}
      onpointermove={move}
      onpointerup={up}
      onpointerleave={leave}
      ondblclick={dblclick}
    >
      <canvas bind:this={canvas} class="layer"></canvas>
      <canvas bind:this={labelCanvas} class="layer labels"></canvas>
    </div>

    {#if loading}
      <div class="veil"><div class="spinner"></div><span>{t("map.loading")}</span></div>
    {:else if failed}
      <div class="veil"><span>{t("no_atlas")}</span></div>
    {/if}

    {#if !compact && atlas}
      {#if session.match}
        <div class="chip" style:--swatch={session.match.colour ?? "var(--accent)"}>
          <span class="swatch"></span>
          <span>{t("map.showing", { name: session.match.label })}</span>
          <span class="faint num">{grouped(session.match.cells.size)}</span>
          <button class="btn icon small ghost" aria-label={t("map.clear")} title={`${t("map.clear")} (Esc)`} onclick={() => (session.match = null)}>
            <Icon name="x" />
          </button>
        </div>
      {/if}

      {#if session.pinned >= 0 && facts}
        <section class="card" class:wide={cardTabs.length > 1}>
          <header>
            <div aria-live="polite">
              <span class="eyebrow">{t(`kind.${facts.kind}`)}</span>
              <h2>{facts.name}</h2>
              {#if facts.area}<p class="faint">{facts.area}{facts.region ? ` · ${facts.region}` : ""}</p>{/if}
              {#if facts.rule}<p class="faint" title={t("card.rule_tip", { region: facts.rule })}>{t("card.rule", { region: facts.rule })}</p>{/if}
            </div>
            <button class="btn icon small ghost" aria-label={t("close")} title={`${t("close")} (Esc)`} onclick={() => (session.pinned = -1)}><Icon name="x" /></button>
          </header>
          {#if cardTabs.length > 1}
            <div class="card-tabs">
              <Tabs options={cardTabs} value={shownTab} label={t("history.title")} onchange={(value) => (cardTab = value)} />
            </div>
          {/if}
          <div class="card-body" class:tabbed={cardTabs.length > 1} role={cardTabs.length > 1 ? "tabpanel" : undefined}>
            {#if shownTab === "place"}
              {#if facts.kind === "land"}
                <dl>
                  <dt>{t("fact.country")}</dt>
                  <dd>
                    {#if facts.country}
                      <button class="link" onclick={() => highlightOf("country")}>
                        <span class="swatch" style:background={facts.country.color}></span>{facts.country.name}
                        <span class="faint mono">{facts.country.tag}</span>
                      </button>
                    {:else}<span class="faint">{t("no_country")}</span>{/if}
                  </dd>
                  {#if facts.culture}
                    <dt>{t("fact.culture")}</dt><dd><button class="link" onclick={() => highlightOf("culture")}>{facts.culture}</button></dd>
                    <dt>{t("fact.religion")}</dt><dd><button class="link" onclick={() => highlightOf("religion")}>{facts.religion}</button></dd>
                  {/if}
                  <dt>{t("fact.material")}</dt>
                  <dd><button class="link" onclick={() => highlightOf("material")}>{facts.material}{facts.precious ? " ✦" : ""}</button></dd>
                  <dt>{t("fact.terrain")}</dt>
                  <dd>{[facts.topography, facts.vegetation, facts.climate].filter(Boolean).join(" · ")}</dd>
                  {#if facts.population}
                    <dt>{t("fact.population")}</dt><dd class="num">{grouped(facts.population)}</dd>
                  {/if}
                  {#if facts.development !== null}
                    <dt>{t("fact.development")}</dt><dd class="num">{developmentText(facts.development)}</dd>
                  {/if}
                  {#if facts.area}
                    <dt>{t("fact.area")}</dt><dd><button class="link" onclick={() => highlightOf("area")}>{facts.area}</button></dd>
                  {/if}
                </dl>
                {#if regional && hasRegional}
                  <div class="region">
                    <h3 class="hx-h">{t("history.region")}</h3>
                    <Region region={regional} names={atlas.data.names} onplace={goTo} />
                  </div>
                {/if}
              {/if}
            {:else if shownTab === "society" && dossier && facts.country}
              <Society {dossier} country={facts.country} names={atlas.data.names} onplace={goTo} />
            {:else if shownTab === "chronicle" && dossier}
              <Chronicle
                entries={dossier.chronicle}
                story={dossier.story ?? []}
                title={dossier.story_title ?? ""}
                names={atlas.data.names}
                onplace={goTo}
              />
            {:else if shownTab === "relations" && dossier}
              <Relations {dossier} swatch={(tag) => swatches.get(tag)} onplace={goTo} />
            {/if}
          </div>
        </section>
      {/if}

      {#if hoverFacts && hover !== session.pinned && !drag?.moved}
        <div class="tooltip" style={tooltipStyle}>
          <strong>{hoverFacts.name}</strong>
          <span class="faint">{t(`kind.${hoverFacts.kind}`)}</span>
          {#if hoverFacts.kind === "land"}
            <div class="tip-row">
              <span class="faint">{t("fact.country")}:</span>
              {#if hoverFacts.country}<span class="swatch" style:background={hoverFacts.country.color}></span>{hoverFacts.country.name}{:else}<span class="faint">{t("no_country")}</span>{/if}
            </div>
            {#if hoverFacts.culture}<div class="tip-row dim">{hoverFacts.culture} · {hoverFacts.religion}</div>{/if}
            <div class="tip-row dim">{hoverFacts.material}{hoverFacts.precious ? " ✦" : ""} · {hoverFacts.topography}</div>
            {#if hoverFacts.population}<div class="tip-row dim num">{t("fact.population")}: {grouped(hoverFacts.population)}</div>{/if}
          {/if}
        </div>
      {/if}

      <div class="minimap">
        <canvas bind:this={minimap} onpointerdown={miniPointer} onpointermove={miniPointer} aria-label={t("map.minimap")} title={t("map.minimap")}></canvas>
      </div>
    {/if}
  </div>
</div>

<style>
  .viewer {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
  .toolbar {
    gap: 2px;
    overflow: hidden;
    container-type: inline-size;
  }
  .group {
    flex: none;
    display: flex;
    align-items: center;
    gap: 1px;
  }
  .toolbar .active {
    background: var(--accent-soft);
    color: var(--text);
  }
  .lens {
    flex: 0 1 auto;
    width: auto;
    min-width: 0;
    height: 22px;
    font-size: 12px;
  }
  .zoom-value {
    min-width: 38px;
    text-align: center;
    color: var(--text-2);
    font-size: 11.5px;
  }
  .stage {
    position: relative;
    flex: 1;
    min-height: 0;
    overflow: hidden;
    background: var(--map-bg);
    container-type: size;
  }
  .canvas-host {
    position: absolute;
    inset: 0;
    cursor: crosshair;
    touch-action: none;
  }
  .canvas-host.dragging {
    cursor: grabbing;
  }
  .layer {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .labels {
    pointer-events: none;
  }
  .veil {
    position: absolute;
    inset: 0;
    display: grid;
    place-content: center;
    justify-items: center;
    gap: 8px;
    color: var(--text-2);
    text-align: center;
    padding: 24px;
  }
  .chip,
  .card,
  .tooltip,
  .minimap {
    background: var(--panel);
    border: 1px solid var(--line-2);
    border-radius: var(--radius);
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
  }
  .chip {
    position: absolute;
    top: 8px;
    left: 8px;
    z-index: 2;
    display: flex;
    align-items: center;
    gap: 6px;
    height: 26px;
    max-width: calc(100% - 16px - 400px);
    min-width: 0;
    padding: 0 2px 0 8px;
    font-size: 12.5px;
  }
  .chip > span:nth-child(2) {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .chip .swatch {
    background: var(--swatch);
  }
  .swatch {
    flex: none;
    width: 10px;
    height: 10px;
    border-radius: 1px;
    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.3);
  }
  .card {
    --card-width: 320px;
    position: absolute;
    top: 8px;
    right: 8px;
    display: flex;
    flex-direction: column;
    width: min(var(--card-width), calc(100% - 16px));
    max-height: calc(100% - 16px);
    overflow: hidden;
    z-index: 3;
  }
  .card.wide {
    --card-width: 384px;
  }
  .card-tabs {
    flex: none;
    display: flex;
    height: 30px;
    padding-left: 10px;
    border-bottom: 1px solid var(--line-2);
  }
  .card-body {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 0 10px 10px;
    user-select: text;
    -webkit-user-select: text;
  }
  .card-body.tabbed {
    padding-top: 12px;
  }
  .region {
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
  }
  .card header {
    flex: none;
    display: flex;
    justify-content: space-between;
    gap: 8px;
    padding: 8px 10px 6px;
  }
  .card h2 {
    font-size: 13px;
  }
  .card header p {
    font-size: 12px;
  }
  .eyebrow {
    font-size: 11px;
    color: var(--text-3);
  }
  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 3px 10px;
    margin: 0;
    font-size: 12px;
  }
  dt {
    color: var(--text-3);
  }
  dd {
    margin: 0;
    min-width: 0;
  }
  .link {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 0;
    border: 0;
    background: transparent;
    color: var(--accent-text);
    font: inherit;
    text-align: left;
  }
  .link:hover {
    text-decoration: underline;
  }
  .tooltip {
    position: absolute;
    z-index: 4;
    pointer-events: none;
    display: grid;
    gap: 2px;
    max-width: 260px;
    padding: 6px 8px;
    box-shadow: var(--shadow);
    font-size: 12px;
  }
  .tooltip strong {
    font-size: 12.5px;
    font-weight: 600;
  }
  .tip-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .minimap {
    position: absolute;
    left: 8px;
    bottom: 8px;
    padding: 2px;
    z-index: 2;
    line-height: 0;
  }
  .minimap canvas {
    width: 144px;
  }
  @container (max-width: 560px) {
    .toolbar :global(.pane-title),
    .toolbar :global(.pane-sub) {
      display: none;
    }
  }
  @container (max-width: 400px) {
    .export,
    .zoom-value {
      display: none;
    }
  }
  @container (max-width: 560px) {
    .minimap {
      display: none;
    }
    .chip {
      max-width: calc(100% - 16px);
    }
  }
</style>
