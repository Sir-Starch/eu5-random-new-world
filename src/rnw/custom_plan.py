"""The player's names and marks laid on a planned world (``rnw.customs``).

The identities of a world (``eu5_newworld.Plan``) know every place by its key. Three things are
done with them here, each once and from the plan alone, so that the several calls that name
places (the whole world's, and one for each continent's history) agree:

* ``eligible`` says which places of each kind a name list can serve and a rename can reach;
* ``pooled_names`` gives each place of a kind at most one name of the player's list: the places and
  the names are both put in an order that depends only on the peoples' seed and on the keys, and
  met in that order, so a new peoples roll deals the list out afresh and no name is dealt twice;
* ``marked_materials`` writes the raw materials a location is marked with into the cells' biomes.

Nothing here repairs a result: a mark or a rename of a place the world does not have, or a mark
on a place that is no ordinary land, is refused in words, as a validator refuses a broken world.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from rnw.customs import CustomError, Customs
from rnw.model import CellClass
from rnw.rng import derive_seed

if TYPE_CHECKING:
    from rnw.eu5_biomes import CellBiomes
    from rnw.eu5_newworld import Plan

_LAND = (CellClass.LAND, CellClass.WASTELAND)


def eligible(plan: Plan) -> dict[str, list[str]]:
    """The keys of the places of each kind that carry a name of the peoples, in the plan's order.

    Locations are the land and wasteland cells; a province is a land province, an area or a region
    one the world names itself (``Plan.display_overrides``) rather than keeps from the game.
    """
    found: dict[str, dict[str, None]] = {
        kind: {} for kind in ("locations", "provinces", "areas", "regions")
    }
    for cell in plan.cells:
        if cell.kind not in _LAND:
            continue
        found["locations"][cell.key] = None
        if cell.province in plan.province_names:
            found["provinces"][cell.province] = None
        if cell.area in plan.display_overrides:
            found["areas"][cell.area] = None
        if cell.region in plan.display_overrides:
            found["regions"][cell.region] = None
    return {kind: list(keys) for kind, keys in found.items()}


def pooled_names(plan: Plan) -> dict[str, str]:
    """The names of the player's lists, dealt to places by key; a place without one is not here."""
    lists = plan.customs.names
    if not lists:
        return {}
    places = eligible(plan)
    dealt: dict[str, str] = {}
    for kind, names in lists.lists:
        keys = sorted(
            places[kind], key=lambda key: derive_seed(plan.custom_seed, "place", kind, key)
        )
        order = sorted(names, key=lambda name: derive_seed(plan.custom_seed, "name", kind, name))
        dealt.update(zip(keys, order, strict=False))
    return dealt


def words_to_keep_free(plan: Plan) -> list[str]:
    """Every word the player wrote, so that a name the generator invents never repeats one."""
    words = [name for _, names in plan.customs.names.lists for name in names]
    words.extend(name for _, name in plan.customs.edits.names)
    return words


def check(plan: Plan, customs: Customs) -> None:
    """Refuse marks and renames of places this planned world does not have.

    A mark needs a location of ordinary land; a rename a location, province, area or region the
    peoples name. The error says which keys, so the edits of another land are told at once.
    """
    places = eligible(plan)
    land = {cell.key for cell in plan.cells if cell.kind is CellClass.LAND}
    named = {key for keys in places.values() for key in keys}
    wrong = sorted(key for key, _ in customs.edits.materials if key not in land)
    if wrong:
        message = (
            f"The edits mark {len(wrong)} place(s) that are no location of ordinary land in this "
            f"world, such as {wrong[0]}; they belong to another land"
        )
        raise CustomError(message)
    unknown = sorted(key for key, _ in customs.edits.names if key not in named)
    if unknown:
        message = (
            f"The edits rename {len(unknown)} place(s) this world does not have, such as "
            f"{unknown[0]}; they belong to another land"
        )
        raise CustomError(message)


def marked_materials(plan: Plan, biomes: CellBiomes) -> CellBiomes:
    """The biomes with the raw material of each marked location, drawn for every other as before."""
    marks = dict(plan.customs.edits.materials)
    if not marks:
        return biomes
    materials = list(biomes.raw_material)
    for index, cell in enumerate(plan.cells):
        if (material := marks.get(cell.key)) is not None and cell.kind is CellClass.LAND:
            materials[index] = material
    return replace(biomes, raw_material=tuple(materials))
