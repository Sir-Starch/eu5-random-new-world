<script lang="ts">
  // A small picture of where a layer lies on the sheet and what is on it.
  import { layerThumbRgba } from "../lib/landPictures";
  import type { Layer } from "../lib/layers";

  let { layer, stamp, sheetWidth, sheetHeight }: { layer: Layer; stamp: string; sheetWidth: number; sheetHeight: number } = $props();

  const WIDTH = 44;
  const height = $derived(Math.max(1, Math.round((WIDTH * sheetHeight) / sheetWidth)));
  let canvas = $state<HTMLCanvasElement | null>(null);

  // `stamp` changes with the layer's picture and place.
  $effect(() => {
    void stamp;
    const context = canvas?.getContext("2d");
    if (!context) return;
    context.putImageData(new ImageData(layerThumbRgba(layer, sheetWidth, sheetHeight, WIDTH, height), WIDTH, height), 0, 0);
  });
</script>

<canvas bind:this={canvas} width={WIDTH} {height} aria-hidden="true"></canvas>

<style>
  canvas {
    flex: none;
    display: block;
    width: 44px;
    border-radius: 2px;
    border: 1px solid var(--line-2);
    image-rendering: pixelated;
  }
</style>
