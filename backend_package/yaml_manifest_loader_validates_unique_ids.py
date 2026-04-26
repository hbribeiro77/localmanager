"""Carrega e valida o manifesto YAML (IDs únicos, cwd existente)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from backend_package.pydantic_models_api_and_domain import (
    ManagedAppManifestEntry,
    ManagedAppManifestFileRoot,
)


class ManifestLoadError(Exception):
    """Erro ao carregar ou validar manifesto."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def load_manifest_yaml_file(path: Path) -> list[ManagedAppManifestEntry]:
    """Lê o arquivo YAML e retorna lista de apps validados."""
    if not path.is_file():
        raise ManifestLoadError(f"Manifesto não encontrado: {path}")

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ManifestLoadError(f"YAML inválido: {e}") from e

    if raw is None:
        raise ManifestLoadError("Manifesto vazio.")

    try:
        root = ManagedAppManifestFileRoot.model_validate(raw)
    except ValidationError as e:
        raise ManifestLoadError(f"Validação do manifesto falhou: {e}") from e

    seen: set[str] = set()
    for app in root.apps:
        if app.id in seen:
            raise ManifestLoadError(f"ID duplicado no manifesto: {app.id!r}")
        seen.add(app.id)

        cwd_path = Path(app.cwd)
        if not cwd_path.is_dir():
            raise ManifestLoadError(
                f"App {app.id!r}: cwd não é um diretório existente: {app.cwd}"
            )

    return root.apps


def resolve_cwd_relative_to_manifest(
    app: ManagedAppManifestEntry, manifest_path: Path
) -> ManagedAppManifestEntry:
    """Se cwd for relativo, resolve em relação ao diretório do arquivo de manifesto."""
    cwd_path = Path(app.cwd)
    if cwd_path.is_absolute():
        return app
    base = manifest_path.resolve().parent
    resolved = (base / cwd_path).resolve()
    return app.model_copy(update={"cwd": str(resolved)})
