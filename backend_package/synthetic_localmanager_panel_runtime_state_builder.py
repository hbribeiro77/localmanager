"""Constrói o estado em memória da linha sintética do próprio Localmanager."""

from __future__ import annotations

import os
from pathlib import Path

from backend_package.constants_reserved_ui_manifest_app_ids import (
    RESERVED_LOCALMANAGER_PANEL_APP_ID,
)
from backend_package.pydantic_models_api_and_domain import (
    HealthStatusEnum,
    ManagedAppRuntimeState,
    ProcessRuntimeStateEnum,
)
from backend_package.settings_environment_variables_pydantic import LocalmanagerSettings


def resolve_localmanager_repository_root_directory() -> Path:
    """Raiz do repositório (pasta que contém `backend_package`)."""
    return Path(__file__).resolve().parent.parent


def build_synthetic_localmanager_panel_runtime_state(
    settings: LocalmanagerSettings,
) -> ManagedAppRuntimeState:
    root = resolve_localmanager_repository_root_directory()
    bind_host = settings.host
    ping_host = "127.0.0.1" if bind_host in ("0.0.0.0", "::", "[::]") else bind_host
    port = settings.port
    check_url = f"http://{ping_host}:{port}/api/health"
    return ManagedAppRuntimeState(
        id=RESERVED_LOCALMANAGER_PANEL_APP_ID,
        name="Localmanager",
        cwd=str(root),
        start_command="python run_localmanager_uvicorn_main_entrypoint.py",
        check_url=check_url,
        health_check_url=None,
        code_workspace_relative_path="localmanager.code-workspace",
        start_timeout_seconds=45.0,
        auto_start_on_localmanager_boot=False,
        auto_start_order=100,
        env={},
        process_state=ProcessRuntimeStateEnum.RUNNING,
        health=HealthStatusEnum.UNKNOWN,
        pid=os.getpid(),
        last_error=None,
        last_http_status=None,
        last_health_latency_ms=None,
        last_health_checked_at_iso=None,
        log_tail_lines=[],
    )
