"""Variáveis de ambiente para host, porta e caminho do manifesto."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class LocalmanagerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LOCALMANAGER_", env_file=".env", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8787
    manifest_path: Path = Path("local-apps-manifest.yaml")


def get_settings() -> LocalmanagerSettings:
    return LocalmanagerSettings()
