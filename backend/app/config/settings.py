import os
import secrets
from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ARES AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    REQUIRE_AUTH: bool = False
    OPERATOR_USERNAME: str = "commander"
    OPERATOR_PASSWORD_HASH: str = ""

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'ares_ai.db').as_posix()}"

    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    PROCESSED_DIR: str = str(BASE_DIR / "processed")
    MAX_UPLOAD_SIZE_MB: int = 100

    YOLO_MODEL_PATH: str = "yolov8n.onnx"
    YOLO_CONFIDENCE_THRESHOLD: float = 0.30
    DAMAGE_MODEL_PATH: str = ""

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    GOOGLE_MAPS_API_KEY: str = ""

    EARTH_ENGINE_ENABLED: bool = False
    GOOGLE_CLOUD_PROJECT: str = ""
    GOOGLE_APPLICATION_CREDENTIALS: str = ""

    OPENWEATHER_API_KEY: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def processed_path(self) -> Path:
        p = Path(self.PROCESSED_DIR)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
os.makedirs(settings.upload_path, exist_ok=True)
os.makedirs(settings.processed_path, exist_ok=True)
