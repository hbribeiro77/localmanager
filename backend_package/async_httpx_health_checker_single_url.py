"""Health check HTTP assíncrono com httpx."""

from __future__ import annotations

import time
from datetime import datetime, timezone

import httpx

from backend_package.pydantic_models_api_and_domain import HealthStatusEnum


async def check_url_http_get_health(
    url: str,
    timeout_seconds: float = 5.0,
) -> tuple[HealthStatusEnum, int | None, float | None, str | None]:
    """
    Retorna (health, status_code, latency_ms, error_message).
    ONLINE se status 2xx ou 3xx; OFFLINE em timeout/erro/4xx/5xx opcionalmente.
    """
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=True,
        ) as client:
            resp = await client.get(url)
    except Exception as e:
        return HealthStatusEnum.OFFLINE, None, None, str(e)

    latency_ms = (time.perf_counter() - started) * 1000.0
    code = resp.status_code
    if 200 <= code < 400:
        return HealthStatusEnum.ONLINE, code, latency_ms, None
    # Servidor respondeu na porta (ex.: Flask com auth, API protegida sem cookie).
    if code in (401, 403):
        return HealthStatusEnum.ONLINE, code, latency_ms, None
    return HealthStatusEnum.OFFLINE, code, latency_ms, f"HTTP {code}"


def utc_now_iso_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
