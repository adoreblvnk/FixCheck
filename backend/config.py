from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "FixCheck API"
    app_env: str = "development"

    # Adaption Labs
    adaption_api_key: str = ""
    adaption_base_url: str = "https://api.prod.adaptionlabs.ai/api/v1"
    adaption_model: str = "gemma-3-4b-it"

    # Exa Search
    exa_api_key: str = ""

    # x402 Agentic Payments
    evm_private_key: str = ""
    evm_address: str = "0x000000000000000000000000000000000000dEaD"
    facilitator_url: str = "https://x402.org/facilitator"
    x402_network: str = "base-sepolia"
    x402_asset: str = "USDC"

    # Hebbian-Robotics/rua (SO-101)
    hebbian_rua_server_url: str = "http://127.0.0.1:8792"
    hebbian_rua_viewer_url: str = "http://127.0.0.1:8793/viewer/"
    hebbian_media_server: str = "http://127.0.0.1:8781"

    # Persistence
    tickets_db_path: Path = Path("backend/data/tickets.json")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
