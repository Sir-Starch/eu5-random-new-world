"""A game's sea area keeps its generated water beside its own, in the files the game reads."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest

from rnw.eu5_nw_export import (
    NewWorldExportError,
    _check_written_sea_areas,  # pyright: ignore[reportPrivateUsage]
)
from rnw.geography import Location

if TYPE_CHECKING:
    from pathlib import Path

KEYS = ("azores_coast", "rnw_sea_1", "red_sea_coast", "rnw_sea_2")


def _write_map(directory: Path) -> None:
    (directory / "named_locations").mkdir(parents=True)
    _ = (directory / "named_locations/00_default.txt").write_text(
        "".join(f"{key} = {number + 1:06x}\n" for number, key in enumerate(KEYS)),
        encoding="utf-8",
    )
    lines = [
        "africa = { north_africa = { macaronesia_region = {",
        "\tazores_sea_area = { azores_province = { azores_coast } rnw_prov_1 = { rnw_sea_1 } }",
        "\tred_sea_area = { red_sea_province = { red_sea_coast rnw_sea_2 } }",
        "} } }",
    ]
    definitions = "".join(f"{line}\n" for line in lines)
    _ = (directory / "definitions.txt").write_text(definitions, encoding="utf-8")
    _ = (directory / "default.map").write_text(
        f"sea_zones = {{ {' '.join(KEYS)} }}\n", encoding="utf-8"
    )


def _hierarchy() -> dict[str, Location]:
    return {
        "azores_coast": Location(
            "azores_coast", "africa", "north_africa", "macaronesia_region", "azores_sea_area", "p"
        ),
        "red_sea_coast": Location(
            "red_sea_coast", "africa", "north_africa", "macaronesia_region", "red_sea_area", "q"
        ),
    }


def test_generated_water_of_an_area_apart_from_its_own_is_refused(tmp_path: Path) -> None:
    """The Azores' area held water by the Red Sea: rnw_sea_1 touches only the Red Sea's."""
    _write_map(tmp_path)
    written = np.array([[0, 2, 3, 1, 2]], dtype=np.int32)
    with pytest.raises(NewWorldExportError, match="rnw_sea_1 in azores_sea_area"):
        _check_written_sea_areas(tmp_path, written, _hierarchy(), {})


def test_generated_water_beside_its_area_or_holding_its_water_passes(tmp_path: Path) -> None:
    _write_map(tmp_path)
    beside = np.array([[0, 1, 2, 3]], dtype=np.int32)
    _check_written_sea_areas(tmp_path, beside, _hierarchy(), {})
    apart = np.array([[0, 2, 3, 1, 2]], dtype=np.int32)
    _check_written_sea_areas(tmp_path, apart, _hierarchy(), {"rnw_sea_1": {"azores_coast"}})
    _check_written_sea_areas(tmp_path, apart, _hierarchy(), {}, exempt={"azores_sea_area"})
