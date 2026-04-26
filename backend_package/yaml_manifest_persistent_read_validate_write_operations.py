"""Leitura/gravação atômica do YAML com validação de IDs únicos e cwd existente."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from backend_package.pydantic_models_api_and_domain import (
    ManagedAppManifestEntry,
    ManagedAppManifestFileRoot,
)
from backend_package.yaml_manifest_loader_validates_unique_ids import ManifestLoadError


def manifest_persistent_read_apps_or_empty(path: Path) -> list[ManagedAppManifestEntry]:
    """Se o arquivo não existir, retorna lista vazia."""
    if not path.is_file():
        return []

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ManifestLoadError(f"YAML inválido: {e}") from e

    if raw is None:
        return []

    try:
        root = ManagedAppManifestFileRoot.model_validate(raw)
    except ValidationError as e:
        raise ManifestLoadError(f"Validação do manifesto falhou: {e}") from e

    _validate_apps_list_invariants(root.apps)
    return root.apps


def manifest_persistent_validate_apps_list(
    apps: list[ManagedAppManifestEntry],
) -> None:
    """Valida IDs únicos e existência do cwd."""
    _validate_apps_list_invariants(apps)


def manifest_persistent_write_atomically(
    path: Path,
    apps: list[ManagedAppManifestEntry],
) -> None:
    manifest_persistent_validate_apps_list(apps)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "apps": [entry.model_dump(mode="python") for entry in apps],
    }
    text = yaml.safe_dump(
        payload,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=120,
    )
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _validate_apps_list_invariants(apps: list[ManagedAppManifestEntry]) -> None:
    seen: set[str] = set()
    for app in apps:
        if app.id in seen:
            raise ManifestLoadError(f"ID duplicado no manifesto: {app.id!r}")
        seen.add(app.id)
        cwd_path = Path(app.cwd)
        if not cwd_path.is_dir():
            raise ManifestLoadError(
                f"App {app.id!r}: cwd não é um diretório existente: {app.cwd}"
            )
