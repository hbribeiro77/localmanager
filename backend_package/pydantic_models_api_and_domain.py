"""Modelos Pydantic para manifesto, estado de processo e respostas da API."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend_package.constants_reserved_ui_manifest_app_ids import (
    RESERVED_LOCALMANAGER_PANEL_APP_ID,
)


class ManagedAppManifestEntry(BaseModel):
    """Uma entrada no arquivo YAML de manifesto."""

    id: str = Field(..., min_length=1, description="Identificador único do app")
    name: str = Field(..., min_length=1)
    cwd: str = Field(..., min_length=1, description="Diretório de trabalho (pasta do projeto)")
    start_command: str = Field(..., min_length=1, description="Comando para subir o app")
    check_url: str = Field(
        ...,
        min_length=1,
        description=(
            "URL principal da app: botão «Abrir URL», porta para «Encerrar na porta». "
            "Health/ping usa health_check_url se definido; senão esta URL."
        ),
    )
    health_check_url: str | None = Field(
        default=None,
        description=(
            "Opcional: só para GET de health/ping/Iniciar/Verificar todos. "
            "Se omitido, usa check_url."
        ),
    )
    env: dict[str, str] = Field(default_factory=dict)
    start_timeout_seconds: float = Field(default=45.0, ge=1.0, le=600.0)
    auto_start_on_localmanager_boot: bool = Field(
        default=False,
        description="Se true, entra na fila de inicialização automática no boot do Localmanager.",
    )
    auto_start_order: int = Field(
        default=100,
        ge=1,
        le=10000,
        description="Ordem da fila de auto-start (menor inicia primeiro).",
    )
    code_workspace_relative_path: str | None = Field(
        default=None,
        description=(
            "Arquivo .code-workspace relativo ao cwd (opcional). "
            "Se omitido, usa `<id>.code-workspace`."
        ),
    )
    browser_open_url: str | None = Field(
        default=None,
        description=(
            "Legado (YAML antigo): se existir com check_url leve, internamente troca papéis "
            "com health_check_url no modelo novo. Preferir check_url principal + health_check_url."
        ),
    )

    @field_validator("id")
    @classmethod
    def id_must_not_be_reserved_panel_row(cls, v: str) -> str:
        if v.strip() == RESERVED_LOCALMANAGER_PANEL_APP_ID:
            raise ValueError(
                f"O ID {RESERVED_LOCALMANAGER_PANEL_APP_ID!r} é reservado para a linha "
                "do próprio Localmanager na interface."
            )
        return v.strip()

    @field_validator("code_workspace_relative_path")
    @classmethod
    def code_workspace_relative_path_must_be_safe_relative(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            return None
        p = Path(s)
        if p.is_absolute():
            raise ValueError(
                "code_workspace_relative_path deve ser relativo ao cwd (sem caminho absoluto)."
            )
        if ".." in p.parts:
            raise ValueError("code_workspace_relative_path não pode conter segmentos '..'.")
        return s

    @field_validator("browser_open_url")
    @classmethod
    def browser_open_url_must_be_http_or_empty(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            return None
        if not (s.startswith("http://") or s.startswith("https://")):
            raise ValueError("browser_open_url deve começar com http:// ou https://")
        return s

    @field_validator("health_check_url")
    @classmethod
    def health_check_url_must_be_http_or_empty(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            return None
        if not (s.startswith("http://") or s.startswith("https://")):
            raise ValueError("health_check_url deve começar com http:// ou https://")
        return s

    @field_validator("check_url")
    @classmethod
    def check_url_must_be_http(cls, v: str) -> str:
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("check_url deve começar com http:// ou https://")
        return v


class ManagedAppManifestFileRoot(BaseModel):
    """Raiz do YAML: lista de apps."""

    apps: list[ManagedAppManifestEntry]


class ProcessRuntimeStateEnum(str, Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


class HealthStatusEnum(str, Enum):
    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"
    CHECKING = "checking"


class ManagedAppRuntimeState(BaseModel):
    """Estado em memória de um app gerenciado."""

    id: str
    name: str
    cwd: str
    start_command: str
    check_url: str
    health_check_url: str | None = None
    code_workspace_relative_path: str
    start_timeout_seconds: float = 45.0
    auto_start_on_localmanager_boot: bool = False
    auto_start_order: int = 100
    env: dict[str, str] = Field(default_factory=dict)
    process_state: ProcessRuntimeStateEnum = ProcessRuntimeStateEnum.STOPPED
    health: HealthStatusEnum = HealthStatusEnum.UNKNOWN
    pid: int | None = None
    last_error: str | None = None
    last_http_status: int | None = None
    last_health_latency_ms: float | None = None
    last_health_checked_at_iso: str | None = None
    log_tail_lines: list[str] = Field(default_factory=list)


class ManagedAppResponseDto(BaseModel):
    """DTO retornado pelo GET /api/apps."""

    id: str
    name: str
    cwd: str
    start_command: str
    check_url: str
    health_check_url: str | None = None
    code_workspace_relative_path: str
    cursor_workspace_exists: bool = False
    start_timeout_seconds: float = 45.0
    auto_start_on_localmanager_boot: bool = False
    auto_start_order: int = 100
    process_state: ProcessRuntimeStateEnum
    health: HealthStatusEnum
    pid: int | None = None
    check_url_tcp_port: int | None = None
    listeners_on_check_port_pids: list[int] = Field(default_factory=list)
    process_rss_bytes: int | None = None
    process_cpu_percent: float | None = Field(
        default=None,
        description=(
            "% de CPU do processo (PID gerenciado). Primeira amostragem pode ser 0; "
            "valores seguintes comparativos ao ciclo anterior (psutil)."
        ),
    )

    last_error: str | None = None
    last_http_status: int | None = None
    last_health_latency_ms: float | None = None
    last_health_checked_at_iso: str | None = None
    log_tail_lines: list[str] = Field(default_factory=list)

    @classmethod
    def from_runtime(cls, s: ManagedAppRuntimeState) -> ManagedAppResponseDto:
        return cls(
            id=s.id,
            name=s.name,
            cwd=s.cwd,
            start_command=s.start_command,
            check_url=s.check_url,
            health_check_url=s.health_check_url,
            code_workspace_relative_path=s.code_workspace_relative_path,
            cursor_workspace_exists=False,
            start_timeout_seconds=s.start_timeout_seconds,
            auto_start_on_localmanager_boot=s.auto_start_on_localmanager_boot,
            auto_start_order=s.auto_start_order,
            process_state=s.process_state,
            health=s.health,
            pid=s.pid,
            last_error=s.last_error,
            last_http_status=s.last_http_status,
            last_health_latency_ms=s.last_health_latency_ms,
            last_health_checked_at_iso=s.last_health_checked_at_iso,
            log_tail_lines=list(s.log_tail_lines),
        )


class MessageResponseDto(BaseModel):
    ok: bool
    message: str
    detail: dict[str, Any] | None = None


class ManifestFileOverviewResponseDto(BaseModel):
    """Conteúdo atual do arquivo de manifesto no disco (sem estado de processo)."""

    manifest_path: str
    apps: list[ManagedAppManifestEntry]
