"""Extrai porta TCP numérica de URLs http(s) para resolver listeners no SO."""

from __future__ import annotations

from urllib.parse import urlparse


def extract_tcp_port_number_from_http_url(url: str) -> int | None:
    """Retorna a porta TCP da URL ou o padrão do scheme (80/443). None se não for HTTP(S)."""
    try:
        u = urlparse(url.strip())
    except Exception:
        return None
    if u.scheme not in ("http", "https"):
        return None
    if u.port is not None:
        return int(u.port)
    if u.scheme == "https":
        return 443
    return 80
