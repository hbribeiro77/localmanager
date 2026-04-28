"""Aplicação FastAPI: rotas REST, SPA estática opcional, recarregar manifesto."""

from __future__ import annotations

import asyncio
import logging
import subprocess
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request

from backend_package.code_workspace_resolve_safe_file_path_under_project_cwd import (
    resolve_safe_code_workspace_file_path,
)
from backend_package.async_runtime_state_apply_http_health_check_result import (
    apply_async_http_health_check_to_runtime_state,
)
from backend_package.async_httpx_health_checker_single_url import (
    check_url_http_get_health,
    utc_now_iso_timestamp,
)
from backend_package.constants_reserved_ui_manifest_app_ids import (
    RESERVED_LOCALMANAGER_PANEL_APP_ID,
)
from backend_package.in_memory_managed_apps_registry_singleton import ManagedAppsRegistry
from backend_package.managed_app_response_enrich_port_listener_pids_async import (
    enrich_managed_app_response_with_port_listener_pids,
)
from backend_package.open_code_workspace_file_with_system_default_or_cursor_cli import (
    open_code_workspace_file,
)
from backend_package.pydantic_models_api_and_domain import (
    HealthStatusEnum,
    ManagedAppManifestEntry,
    ManagedAppResponseDto,
    ManifestFileOverviewResponseDto,
    MessageResponseDto,
    ProcessRuntimeStateEnum,
)
from backend_package.runtime_resolve_effective_health_probe_http_url_from_managed_app_state import (
    effective_health_probe_http_get_url,
)
from backend_package.schedule_os_exit_delayed_for_panel_shutdown_windows_safe import (
    schedule_delayed_os_exit_for_localmanager_shutdown,
)
from backend_package.settings_environment_variables_pydantic import LocalmanagerSettings
from backend_package.synthetic_localmanager_panel_runtime_state_builder import (
    build_synthetic_localmanager_panel_runtime_state,
    resolve_localmanager_repository_root_directory,
)
from backend_package.windows_process_manager_start_stop_logs import WindowsProcessManagerController
from backend_package.yaml_manifest_loader_validates_unique_ids import ManifestLoadError
from backend_package.tcp_http_url_extract_port_number_parser import (
    extract_tcp_port_number_from_http_url,
)
from backend_package.windows_netstat_tcp_listen_pids_resolve_by_port_number import (
    windows_netstat_find_listen_process_ids_for_tcp_port,
)
from backend_package.yaml_manifest_persistent_read_validate_write_operations import (
    manifest_persistent_read_apps_or_empty,
    manifest_persistent_write_atomically,
)

logger = logging.getLogger(__name__)


def resolve_manifest_path_for_settings(settings: LocalmanagerSettings) -> Path:
    mp = settings.manifest_path
    if not mp.is_absolute():
        mp = Path.cwd() / mp
    return mp.resolve()


