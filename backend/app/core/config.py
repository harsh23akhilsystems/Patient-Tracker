"""Application configuration, loaded from environment variables / backend/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    mongodb_uri: str = "mongodb://127.0.0.1:27018"
    mongodb_db: str = "patient_tracker"

    jwt_secret: SecretStr
    jwt_ttl_minutes: int = Field(480, gt=0)

    demo_mode: bool = False
    demo_password: SecretStr | None = None

    osrm_base_url: str = "https://router.project-osrm.org"
    osrm_timeout_seconds: float = Field(6, gt=0)
    osrm_min_interval_seconds: float = Field(1.0, ge=0)

    tracking_max_minutes: int = Field(120, gt=0)
    location_stale_seconds: int = Field(90, gt=0)
    low_accuracy_meters: float = Field(1000, gt=0)
    route_refresh_seconds: int = Field(60, gt=0)
    route_refresh_meters: float = Field(75, ge=0)
    route_max_age_seconds: int = Field(300, gt=0)

    arriving_soon_minutes: float = Field(10, gt=0)
    delay_grace_minutes: float = Field(5, ge=0)
    consultation_minutes: float = Field(15, gt=0)
    consider_next_gap_minutes: float = Field(10, gt=0)
    arrival_radius_meters: float = Field(150, gt=0)

    # Written by scripts/share.sh while the app has a public address.
    public_url_file: Path = BACKEND_DIR / ".public_url"

    log_level: str = "INFO"
    cors_origins: str = ""

    @field_validator("jwt_secret")
    @classmethod
    def _strong_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters; run scripts/setup.sh")
        return value

    def public_url(self) -> str | None:
        try:
            url = self.public_url_file.read_text().strip()
        except OSError:
            return None
        return url if url.startswith("https://") else None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
