"""Enriquece ManagedAppResponseDto com porta, listeners, workspace, RSS e CPU do PID.

Recalcula ``cursor_workspace_exists`` e métricas de processo em toda chamada
(GET /api/apps, Ping / refresh-health).
"""

from __future__ import annotations

import asyncio

from backend_package.code_workspace_resolve_safe_file_path_under_project_cwd import (
    resolve_safe_code_workspace_file_path,
)
from backend_package.process_pid_metrics_psutil_resident_memory_bytes_and_cpu_percent_windows_compatible import (
    snapshot_process_resident_memory_bytes_and_cpu_percent_optional,
)
from backend_package.pydantic_models_api_and_domain import (
    ManagedAppResponseDto,
    ManagedAppRuntimeState,
)
from backend_package.tcp_http_url_extract_port_number_parser import (
    extract_tcp_port_number_from_http_url,
)
from backend_package.windows_netstat_tcp_listen_pids_resolve_by_port_number import (
    windows_netstat_find_listen_process_ids_for_tcp_port,
)


async def enrich_managed_app_response_with_port_listener_pids(
    state: ManagedAppRuntimeState,
) -> ManagedAppResponseDto:
    dto = ManagedAppResponseDto.from_runtime(state)
    port = extract_tcp_port_number_from_http_url(state.check_url)
    listener_pids: list[int] = []
    if port is not None and state.pid is None:
        listener_pids = await asyncio.to_thread(
            windows_netstat_find_listen_process_ids_for_tcp_port,
            port,
        )

    abs_ws = resolve_safe_code_workspace_file_path(
        state.cwd, state.code_workspace_relative_path
    )

    def _exists() -> bool:
        return bool(abs_ws and abs_ws.is_file())

    exists = await asyncio.to_thread(_exists)

    rss_cpu = await asyncio.to_thread(
        snapshot_process_resident_memory_bytes_and_cpu_percent_optional,
        state.pid,
    )
    rss_bytes, cpu_pct = rss_cpu

    return dto.model_copy(
        update={
            "check_url_tcp_port": port,
            "listeners_on_check_port_pids": listener_pids,
            "cursor_workspace_exists": exists,
            "process_rss_bytes": rss_bytes,
            "process_cpu_percent": cpu_pct,
        }
    )
