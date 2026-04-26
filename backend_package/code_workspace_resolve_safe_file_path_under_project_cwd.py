"""Resolve caminho absoluto de arquivo .code-workspace sob cwd, bloqueando path traversal."""

from __future__ import annotations

from pathlib import Path


def resolve_safe_code_workspace_file_path(cwd_str: str, relative: str) -> Path | None:
    """Junta cwd + relativo com resolve(); retorna None se cwd inválido ou caminho escapa do cwd."""
    try:
        root = Path(cwd_str).expanduser().resolve()
    except (OSError, RuntimeError):
        return None

    rel = Path(relative)
    if rel.is_absolute():
        return None
    if ".." in rel.parts:
        return None

    try:
        candidate = (root / rel).resolve()
    except (OSError, RuntimeError):
        return None

    try:
        candidate.relative_to(root)
    except ValueError:
        return None

    return candidate
