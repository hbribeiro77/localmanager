"""Ponto de entrada: uvicorn + bootstrap do manifesto."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import uvicorn

from backend_package.fastapi_application_factory_with_api_routes_and_static_ui import (
    bootstrap_registry_from_settings,
    create_fastapi_application,
)
from backend_package.in_memory_managed_apps_registry_singleton import ManagedAppsRegistry
from backend_package.settings_environment_variables_pydantic import get_settings
from backend_package.windows_process_manager_start_stop_logs import WindowsProcessManagerController
from backend_package.yaml_manifest_loader_validates_unique_ids import ManifestLoadError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    repo_root = Path(__file__).resolve().parent
    # Manifesto e .env são relativos ao cwd; ao iniciar via bat/cmd oculto o cwd pode ser System32 etc.
    os.chdir(repo_root)

    settings = get_settings()
    dist_dir = repo_root / "frontend_browser_dashboard_vite_react" / "dist"

    registry = ManagedAppsRegistry()
    try:
        bootstrap_registry_from_settings(settings, registry)
    except ManifestLoadError as e:
        logger.warning("Manifesto inicial não carregado: %s", e.message)

    pm = WindowsProcessManagerController()
    app = create_fastapi_application(settings, registry, pm, dist_dir)

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
