"""Testes do resolvedor seguro de caminho do arquivo .code-workspace."""

from pathlib import Path

from backend_package.code_workspace_resolve_safe_file_path_under_project_cwd import (
    resolve_safe_code_workspace_file_path,
)


def test_resolve_inside_project(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "x.code-workspace").write_text("{}", encoding="utf-8")
    p = resolve_safe_code_workspace_file_path(str(root), "x.code-workspace")
    assert p is not None
    assert p.is_file()


def test_resolve_rejects_parent_traversal(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    assert resolve_safe_code_workspace_file_path(str(root), "..\\x.code-workspace") is None


def test_resolve_rejects_absolute_relative_string(tmp_path: Path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    assert resolve_safe_code_workspace_file_path(str(root), "C:/other/x.code-workspace") is None
