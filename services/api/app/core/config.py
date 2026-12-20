from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_auth_token: str = ""

    database_url: str = f"sqlite:///{REPO_ROOT / 'data' / 'library.sqlite3'}"
    asset_root: Path = REPO_ROOT / "data" / "assets"
    temp_root: Path = REPO_ROOT / "data" / "temp"

    ai_provider: str = "mock"  # mock | ollama | openai_compatible
    ai_base_url: str = "http://127.0.0.1:11434"
    ai_api_key: str = ""
    ai_model: str = "qwen3.5:4b"

    stt_provider: str = "mock"  # mock | mlx_whisper | parakeet_mlx | groq
    stt_model: str = "mlx-community/whisper-large-v3-turbo"
    stt_api_key: str = ""

    max_video_seconds: int = 900
    max_upload_mb: int = 500
    max_frames_per_item: int = 12
    max_concurrent_jobs: int = 1

    capture_relay_url: str = ""
    capture_relay_token: str = ""

    telegram_bot_token: str = ""
    telegram_allowed_chat_id: str = ""

    def ensure_dirs(self) -> None:
        self.asset_root.mkdir(parents=True, exist_ok=True)
        for sub in ("originals", "thumbnails", "keyframes", "audio", "uploads", "generated", "exports"):
            (self.asset_root / sub).mkdir(parents=True, exist_ok=True)
        self.temp_root.mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite:///"):
            db_path = Path(self.database_url.removeprefix("sqlite:///"))
            if not db_path.is_absolute():
                db_path = REPO_ROOT / db_path
            db_path.parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
