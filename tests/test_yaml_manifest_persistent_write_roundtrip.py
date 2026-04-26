"""Testes de escrita atômica do manifesto."""

from pathlib import Path

import pytest

from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry
from backend_package.yaml_manifest_loader_validates_unique_ids import (
    ManifestLoadError,
    load_manifest_yaml_file,
)
from backend_package.yaml_manifest_persistent_read_validate_write_operations import (
    manifest_persistent_read_apps_or_empty,
    manifest_persistent_write_atomically,
)


def test_write_then_read_roundtrip(tmp_path: Path) -> None:
    d = tmp_path / "proj"
    d.mkdir()
    mf = tmp_path / "apps.yaml"
    entry = ManagedAppManifestEntry(
        id="t1",
        name="Test",
        cwd=str(d),
        start_command="npm run dev",
        check_url="http://127.0.0.1:3000",
    )
    manifest_persistent_write_atomically(mf, [entry])
    apps = load_manifest_yaml_file(mf)
    assert len(apps) == 1
    assert apps[0].id == "t1"


def test_read_missing_file_returns_empty(tmp_path: Path) -> None:
    mf = tmp_path / "none.yaml"
    assert manifest_persistent_read_apps_or_empty(mf) == []


def test_duplicate_ids_on_write_raises(tmp_path: Path) -> None:
    d = tmp_path / "proj"
    d.mkdir()
    mf = tmp_path / "apps.yaml"
    e = ManagedAppManifestEntry(
        id="dup",
        name="A",
        cwd=str(d),
        start_command="x",
        check_url="http://127.0.0.1:1",
    )
    with pytest.raises(ManifestLoadError, match="duplicado"):
        manifest_persistent_write_atomically(mf, [e, e])
