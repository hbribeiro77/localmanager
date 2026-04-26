"""Testes do carregamento do manifesto YAML."""

from pathlib import Path

import pytest

from backend_package.yaml_manifest_loader_validates_unique_ids import (
    ManifestLoadError,
    load_manifest_yaml_file,
    resolve_cwd_relative_to_manifest,
)
from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry


def test_load_manifest_ok(tmp_path: Path) -> None:
    d = tmp_path / "proj"
    d.mkdir()
    mf = tmp_path / "m.yaml"
    mf.write_text(
        """
apps:
  - id: a1
    name: A
    cwd: "{}"
    start_command: "npm run dev"
    check_url: "http://127.0.0.1:3000"
""".format(str(d).replace("\\", "/")),
        encoding="utf-8",
    )
    apps = load_manifest_yaml_file(mf)
    assert len(apps) == 1
    assert apps[0].id == "a1"


def test_duplicate_id_raises(tmp_path: Path) -> None:
    d = tmp_path / "proj"
    d.mkdir()
    mf = tmp_path / "m.yaml"
    mf.write_text(
        f"""
apps:
  - id: same
    name: A
    cwd: "{d.as_posix()}"
    start_command: "x"
    check_url: "http://127.0.0.1:1"
  - id: same
    name: B
    cwd: "{d.as_posix()}"
    start_command: "x"
    check_url: "http://127.0.0.1:2"
""",
        encoding="utf-8",
    )
    with pytest.raises(ManifestLoadError, match="duplicado"):
        load_manifest_yaml_file(mf)


def test_resolve_cwd_relative(tmp_path: Path) -> None:
    base = tmp_path / "repos" / "app"
    base.mkdir(parents=True)
    entry = ManagedAppManifestEntry(
        id="x",
        name="x",
        cwd="repos/app",
        start_command="npm run dev",
        check_url="http://127.0.0.1:3000",
    )
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text("apps: []\n", encoding="utf-8")
    resolved = resolve_cwd_relative_to_manifest(entry, manifest)
    assert Path(resolved.cwd).resolve() == base.resolve()
