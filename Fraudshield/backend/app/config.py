"""Configuration centralisée de l'application FraudShield via variables d'environnement."""
import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

DEFAULT_SQLITE_PATH = BACKEND_DIR / "fraudshield.db"


class Settings:
    def __init__(self) -> None:
        raw_db = os.getenv("DATABASE_URL", "").strip()
        self.database_url: str = raw_db or f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"
        self.jwt_secret_key: str = os.getenv(
            "JWT_SECRET_KEY",
            "fraudshield-dev-secret-change-in-production-min-32-chars",
        )
        self.jwt_algorithm: str = "HS256"
        self.jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
        self.admin_email: str = os.getenv("ADMIN_EMAIL", "admin@fraudshield.local").strip().lower()
        self.admin_password: str = os.getenv("ADMIN_PASSWORD", "FraudShield!Admin2026")
        self.admin_name: str = os.getenv("ADMIN_NAME", "Administrateur Principal")
        self.allow_public_registration: bool = (
            os.getenv("ALLOW_PUBLIC_REGISTRATION", "false").strip().lower() in ("1", "true", "yes")
        )
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        self.cors_origins: list[str] = [o.strip() for o in raw_origins.split(",") if o.strip()]
        self.rate_limit_auth_max: int = int(os.getenv("RATE_LIMIT_AUTH_MAX", "20"))
        self.rate_limit_api_max: int = int(os.getenv("RATE_LIMIT_API_MAX", "300"))
        self.rate_limit_window_sec: int = int(os.getenv("RATE_LIMIT_WINDOW_SEC", "60"))


settings = Settings()

