from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    database_path: str = "data/routewise.db"
    frontend_origin: str = "http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_database_path(self) -> Path:
        configured_path = Path(self.database_path)
        if not configured_path.is_absolute():
            configured_path = BACKEND_DIR / configured_path
        return configured_path.resolve()


settings = Settings()
