from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://fincomply:localdev@localhost:5432/fincomply"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # Auth
    jwt_secret: str = "local-dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 8
    auth_mode: str = "mock"  # mock | jwt

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Anthropic
    anthropic_api_key: str = ""
    planner_model: str = "claude-opus-4-5-20251101"
    executor_model: str = "claude-haiku-4-5-20251001"
    evaluator_model: str = "claude-sonnet-4-5-20251001"

    # Voyage (optional — falls back to text search)
    voyage_api_key: str = ""

    # SFTP
    sftp_host: str = "localhost"
    sftp_port: int = 2222
    sftp_user: str = "finra"
    sftp_password: str = "finra"
    sftp_path: str = "/feedback"
    poll_interval_seconds: int = 30

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "fincomply-feedback"

    # Agent loop
    agents_url: str = "http://localhost:8001"
    agent_loop_timeout_seconds: int = 180
    max_agent_loops: int = 3

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
