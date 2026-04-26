"""Registro em memória dos apps carregados do manifesto + estado runtime."""

from __future__ import annotations

from pathlib import Path

from backend_package.manifest_entry_effective_code_workspace_relative_path_resolver import (
    effective_code_workspace_relative_path_for_manifest_entry,
)
from backend_package.manifest_entry_normalize_primary_url_and_optional_health_probe_url import (
    manifest_entry_normalize_primary_url_and_optional_health_probe_url,
)
from backend_package.pydantic_models_api_and_domain import (
    ManagedAppManifestEntry,
    ManagedAppRuntimeState,
    ProcessRuntimeStateEnum,
)
from backend_package.yaml_manifest_loader_validates_unique_ids import (
    ManifestLoadError,
    load_manifest_yaml_file,
    resolve_cwd_relative_to_manifest,
)


class ManagedAppsRegistry:
    """Singleton simples: apps por id."""

    def __init__(self) -> None:
        self._by_id: dict[str, ManagedAppRuntimeState] = {}
        self._manifest_path: Path | None = None

    def reload_from_manifest_file(self, manifest_path: Path) -> None:
        entries = load_manifest_yaml_file(manifest_path)
        resolved = [
            resolve_cwd_relative_to_manifest(e, manifest_path) for e in entries
        ]
        old_by_id = dict(self._by_id)
        self._manifest_path = manifest_path.resolve()
        self._by_id.clear()
        for e in resolved:
            fresh = manifest_entry_to_runtime_state(e)
            previous = old_by_id.get(e.id)
            self._by_id[e.id] = (
                _merge_new_manifest_config_with_previous_runtime_state(fresh, previous)
                if previous is not None
                else fresh
            )

    def get_manifest_path(self) -> Path | None:
        return self._manifest_path

    def get_all_states(self) -> list[ManagedAppRuntimeState]:
        return list(self._by_id.values())

    def get_state(self, app_id: str) -> ManagedAppRuntimeState | None:
        return self._by_id.get(app_id)


def manifest_entry_to_runtime_state(e: ManagedAppManifestEntry) -> ManagedAppRuntimeState:
    ws_rel = effective_code_workspace_relative_path_for_manifest_entry(e)
    primary, health_probe = manifest_entry_normalize_primary_url_and_optional_health_probe_url(
        e
    )
    return ManagedAppRuntimeState(
        id=e.id,
        name=e.name,
        cwd=e.cwd,
        start_command=e.start_command,
        check_url=primary,
        health_check_url=health_probe,
        code_workspace_relative_path=ws_rel,
        start_timeout_seconds=e.start_timeout_seconds,
        auto_start_on_localmanager_boot=e.auto_start_on_localmanager_boot,
        auto_start_order=e.auto_start_order,
        env=dict(e.env),
        process_state=ProcessRuntimeStateEnum.STOPPED,
    )


def _merge_new_manifest_config_with_previous_runtime_state(
    fresh: ManagedAppRuntimeState,
    previous: ManagedAppRuntimeState,
) -> ManagedAppRuntimeState:
    """
    Mantém estado de processo/health em recargas do manifesto.

    Sem isso, ao salvar pequenos ajustes (ex.: auto-start), a UI "perde" o processo
    que já estava rodando e passa a mostrar listeners na porta como se fosse externo.
    """
    return fresh.model_copy(
        update={
            "process_state": previous.process_state,
            "health": previous.health,
            "pid": previous.pid,
            "last_error": previous.last_error,
            "last_http_status": previous.last_http_status,
            "last_health_latency_ms": previous.last_health_latency_ms,
            "last_health_checked_at_iso": previous.last_health_checked_at_iso,
            "log_tail_lines": list(previous.log_tail_lines),
        }
    )
