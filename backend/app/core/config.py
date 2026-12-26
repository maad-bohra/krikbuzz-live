from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    frontend_url: str = "http://localhost:5173"
    environment: str = "development"
    groq_api_key: str = ""  # empty means AI is off and every feature uses its fallback
    groq_model: str = "openai/gpt-oss-20b"
    ai_commentary_mode: str = "important"  # "important" = wickets and boundaries, "all" = every ball
    run_simulator: bool = False  # true runs the simulator inside the API process
    simulator_interval: float = 3.0
    single_instance: bool = False  # true: one process does everything, so skip Redis locks and pub/sub
    vapid_public_key: str = ""  # both empty means push notifications are off
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@example.com"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Neon gives postgresql:// URLs; SQLAlchemy needs the driver name."""
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value


settings = Settings()
