"""The player's name lists and edits through the library, a rebuild and a world file."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from rnw import customs, worldfile
from rnw.app import exchange, library, service
from rnw.app.service import Request, generate
from rnw.app.worldcode import decode, encode, new_code, rolled
from rnw.customs import Customs
from rnw.progress import Progress
from tests.test_service import FakeExport, _request  # pyright: ignore[reportPrivateUsage]

if TYPE_CHECKING:
    from pathlib import Path


def _own_words() -> Customs:
    return Customs(
        customs.name_lists({"locations": ["Alta", "Москва"], "areas": ["Beru"]}),
        customs.edits({"rnw_loc_00001": "iron"}, {"rnw_loc_00001": "Ferro"}, "landkey"),
    )


def _request_with(tmp_path: Path, own: Customs) -> Request:
    base = _request(tmp_path, install=False)
    code = new_code("continents", 4242, {"custom": {"names": own.names.id, "edits": own.edits.id}})
    return replace(base, code=code, customs=own)


def test_the_documents_reach_the_export_and_stay_in_the_worlds_folder(tmp_path: Path) -> None:
    own = _own_words()
    export = FakeExport()
    made = generate(_request_with(tmp_path, own), Progress(), export)
    assert export.customs == [own]
    assert library.custom_names(tmp_path / "data", made.world) == own.names
    assert library.custom_edits(tmp_path / "data", made.world) == own.edits
    assert service.required_customs(tmp_path / "data", made.world) == own


def test_a_world_made_without_them_needs_none(tmp_path: Path) -> None:
    made = generate(_request(tmp_path, install=False), Progress(), FakeExport())
    assert service.required_customs(tmp_path / "data", made.world) == Customs()


def test_a_version_keeps_the_ids_and_a_missing_document_is_refused_in_words(
    tmp_path: Path,
) -> None:
    own = _own_words()
    made = generate(_request_with(tmp_path, own), Progress(), FakeExport())
    again = rolled(decode(made.world.code), "peoples")
    assert again.settings().custom.edits == own.edits.id
    assert again.settings().custom.names == own.names.id
    folder = library.folder(tmp_path / "data", made.world)
    (folder / customs.EDITS_FILE).unlink()
    with pytest.raises(service.CustomsError, match="missing from the library"):
        _ = service.required_customs(tmp_path / "data", made.world)
    _ = (folder / customs.EDITS_FILE).write_bytes(
        customs.edits({"rnw_loc_00001": "tin"}, {}, "landkey").dump()
    )
    with pytest.raises(service.CustomsError):
        _ = service.required_customs(tmp_path / "data", made.world)


def test_a_world_file_carries_the_documents_and_refuses_another_ones(tmp_path: Path) -> None:
    own = _own_words()
    made = generate(_request_with(tmp_path, own), Progress(), FakeExport())
    output = exchange.export_world(tmp_path / "data", made.world, tmp_path / "w.rnworld")
    found = worldfile.read(output)
    assert set(found.customs) == {customs.NAMES_FILE, customs.EDITS_FILE}
    other = tmp_path / "elsewhere"
    imported = exchange.import_world(other, output)
    assert imported.created
    assert library.custom_edits(other, made.world) == own.edits
    assert library.custom_names(other, made.world) == own.names


def test_a_world_file_whose_edits_are_not_the_ones_the_code_names_is_refused(
    tmp_path: Path,
) -> None:
    own = _own_words()
    made = generate(_request_with(tmp_path, own), Progress(), FakeExport())
    record = library.document(replace(made.world, revealed=False))
    forged = customs.edits({"rnw_loc_00001": "tin"}, {}, "landkey")
    output = worldfile.write(
        tmp_path / "forged.rnworld",
        record,
        None,
        customs={customs.EDITS_FILE: forged.dump(), customs.NAMES_FILE: own.names.dump()},
    )
    with pytest.raises(exchange.ExchangeError, match="not the one"):
        _ = exchange.import_world(tmp_path / "other", output)


def test_a_world_file_with_a_damaged_document_is_refused(tmp_path: Path) -> None:
    own = _own_words()
    made = generate(_request_with(tmp_path, own), Progress(), FakeExport())
    record = library.document(replace(made.world, revealed=False))
    output = worldfile.write(
        tmp_path / "bad.rnworld", record, None, customs={customs.NAMES_FILE: b"not json"}
    )
    with pytest.raises(exchange.ExchangeError, match="not usable"):
        _ = exchange.import_world(tmp_path / "other", output)


def test_the_code_text_of_a_world_with_documents_decodes_to_the_same_ids() -> None:
    own = _own_words()
    code = new_code("continents", 7, {"custom": {"names": own.names.id, "edits": own.edits.id}})
    again = decode(encode(code)).settings().custom
    assert (again.names, again.edits) == (own.names.id, own.edits.id)
