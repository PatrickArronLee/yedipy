from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture
def generation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "tools"))
    import generate_x12_models as generator

    output = tmp_path / "transactions"
    monkeypatch.setattr(generator, "TRANSACTIONS", output)
    (output / "v4010").mkdir(parents=True)
    (output / "v4010" / "__init__.py").write_text("# handwritten")
    (output / "v4010" / "ts999.py").write_text("# old model")
    (output / "_registry.py").write_text("# old registry")

    specs = tmp_path / "specs"
    schemas = {"TS999": {"x-OpenFoo-message-id": "999"}}
    for release in generator.RELEASES:
        folder = specs / release
        folder.mkdir(parents=True)
        (folder / "en-999-OpenFoo.json").write_text(
            json.dumps({"components": {"schemas": schemas}})
        )
    return generator, specs, output


def _snapshot(directory: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in directory.rglob("*") if path.is_file()}


def _assert_rejected(generator, specs: Path, output: Path) -> None:
    before = _snapshot(output)
    with pytest.raises(SystemExit) as error:
        generator.main([str(specs), "--no-format"])
    assert error.value.code != 0
    assert _snapshot(output) == before


def test_missing_root_preserves_files(generation) -> None:
    generator, specs, output = generation
    _assert_rejected(generator, specs / "missing", output)


def test_empty_release_preserves_files(generation) -> None:
    generator, specs, output = generation
    (specs / "005010-pre-errata" / "en-999-OpenFoo.json").unlink()
    _assert_rejected(generator, specs, output)


def test_invalid_class_in_last_release_preserves_files(generation) -> None:
    generator, specs, output = generation
    last = specs / "005010-pre-errata" / "en-999-OpenFoo.json"
    last.write_text(last.read_text().replace("TS999", "TS-bad"))
    _assert_rejected(generator, specs, output)


def test_generation_preserves_handwritten_init(generation) -> None:
    generator, specs, output = generation
    assert generator.main([str(specs), "--no-format"]) == 0
    assert (output / "v4010" / "__init__.py").read_text() == "# handwritten"
    registry = (output / "_registry.py").read_text()
    for package in generator.RELEASES.values():
        assert f"yedipy.x12.transactions.{package}.ts999" in registry
        assert "class TS999(" in (output / package / "ts999.py").read_text()
