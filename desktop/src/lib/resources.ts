// The resource sliders of a continent, put in the families the bridge names (``Static
// .resource_families``): what the Resources group of the Advanced tab shows, and its filter.

import type { ControlInfo, ValueState } from "./types";

export interface FamilyBlock {
  family: string;
  /** The sliders of resources this continent has in the base game. */
  native: ControlInfo[];
  /** The sliders of resources it does not have; they start at zero and fold away. */
  extra: ControlInfo[];
  /** How many sliders of the family differ from the world type's. */
  changed: number;
  /** How many of the extra sliders are above zero (they keep their block open). */
  active: number;
}

/**
 * The sliders of ``members`` by family, in the order of ``families``. A query keeps the sliders
 * whose name contains it (ignoring case), and families without one are left out; a slider without
 * a value (the world type does not offer it) is left out as well.
 */
export function familyBlocks(
  members: readonly ControlInfo[],
  values: Record<string, ValueState>,
  families: readonly string[],
  label: (control: ControlInfo) => string,
  query = "",
): FamilyBlock[] {
  const needle = query.trim().toLocaleLowerCase();
  const kept = members.filter(
    (control) => values[control.key] && (!needle || label(control).toLocaleLowerCase().includes(needle)),
  );
  const blocks: FamilyBlock[] = [];
  for (const family of families) {
    const own = kept.filter((control) => control.family === family);
    if (!own.length) continue;
    const extra = own.filter((control) => control.extra);
    blocks.push({
      family,
      native: own.filter((control) => !control.extra),
      extra,
      changed: own.filter((control) => values[control.key]?.changed).length,
      active: extra.filter((control) => (values[control.key]?.shown ?? 0) > 0).length,
    });
  }
  return blocks;
}
