"""RSS (bytes) e uso de CPU do processo via psutil (Windows e outros SO)."""

from __future__ import annotations

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


def snapshot_process_resident_memory_bytes_and_cpu_percent_optional(
    pid: int | None,
) -> tuple[int | None, float | None]:
    """
    RSS atual e cpu_percent não bloqueante (interval=None).

    Na primeira chamada por PID, cpu_percent costuma devolver 0.0 até haver uma
    segunda medição para comparar (comportamento do psutil).
    """
    if pid is None:
        return None, None
    if psutil is None:  # pragma: no cover
        return None, None
    try:
        proc = psutil.Process(pid)
        rss = int(proc.memory_info().rss)
        cpu = float(proc.cpu_percent(interval=None))
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return None, None
    return rss, cpu
