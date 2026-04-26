"""Resolve PIDs que estão em LISTENING na porta TCP (Windows, netstat -ano)."""

from __future__ import annotations

import subprocess
import sys


def windows_netstat_find_listen_process_ids_for_tcp_port(port: int) -> list[int]:
    """Retorna PIDs únicos ouvindo na porta TCP informada."""
    if sys.platform != "win32":
        return []
    try:
        completed = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except Exception:
        return []

    text = completed.stdout or ""
    seen: set[int] = set()
    for raw in text.splitlines():
        line = raw.strip()
        if "LISTENING" not in line.upper():
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        local_addr = parts[1]
        if ":" not in local_addr:
            continue
        _, _, port_part = local_addr.rpartition(":")
        try:
            port_num = int(port_part)
        except ValueError:
            continue
        if port_num != port:
            continue
        try:
            pid = int(parts[-1])
        except ValueError:
            continue
        seen.add(pid)
    return sorted(seen)
