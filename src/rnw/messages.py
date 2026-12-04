"""Messages the player reads when something cannot be done, in English and by key.

An error that the generator's window shows is raised with ``say(key, **values)``: a message that
prints as English, as the command line and the log show it, and keeps its key and values so that
the window can write it in its own language (``rnw.gui.text.explain``; the ``window`` catalogs
hold ``error.<key>``). Technical details that only a bug report needs stay English.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, override

MESSAGES: Final[dict[str, str]] = {
    # world codes
    "code.prefix": "A world code starts with {prefix}.",
    "code.short": "The world code is too short.",
    "code.typo": "The world code has a typing mistake: its check does not match.",
    "code.format": "This world code comes from a newer or different generator.",
    "code.damaged": "The changed settings in the world code are damaged.",
    "code.extra": "The world code has data left over at its end.",
    "code.characters": "The world code holds characters that cannot be part of one.",
    # where a world goes
    "destination.one": "Choose one destination for the world.",
    "destination.outside": "The destination must be outside the game's folder.",
    "destination.folder": "Choose an existing folder for the mod.",
    "destination.exists": "{file} already exists. Choose another name for the world file.",
    "destination.profile": "There is no profile to add the world to. Choose one, or do not add it.",
    "land_image.gone": (
        "This world's land is drawn on a picture the library no longer has. Open the world's "
        "file again, or choose the picture, to make the world."
    ),
    "customs.gone": (
        "This world was made with your own name lists or edits, and the library no longer has "
        "them. Open the world's file again to make the world."
    ),
    # the player's own names and marks
    "custom.empty": "A name cannot be empty.",
    "custom.long": "A name is at most {limit} characters: {name}…",
    "custom.char": (
        "A name takes letters, digits, spaces, hyphens, apostrophes and dots, not {char} ({name}…)."
    ),
    "custom.letter": "A name needs a letter: {name}",
    "custom.edge": "A name cannot begin or end with a hyphen, an apostrophe or a dot: {name}",
    "custom.marks_elsewhere": (
        "Your marks name {count} locations that are no ordinary land of this world, such as "
        "{place}: they were made for another land. Make this world from the one they belong to."
    ),
    "custom.renames_elsewhere": (
        "Your renames name {count} places this world does not have, such as {place}: they were "
        "made for another land. Make this world from the one they belong to."
    ),
    "custom.place_marked": (
        "{count} of your marks are on locations that hold one of the world's exceptional resource "
        "places, such as {place}: a rich lode or fishery keeps the resource it was chosen for. "
        "Take those marks off."
    ),
    "patch.gone": "The files of this world are not here any more, so it can only be made again.",
    "patch.changed": (
        "The files of this world are no longer the ones it was made with, so it can only be "
        "made again."
    ),
    "patch.names": (
        "A rename is written into the texts of every language, so a draft with renames is made "
        "again."
    ),
    "patch.old": (
        "This world was made before the generator kept the resources it had drawn, so its marks "
        "can only be changed by making it again."
    ),
    "patch.build": (
        "This world was made by another release of the generator, so it can only be made again."
    ),
    "patch.same": "These marks are the ones this world already has.",
    "custom.other_land": (
        "Your marks and renames were made for another land than this world's (a new seed or "
        "other land settings makes other places), so they cannot be used here."
    ),
    "check.no_record": (
        "This world has no reproducibility record, so its original output cannot be checked."
    ),
    "check.bundle": "The world's files in the library are no longer the ones it was made from.",
    # a version of a world: its land has to be the world's
    "version.other_algorithm": (
        "Generator {release} made this world with an algorithm that differs from this "
        "generator's, so a version of it would not be on the same land. Make a new world with "
        "the same settings instead, or use generator {release}, which makes the original."
    ),
    # a world made by an older epoch (the experimental features)
    "epoch.stamp": (
        "This world code is stamped with release {release}, which made epoch {stamped}, but "
        "epoch {asked} was asked for. A world of an older epoch needs a code stamped with it."
    ),
    # the game and the profile
    "install.in_use": (
        "The game is using {mod}. Untick it in the game's playset and apply the playset, or close "
        "the game."
    ),
    "pictures.missing": (
        "The pictures of {folder} are missing, so its picture in the game cannot change."
    ),
    "cover.missing": "The saved country-selection cover of {folder} is missing.",
    "picture.unwritten": "The picture of {folder} could not be written.",
    # moving worlds between machines
    "transfer.bundle": (
        "The world's files in the library no longer include {name}, so it cannot be moved."
    ),
    "transfer.no_mod": "This file holds no mod. Open it as a world file.",
    "transfer.no_record": (
        "This world has no reproducibility record, so its game files cannot be verified."
    ),
    "transfer.have": "The library already has this world. Delete it first to take this copy.",
    "transfer.foreign": "The mod in the file was not made by this generator.",
    "transfer.other_game": (
        "This game is not the one the world was made from: the files of its map differ. Make the "
        "world again here from its code."
    ),
    "transfer.no_listing": (
        "The file lists no game files, so this game cannot be checked against it."
    ),
    "transfer.changed": (
        "{count} game files the world was made from are not as they were, for example {names}. "
        "Make the world again here from its code."
    ),
    # a drawn land
    "mask.unreadable": "The picture cannot be read ({error}).",
    "mask.size": (
        "The picture is {width} × {height}. It must be at least {side} pixels each way and at "
        "most {millions} million pixels in all."
    ),
    "mask.share": (
        "The picture is {share} % land; a world needs between {low} % and {high} %. White is land, "
        "black is sea."
    ),
    "mask.lake_open": (
        "A lake you marked opens to the sea, around {left} % from the left and {top} % from the "
        "top: a lake is water that land encloses. Leave a strip of land between a lake and the "
        "sea, or paint the water as sea."
    ),
    "mask.file": "{name} cannot be read ({error}).",
    "mask.aspect": (
        "The picture is {given} times as wide as it is high; the New World's area is {wanted}. "
        "Draw it in that proportion, for example {width} × {height} pixels."
    ),
    # continent sketches
    "candidates.count": "Choose between 1 and {count} sketches.",
    "candidates.drawn": "Sketches need generated land. Go back to generated land first.",
    "candidates.real": "A world that keeps the real Americas has no land to sketch.",
    # a fantasy continent
    "fantasy.no_room": (
        "The fantasy continent does not fit inside the continent's area. Choose another world "
        "type for this continent, or another seed."
    ),
    "fantasy.cut": (
        "The fantasy continent of this seed runs off the edge of its picture. Choose another seed."
    ),
    # compatible scenario mods
    "scenario.missing": (
        "Could not find {mod} (Workshop ID {workshop_id}). Install or subscribe to the mod, "
        "or choose its folder."
    ),
    "scenario.invalid": "The folder for {mod} ({path}) does not hold EU5 mod files.",
}


@dataclass(frozen=True, slots=True)
class Said:
    """A message by its key and values; ``str`` of it is the English."""

    key: str
    values: dict[str, object]

    @override
    def __str__(self) -> str:
        return MESSAGES[self.key].format(**self.values)


def say(key: str, **values: object) -> Said:
    """The message ``key`` with ``values`` filled in."""
    return Said(key, values)
