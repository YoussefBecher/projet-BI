"""Configuration de l'application (variables d'environnement / fichier .env)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "API Ventes BI"
    app_version: str = "1.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    # XAMPP / MariaDB : utilisateur root sans mot de passe par défaut.
    database_url: str = "mysql+pymysql://root:@127.0.0.1:3306/dw_ventes?charset=utf8mb4"

    # Si défini, toutes les routes /api/v1 exigent l'en-tête X-API-Key.
    api_key: str | None = None

    # Objectif mensuel de chiffre d'affaires (TND), valeur par défaut du tableau de bord.
    # Les données sources ne contiennent aucun objectif : à adapter à l'activité.
    objectif_mensuel: float = Field(default=130_000, ge=0)

    # Logo du rapport PDF (PNG ou JPG). Vide : logo « V » par défaut.
    logo_path: str | None = None

    # Seuils des alertes (en %). Baisse mensuelle : attention / critique ; objectif : critique.
    alerte_baisse_attention_pct: float = Field(default=10, ge=0, le=100)
    alerte_baisse_critique_pct: float = Field(default=25, ge=0, le=100)
    alerte_objectif_critique_pct: float = Field(default=80, ge=0, le=100)

    # Liste JSON, ex. CORS_ORIGINS=["http://localhost:3000"]
    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
