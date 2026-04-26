"""Testes do snapshot RSS/CPU via psutil."""

import os

from backend_package.process_pid_metrics_psutil_resident_memory_bytes_and_cpu_percent_windows_compatible import (
    snapshot_process_resident_memory_bytes_and_cpu_percent_optional,
)


def test_current_process_returns_positive_rss() -> None:
    rss, cpu = snapshot_process_resident_memory_bytes_and_cpu_percent_optional(
        os.getpid()
    )
    assert rss is not None and rss > 0
    assert cpu is not None


def test_none_pid_returns_none_tuple() -> None:
    assert snapshot_process_resident_memory_bytes_and_cpu_percent_optional(
        None
    ) == (None, None)


def test_invalid_pid_returns_none_tuple() -> None:
    rss, cpu = snapshot_process_resident_memory_bytes_and_cpu_percent_optional(
        2_147_483_647
    )
    assert rss is None and cpu is None
