"""URL usada nos GET de health/ping: override opcional ou URL principal."""

from __future__ import annotations

from backend_package.pydantic_models_api_and_domain import ManagedAppRuntimeState


def effective_health_probe_http_get_url(state: ManagedAppRuntimeState) -> str:
    """GET de monitorização (não é a URL «Abrir URL», exceto quando não há override)."""
    if state.health_check_url:
        return state.health_check_url
    return state.check_url
