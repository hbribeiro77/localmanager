"""Nome efetivo do arquivo .code-workspace (manifest opcional ou `<id>.code-workspace`)."""

from __future__ import annotations

from backend_package.pydantic_models_api_and_domain import ManagedAppManifestEntry


def effective_code_workspace_relative_path_for_manifest_entry(
    entry: ManagedAppManifestEntry,
) -> str:
    if entry.code_workspace_relative_path:
        return entry.code_workspace_relative_path
    return f"{entry.id}.code-workspace"
