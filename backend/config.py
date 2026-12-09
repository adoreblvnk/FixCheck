from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


REQUIRED_ENV_KEYS = (
    ("ADAPTION_API_KEY", "adaption_api_key"),
    ("EXA_API_KEY", "exa_api_key"),
    ("GEMINI_API_KEY", "gemini_api_key"),
)


class Settings(BaseSettings):
    app_name: str = "FixCheck"
    app_env: str = "development"

    # Adaption Labs (vision + fault diagnosis)
    adaption_api_key: str = ""
    adaption_base_url: str = "https://api.prod.adaptionlabs.ai/api/v1"
    adaption_model: str = "gemma-4-31b-it"

    # Gemini (audio transcription + rua agent)
    gemini_api_key: str = ""
    gemini_transcription_model: str = "gemini-3.5-flash-lite"
    gemini_agent_model: str = "gemini-3.5-flash-lite"

    # Exa Search (service manuals + replacement parts)
    exa_api_key: str = ""

    # Hebbian-Robotics/rua (SO-101)
    hebbian_rua_server_url: str = "http://127.0.0.1:8792"
    hebbian_rua_viewer_url: str = "http://127.0.0.1:8793/viewer/"
    hebbian_media_server: str = "http://127.0.0.1:8781"
    sim_control_url: str = "http://127.0.0.1:8794"

    # Persistence & artifacts
    tickets_db_path: Path = Field(default=Path("backend/data/tickets.db"))
    uploads_dir: Path = Field(default=Path("backend/data/uploads"))
    traces_dir: Path = Field(default=Path("backend/data/traces"))
    samples_dir: Path = Field(default=Path("samples/laptop"))

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def validate_required_keys(self) -> None:
        missing = [
            env_name
            for env_name, attr_name in REQUIRED_ENV_KEYS
            if not getattr(self, attr_name, "").strip()
        ]
        if missing:
            raise RuntimeError(
                f"Missing required environment variables: {', '.join(missing)}. "
                "Set them in .env before starting FixCheck."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
