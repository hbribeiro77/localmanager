"""Testes da normalização check_url principal vs probe opcional e YAML legado."""

from backend_package.manifest_entry_normalize_primary_url_and_optional_health_probe_url import (
    manifest_entry_normalize_primary_url_and_optional_health_probe_url,
)
from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry


def _entry(**kwargs: object) -> ManagedAppManifestEntry:
    base = dict(
        id="x",
        name="X",
        cwd="/tmp/x",
        start_command="true",
        check_url="http://127.0.0.1:3000/",
    )
    base.update(kwargs)
    return ManagedAppManifestEntry(**base)


def test_new_schema_only_principal_probe_none() -> None:
    primary, probe = manifest_entry_normalize_primary_url_and_optional_health_probe_url(
        _entry(check_url="http://127.0.0.1:5000/")
    )
    assert primary == "http://127.0.0.1:5000/"
    assert probe is None


def test_new_schema_separate_health_probe() -> None:
    primary, probe = manifest_entry_normalize_primary_url_and_optional_health_probe_url(
        _entry(
            check_url="http://127.0.0.1:5000/",
            health_check_url="http://127.0.0.1:5000/static/x.css",
        )
    )
    assert primary == "http://127.0.0.1:5000/"
    assert probe == "http://127.0.0.1:5000/static/x.css"


def test_new_schema_duplicate_probe_dropped() -> None:
    primary, probe = manifest_entry_normalize_primary_url_and_optional_health_probe_url(
        _entry(
            check_url="http://127.0.0.1:5000/",
            health_check_url="http://127.0.0.1:5000/",
        )
    )
    assert primary == "http://127.0.0.1:5000/"
    assert probe is None


def test_legacy_yaml_browser_open_url_swaps_roles() -> None:
    primary, probe = manifest_entry_normalize_primary_url_and_optional_health_probe_url(
        _entry(
            check_url="http://127.0.0.1:5000/static/light.css",
            browser_open_url="http://127.0.0.1:5000/",
        )
    )
    assert primary == "http://127.0.0.1:5000/"
    assert probe == "http://127.0.0.1:5000/static/light.css"


def test_legacy_prefers_explicit_health_when_present() -> None:
    primary, probe = manifest_entry_normalize_primary_url_and_optional_health_probe_url(
        _entry(
            check_url="http://127.0.0.1:5000/ignored-as-probe",
            browser_open_url="http://127.0.0.1:5000/",
            health_check_url="http://127.0.0.1:5000/other-probe",
        )
    )
    assert primary == "http://127.0.0.1:5000/"
    assert probe == "http://127.0.0.1:5000/other-probe"
