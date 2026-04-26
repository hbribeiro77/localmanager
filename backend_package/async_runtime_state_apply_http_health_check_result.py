"""Aplica resultado do GET de health em ManagedAppRuntimeState (sem registry)."""

from __future__ import annotations

from backend_package.async_httpx_health_checker_single_url import (
    check_url_http_get_health,
    utc_now_iso_timestamp,
)
from backend_package.pydantic_models_api_and_domain import (
    HealthStatusEnum,
    ManagedAppRuntimeState,
)
from backend_package.runtime_resolve_effective_health_probe_http_url_from_managed_app_state import (
    effective_health_probe_http_get_url,
)


async def apply_async_http_health_check_to_runtime_state(
    state: ManagedAppRuntimeState,
) -> None:
    state.health = HealthStatusEnum.CHECKING
    probe = effective_health_probe_http_get_url(state)
    h, code, lat, err = await check_url_http_get_health(probe)
    state.health = h
    state.last_http_status = code
    state.last_health_latency_ms = lat
    state.last_health_checked_at_iso = utc_now_iso_timestamp()
    if err:
        state.last_error = err
