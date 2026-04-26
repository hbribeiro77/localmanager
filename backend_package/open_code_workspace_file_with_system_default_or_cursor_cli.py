"""Abre um arquivo .code-workspace: no Windows via associação; em outros SOs tenta o binário `cursor`."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def open_code_workspace_file(path: Path) -> None:
    p = path.resolve()
    if sys.platform == "win32":
        os.startfile(str(p))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(  # noqa: S603
            ["cursor", str(p)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
