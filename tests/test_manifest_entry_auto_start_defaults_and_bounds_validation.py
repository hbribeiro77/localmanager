"""Valida defaults e limites dos campos de auto-start no manifesto."""

import pytest
from pydantic import ValidationError

from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry


def _base_entry() -> dict[str, object]:
    return {
        "id": "app_auto",
        "name": "App Auto",
        "cwd": "D:/tmp/app_auto",
        "start_command": "python app.py",
        "check_url": "http://127.0.0.1:5000/",
    }


def test_auto_start_defaults() -> None:
    e = ManagedAppManifestEntry(**_base_entry())
    assert e.auto_start_on_localmanager_boot is False
    assert e.auto_start_order == 100


def test_auto_start_order_accepts_valid_range() -> None:
    e = ManagedAppManifestEntry(
        **_base_entry(),
        auto_start_on_localmanager_boot=True,
        auto_start_order=7,
    )
    assert e.auto_start_on_localmanager_boot is True
    assert e.auto_start_order == 7


def test_auto_start_order_rejects_below_minimum() -> None:
    with pytest.raises(ValidationError, match="greater than or equal to 1"):
        ManagedAppManifestEntry(**_base_entry(), auto_start_order=0)
