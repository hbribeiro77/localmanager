"""Normaliza URL principal (Abrir URL) e probe opcional de health a partir do manifesto."""

from __future__ import annotations

from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry


def manifest_entry_normalize_primary_url_and_optional_health_probe_url(
    entry: ManagedAppManifestEntry,
) -> tuple[str, str | None]:
    """
    Retorna (url_principal, health_probe_se_diferente).

    Esquema novo: check_url = principal; health_check_url opcional só para GET de monitorização.

    Legado YAML com browser_open_url: antigo check_url costumava ser o probe leve,
    browser_open_url a UI — aqui invertemos para o modelo interno acima.
    """
    if entry.browser_open_url:
        primary = entry.browser_open_url.strip()
        probe_raw = (
            entry.health_check_url if entry.health_check_url is not None else entry.check_url
        )
        probe = probe_raw.strip()
    else:
        primary = entry.check_url.strip()
        probe = entry.health_check_url.strip() if entry.health_check_url else None

    if probe == primary:
        probe = None
    return primary, probe
