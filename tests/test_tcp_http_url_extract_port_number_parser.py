"""Testes do parser de porta em URLs HTTP."""

from backend_package.tcp_http_url_extract_port_number_parser import (
    extract_tcp_port_number_from_http_url,
)


def test_explicit_port() -> None:
    assert extract_tcp_port_number_from_http_url("http://localhost:3050/") == 3050


def test_default_http_port() -> None:
    assert extract_tcp_port_number_from_http_url("http://example.com/path") == 80


def test_default_https_port() -> None:
    assert extract_tcp_port_number_from_http_url("https://example.com/") == 443


def test_127_with_port() -> None:
    assert extract_tcp_port_number_from_http_url("http://127.0.0.1:5000/token") == 5000
