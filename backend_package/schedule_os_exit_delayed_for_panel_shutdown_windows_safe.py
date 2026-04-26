"""Agenda encerramento do processo Python após responder ao cliente (_shutdown via UI)."""

from __future__ import annotations

import logging
import os
import threading
import time

logger = logging.getLogger(__name__)


def schedule_delayed_os_exit_for_localmanager_shutdown(delay_seconds: float = 0.4) -> None:
    """Encerra o processo atual após um curto atraso para o cliente receber HTTP 200."""

    def _run() -> None:
        time.sleep(delay_seconds)
        logger.info("Encerrando processo Localmanager (solicitado pela UI).")
        os._exit(0)

    threading.Thread(target=_run, daemon=True).start()
