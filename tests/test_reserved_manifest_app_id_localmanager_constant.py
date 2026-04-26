"""ID reservado localmanager não pode aparecer no manifesto."""

import pytest
from pydantic import ValidationError

from backend_package.constants_reserved_ui_manifest_app_ids import (
    RESERVED_LOCALMANAGER_PANEL_APP_ID,
)
from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry


def test_manifest_entry_rejects_reserved_id() -> None:
    with pytest.raises(ValidationError):
        ManagedAppManifestEntry(
            id=RESERVED_LOCALMANAGER_PANEL_APP_ID,
            name="X",
            cwd="C:/",
            start_command="x",
            check_url="http://127.0.0.1:1",
        )