def create_fastapi_application(
    settings: LocalmanagerSettings,
    registry: ManagedAppsRegistry,
    process_manager: WindowsProcessManagerController,
    static_dist_dir: Path | None,
) -> FastAPI:
    app = FastAPI(title="Localmanager", version="0.1.0")
    auto_start_once_lock = asyncio.Lock()
    auto_start_once_started = False
    auto_start_task: asyncio.Task[None] | None = None

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def api_cache_control_no_store(request: Request, call_next):
        response = await call_next(request)
        path = request.scope.get("path") or ""
        if isinstance(path, str) and path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    async def refresh_one_health(state_id: str) -> None:
        st = registry.get_state(state_id)
        if st is None:
            return
        st.health = HealthStatusEnum.CHECKING
        probe = effective_health_probe_http_get_url(st)
        h, code, lat, err = await check_url_http_get_health(probe)
        st.health = h
        st.last_http_status = code
        st.last_health_latency_ms = lat
        st.last_health_checked_at_iso = utc_now_iso_timestamp()
        if err:
            st.last_error = err

    async def wait_until_app_not_online_after_stop(
        app_id: str,
        timeout_seconds: float = 12.0,
        probe_interval_seconds: float = 0.7,
    ) -> bool:
        """
        Aguarda o health deixar de ser ONLINE depois do stop.

        Retorna True quando saiu de online dentro do timeout, False caso contrário.
        """
        st = registry.get_state(app_id)
        if st is None:
            return True
        deadline = asyncio.get_event_loop().time() + timeout_seconds
        while asyncio.get_event_loop().time() < deadline:
            await refresh_one_health(app_id)
            st_cur = registry.get_state(app_id)
            if st_cur is None:
                return True
            if st_cur.health != HealthStatusEnum.ONLINE:
                return True
            await asyncio.sleep(probe_interval_seconds)
        return False

    async def start_one_app_and_wait_until_online_if_possible(
        app_id: str,
    ) -> MessageResponseDto:
        st = registry.get_state(app_id)
        if st is None:
            return MessageResponseDto(ok=False, message=f"App não encontrado: {app_id}")
        await process_manager.start_app(st)
        if st.process_state == ProcessRuntimeStateEnum.ERROR:
            return MessageResponseDto(ok=False, message=st.last_error or "Erro ao iniciar")

        deadline = asyncio.get_event_loop().time() + st.start_timeout_seconds
        while asyncio.get_event_loop().time() < deadline:
            await refresh_one_health(app_id)
            if st.health == HealthStatusEnum.ONLINE:
                return MessageResponseDto(ok=True, message="Iniciado e online.")
            await asyncio.sleep(1.0)

        await refresh_one_health(app_id)
        return MessageResponseDto(
            ok=False,
            message="Processo iniciado, mas health check não ficou online no tempo esperado.",
            detail={"check_url": st.check_url},
        )

    async def run_auto_start_selected_apps_sequentially_worker() -> None:
        ordered = sorted(
            [s for s in registry.get_all_states() if s.auto_start_on_localmanager_boot],
            key=lambda s: (s.auto_start_order, s.name.lower(), s.id),
        )
        if not ordered:
            return
        logger.info("Auto-start no boot: %s app(s).", len(ordered))
        for st in ordered:
            logger.info(
                "Auto-start iniciando app id=%s ordem=%s",
                st.id,
                st.auto_start_order,
            )
            result = await start_one_app_and_wait_until_online_if_possible(st.id)
            if result.ok:
                logger.info("Auto-start OK id=%s", st.id)
            else:
                logger.warning(
                    "Auto-start falhou id=%s msg=%s",
                    st.id,
                    result.message,
                )
                # Expõe o motivo na UI para facilitar diagnóstico.
                st.last_error = f"Auto-start no boot falhou: {result.message}"

    async def ensure_auto_start_background_started() -> None:
        nonlocal auto_start_once_started, auto_start_task
        async with auto_start_once_lock:
            if auto_start_once_started:
                return
            auto_start_once_started = True
            auto_start_task = asyncio.create_task(
                run_auto_start_selected_apps_sequentially_worker(),
                name="localmanager-auto-start-selected-apps",
            )

    @app.on_event("startup")
    async def startup_auto_start_selected_apps_sequentially() -> None:
        await ensure_auto_start_background_started()

    @app.get("/api/health")
    async def api_health_self() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/favicon.ico")
    async def api_favicon_localmanager() -> FileResponse:
        icon_path = resolve_localmanager_repository_root_directory() / "LocalManager.ico"
        if not icon_path.is_file():
            raise HTTPException(status_code=404, detail="Ícone não encontrado.")
        return FileResponse(path=icon_path, media_type="image/x-icon")

    if static_dist_dir is None or not static_dist_dir.is_dir():

        @app.get("/", response_class=HTMLResponse)
        async def root_without_ui_build() -> str:
            return (
                "<html><body><h1>Localmanager</h1>"
                "<p>UI não encontrada. Rode o build do frontend ou abra <code>/docs</code>.</p>"
                "<p><a href='/docs'>Swagger</a></p></body></html>"
            )

    async def _build_synthetic_localmanager_enriched_dto() -> ManagedAppResponseDto:
        synth = build_synthetic_localmanager_panel_runtime_state(settings)
        await apply_async_http_health_check_to_runtime_state(synth)
        return await enrich_managed_app_response_with_port_listener_pids(synth)

    @app.get("/api/apps", response_model=list[ManagedAppResponseDto])
    async def list_apps() -> list[ManagedAppResponseDto]:
        await ensure_auto_start_background_started()
        synth_dto = await _build_synthetic_localmanager_enriched_dto()
        states = registry.get_all_states()
        rest = list(
            await asyncio.gather(
                *[
                    enrich_managed_app_response_with_port_listener_pids(s)
                    for s in states
                ]
            )
        )
        return [synth_dto] + rest

    @app.post("/api/apps/refresh-all-health", response_model=list[ManagedAppResponseDto])
    async def refresh_all_health() -> list[ManagedAppResponseDto]:
        for s in registry.get_all_states():
            await refresh_one_health(s.id)
        synth_dto = await _build_synthetic_localmanager_enriched_dto()
        states = registry.get_all_states()
        rest = list(
            await asyncio.gather(
                *[
                    enrich_managed_app_response_with_port_listener_pids(s)
                    for s in states
                ]
            )
        )
        return [synth_dto] + rest

    @app.post("/api/apps/reload-manifest", response_model=MessageResponseDto)
    async def reload_manifest() -> MessageResponseDto:
        mp = resolve_manifest_path_for_settings(settings)
        try:
            registry.reload_from_manifest_file(mp)
        except Exception as e:
            logger.exception("reload_manifest")
            raise HTTPException(status_code=400, detail=str(e)) from e
        return MessageResponseDto(ok=True, message="Manifesto recarregado.")

    @app.get("/api/manifest/overview", response_model=ManifestFileOverviewResponseDto)
    async def manifest_overview() -> ManifestFileOverviewResponseDto:
        mp = resolve_manifest_path_for_settings(settings)
        apps = manifest_persistent_read_apps_or_empty(mp)
        return ManifestFileOverviewResponseDto(
            manifest_path=str(mp),
            apps=apps,
        )

    @app.get("/api/manifest/items", response_model=ManifestFileOverviewResponseDto)
    async def manifest_items_get_alias_for_overview() -> ManifestFileOverviewResponseDto:
        """Mesmo conteúdo de GET /api/manifest/overview (evita 405 ao abrir /items no browser)."""
        mp = resolve_manifest_path_for_settings(settings)
        apps = manifest_persistent_read_apps_or_empty(mp)
        return ManifestFileOverviewResponseDto(
            manifest_path=str(mp),
            apps=apps,
        )

    @app.post("/api/manifest/items", response_model=ManifestFileOverviewResponseDto)
    async def manifest_create_item(body: ManagedAppManifestEntry) -> ManifestFileOverviewResponseDto:
        if body.id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            raise HTTPException(
                status_code=400,
                detail="Este ID é reservado ao painel Localmanager.",
            )
        mp = resolve_manifest_path_for_settings(settings)
        apps = manifest_persistent_read_apps_or_empty(mp)
        if any(a.id == body.id for a in apps):
            raise HTTPException(status_code=409, detail=f"Já existe app com id {body.id!r}")
        apps.append(body)
        try:
            manifest_persistent_write_atomically(mp, apps)
            registry.reload_from_manifest_file(mp)
        except ManifestLoadError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        return ManifestFileOverviewResponseDto(
            manifest_path=str(mp),
            apps=manifest_persistent_read_apps_or_empty(mp),
        )

    @app.put("/api/manifest/items/{app_id}", response_model=ManifestFileOverviewResponseDto)
    async def manifest_update_item(
        app_id: str, body: ManagedAppManifestEntry
    ) -> ManifestFileOverviewResponseDto:
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            raise HTTPException(
                status_code=400,
                detail="Esta entrada é gerenciada pela interface do Localmanager.",
            )
        if body.id != app_id:
            raise HTTPException(
                status_code=400,
                detail="Campo id do corpo deve coincidir com o app_id da URL.",
            )
        mp = resolve_manifest_path_for_settings(settings)
        apps = manifest_persistent_read_apps_or_empty(mp)
        idx = next((i for i, a in enumerate(apps) if a.id == app_id), None)
        if idx is None:
            raise HTTPException(status_code=404, detail="App não encontrado no manifesto")
        apps[idx] = body
        try:
            manifest_persistent_write_atomically(mp, apps)
            registry.reload_from_manifest_file(mp)
        except ManifestLoadError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        return ManifestFileOverviewResponseDto(
            manifest_path=str(mp),
            apps=manifest_persistent_read_apps_or_empty(mp),
        )

    @app.delete("/api/manifest/items/{app_id}", response_model=ManifestFileOverviewResponseDto)
    async def manifest_delete_item(app_id: str) -> ManifestFileOverviewResponseDto:
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            raise HTTPException(
                status_code=400,
                detail="Não é possível remover a entrada reservada do Localmanager.",
            )
        mp = resolve_manifest_path_for_settings(settings)
        st = registry.get_state(app_id)
        if st is not None and st.pid is not None:
            await process_manager.stop_app(st)

        apps = manifest_persistent_read_apps_or_empty(mp)
        new_apps = [a for a in apps if a.id != app_id]
        if len(new_apps) == len(apps):
            raise HTTPException(status_code=404, detail="App não encontrado no manifesto")

        try:
            manifest_persistent_write_atomically(mp, new_apps)
            registry.reload_from_manifest_file(mp)
        except ManifestLoadError as e:
            raise HTTPException(status_code=400, detail=e.message) from e

        return ManifestFileOverviewResponseDto(
            manifest_path=str(mp),
            apps=manifest_persistent_read_apps_or_empty(mp),
        )

    @app.post("/api/apps/{app_id}/start", response_model=MessageResponseDto)
    async def start_app(app_id: str) -> MessageResponseDto:
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            return MessageResponseDto(
                ok=True,
                message="O painel Localmanager já está em execução.",
            )
        st = registry.get_state(app_id)
        if st is None:
            raise HTTPException(status_code=404, detail="App não encontrado")
        return await start_one_app_and_wait_until_online_if_possible(app_id)

    @app.post(
        "/api/apps/{app_id}/open-cursor-workspace",
        response_model=MessageResponseDto,
    )
    async def open_cursor_workspace(app_id: str) -> MessageResponseDto:
        """Abre o arquivo .code-workspace no explorador associado (ex.: Cursor no Windows)."""
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            st = build_synthetic_localmanager_panel_runtime_state(settings)
        else:
            st = registry.get_state(app_id)
            if st is None:
                raise HTTPException(status_code=404, detail="App não encontrado")

        resolved = resolve_safe_code_workspace_file_path(
            st.cwd, st.code_workspace_relative_path
        )
        if resolved is None:
            raise HTTPException(
                status_code=400,
                detail="Caminho do workspace inválido ou fora da pasta do projeto.",
            )
        if not resolved.is_file():

            def _human_rel() -> str:
                try:
                    return str(resolved.relative_to(Path(st.cwd).resolve()))
                except ValueError:
                    return resolved.name

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Arquivo não encontrado: {_human_rel()} "
                    f"(coloque o .code-workspace em {st.cwd} ou ajuste o manifesto)."
                ),
            )

        err: str | None = None

        def _try_open() -> None:
            nonlocal err
            try:
                open_code_workspace_file(resolved)
            except OSError as e:
                err = str(e)

        await asyncio.to_thread(_try_open)
        if err:
            raise HTTPException(status_code=500, detail=err)

        return MessageResponseDto(ok=True, message="Abrindo workspace…")

    @app.post("/api/apps/stop-all", response_model=MessageResponseDto)
    async def stop_all_managed_apps_then_localmanager_last() -> MessageResponseDto:
        """
        Encerra todos os processos do manifesto (ordem do registro), depois o próprio
        Localmanager (via os._exit após atraso curto). Declarado antes de /{app_id}/stop
        para não capturar app_id = 'stop-all'.
        """
        still_online_after_timeout: list[str] = []
        for s in registry.get_all_states():
            st = registry.get_state(s.id)
            if st is None:
                continue
            await process_manager.stop_app(st)
            ok_offline = await wait_until_app_not_online_after_stop(s.id)
            if not ok_offline:
                still_online_after_timeout.append(s.id)
        schedule_delayed_os_exit_for_localmanager_shutdown()
        if still_online_after_timeout:
            logger.warning(
                "stop-all: apps ainda online antes do shutdown do painel: %s",
                still_online_after_timeout,
            )
        return MessageResponseDto(
            ok=True,
            message=(
                "Parada em lote concluída; aguardamos cada app sair de online antes de "
                "encerrar o painel. Localmanager encerra em instantes."
            ),
            detail={
                "still_online_after_timeout": still_online_after_timeout,
            },
        )

    @app.post("/api/apps/{app_id}/stop", response_model=MessageResponseDto)
    async def stop_app(app_id: str) -> MessageResponseDto:
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            schedule_delayed_os_exit_for_localmanager_shutdown()
            return MessageResponseDto(
                ok=True,
                message="Encerrando o Localmanager…",
            )
        st = registry.get_state(app_id)
        if st is None:
            raise HTTPException(status_code=404, detail="App não encontrado")
        await process_manager.stop_app(st)
        await refresh_one_health(app_id)
        return MessageResponseDto(ok=True, message="Parado.")

    @app.post("/api/apps/{app_id}/refresh-health", response_model=ManagedAppResponseDto)
    async def refresh_health(app_id: str) -> ManagedAppResponseDto:
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            synth = build_synthetic_localmanager_panel_runtime_state(settings)
            await apply_async_http_health_check_to_runtime_state(synth)
            return await enrich_managed_app_response_with_port_listener_pids(synth)
        st = registry.get_state(app_id)
        if st is None:
            raise HTTPException(status_code=404, detail="App não encontrado")
        await refresh_one_health(app_id)
        assert st is not None
        return await enrich_managed_app_response_with_port_listener_pids(st)

    @app.post("/api/apps/{app_id}/kill-port-listeners", response_model=MessageResponseDto)
    async def kill_port_listeners(app_id: str) -> MessageResponseDto:
        if app_id == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            raise HTTPException(
                status_code=400,
                detail="Para encerrar o painel, use Parar.",
            )
        st = registry.get_state(app_id)
        if st is None:
            raise HTTPException(status_code=404, detail="App não encontrado")
        if st.pid is not None:
            raise HTTPException(
                status_code=400,
                detail="O processo foi iniciado pelo Localmanager. Use o botão Parar.",
            )
        port = extract_tcp_port_number_from_http_url(st.check_url)
        if port is None:
            raise HTTPException(
                status_code=400,
                detail="Não foi possível determinar a porta a partir de check_url.",
            )
        pids = await asyncio.to_thread(
            windows_netstat_find_listen_process_ids_for_tcp_port,
            port,
        )
        if not pids:
            return MessageResponseDto(
                ok=True,
                message=f"Nenhum processo em LISTENING na porta {port}.",
            )
        for pid in pids:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                text=True,
                check=False,
            )
        await refresh_one_health(app_id)
        return MessageResponseDto(
            ok=True,
            message=f"Encerrado(s) PID(s) na porta {port}: {pids}",
            detail={"pids": pids, "port": port},
        )

    if static_dist_dir is not None and static_dist_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(static_dist_dir), html=True), name="ui")

    return app


def bootstrap_registry_from_settings(settings: LocalmanagerSettings, registry: ManagedAppsRegistry) -> None:
    mp = resolve_manifest_path_for_settings(settings)
    registry.reload_from_manifest_file(mp)
