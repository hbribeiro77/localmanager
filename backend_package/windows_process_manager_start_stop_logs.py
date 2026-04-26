"""Gerencia subprocessos no Windows: iniciar, parar árvore de processos, buffer de logs."""

from __future__ import annotations

import asyncio
import logging
import os
import queue
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path

from backend_package.pydantic_models_api_and_domain import (
    ManagedAppRuntimeState,
    ProcessRuntimeStateEnum,
)

logger = logging.getLogger(__name__)

_LOG_TAIL_MAX_LINES = 80


class WindowsProcessManagerController:
    """Controla um único subprocesso por app (PID armazenado no estado)."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def start_app(self, state: ManagedAppRuntimeState) -> None:
        async with self._lock:
            if state.pid is not None and _process_exists(state.pid):
                state.process_state = ProcessRuntimeStateEnum.RUNNING
                state.last_error = None
                return

            state.process_state = ProcessRuntimeStateEnum.STARTING
            state.last_error = None
            state.log_tail_lines.clear()

            cwd = Path(state.cwd)
            env = {**dict(os.environ), **state.env}

            popen_kwargs: dict = {
                "cwd": str(cwd),
                "env": env,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "shell": True,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
            }

            try:
                proc = subprocess.Popen(state.start_command, **popen_kwargs)
            except Exception as e:
                state.process_state = ProcessRuntimeStateEnum.ERROR
                state.last_error = f"Falha ao iniciar: {e}"
                logger.exception("start_app Popen failed")
                return

            state.pid = proc.pid
            state.process_state = ProcessRuntimeStateEnum.RUNNING

            log_q: queue.Queue[str | None] = queue.Queue()

            def reader() -> None:
                assert proc.stdout is not None
                try:
                    for line in iter(proc.stdout.readline, ""):
                        if not line:
                            break
                        log_q.put(line.rstrip("\n\r"))
                finally:
                    log_q.put(None)

            t = threading.Thread(target=reader, daemon=True)
            t.start()

            def pump() -> None:
                buffer: deque[str] = deque(maxlen=_LOG_TAIL_MAX_LINES)
                while True:
                    item = log_q.get()
                    if item is None:
                        break
                    buffer.append(item)
                    state.log_tail_lines = list(buffer)

            threading.Thread(target=pump, daemon=True).start()

    async def stop_app(self, state: ManagedAppRuntimeState) -> None:
        async with self._lock:
            pid = state.pid
            if pid is None:
                state.process_state = ProcessRuntimeStateEnum.STOPPED
                return

            state.process_state = ProcessRuntimeStateEnum.STOPPING
            state.last_error = None

            try:
                if sys.platform == "win32":
                    subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/F"],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                else:
                    subprocess.run(["kill", "-TERM", "-%d" % pid], capture_output=True, check=False)
            except Exception as e:
                state.last_error = f"Falha ao encerrar: {e}"

            state.pid = None
            state.process_state = ProcessRuntimeStateEnum.STOPPED


def _process_exists(pid: int) -> bool:
    """Verifica se existe processo com PID (Windows)."""
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True,
                text=True,
                check=False,
            )
            return str(pid) in (out.stdout or "")
        except Exception:
            return False
    try:
        import os

        os.kill(pid, 0)
    except OSError:
        return False
    else:
        return True
