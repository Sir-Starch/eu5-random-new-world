// How the continent sketches share the middle of the window: as many columns as give the largest
// pictures that still fit the width and the height, instead of a fixed minimum width that left
// most of a tall pane empty.

/** What a card holds besides its picture, in px: padding, caption, gaps and the queue button. */
export const CARD_EXTRA = 68;
/** The gap between cards, and the room round the grid. */
export const GAP = 8;
export const PAD = 12;
/** A picture is twice as wide as it is tall. */
export const ASPECT = 2;
/** The smallest card worth laying out; a narrower pane scrolls instead. */
export const MIN_CARD = 160;
/** The largest: a lone sketch does not need the whole width of a wide pane. */
export const MAX_CARD = 600;

export interface SketchGrid {
  columns: number;
  /** The width of one card, in px (its picture is that minus the card's own padding). */
  card: number;
}

/**
 * The column count for `count` cards in a pane of `width` by `height` px (what is left of the
 * pane once the hint and the room kept for the queue are taken off), and the card width that
 * follows. The largest card wins; of equal ones the fewer columns (but for the largest size
 * the card is capped at, which wants the fewest rows).
 */
export function sketchGrid(count: number, width: number, height: number): SketchGrid {
  const cards = Math.max(1, count);
  let best: SketchGrid | null = null;
  for (let columns = 1; columns <= cards; columns++) {
    const rows = Math.ceil(cards / columns);
    const byWidth = (width - 2 * PAD - (columns - 1) * GAP) / columns;
    const byHeight = ASPECT * ((height - 2 * PAD - (rows - 1) * GAP) / rows - CARD_EXTRA) + 10;
    const card = Math.min(MAX_CARD, Math.floor(Math.min(byWidth, byHeight)));
    // Of layouts at the largest size the one with the most columns, which has the fewest rows.
    if (best === null || card > best.card || (card === MAX_CARD && best.card === MAX_CARD)) best = { columns, card };
  }
  if (best !== null && best.card >= MIN_CARD) return best;
  // A pane too small for any layout keeps the smallest card, as many to a row as the width
  // holds, and scrolls.
  const across = Math.floor((width - 2 * PAD + GAP) / (MIN_CARD + GAP));
  return { columns: Math.min(cards, Math.max(1, across)), card: MIN_CARD };
}
