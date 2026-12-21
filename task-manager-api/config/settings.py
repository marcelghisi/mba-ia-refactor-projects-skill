"""Configuração da aplicação, lida do ambiente."""
import os


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Settings:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    ENVIRONMENT = os.environ.get("ENVIRONMENT", "development")
    DEBUG = _bool("DEBUG", False)
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = _int("PORT", 5000)
    DATABASE_URI = os.environ.get("DATABASE_URI", "sqlite:///tasks.db")

    # Em produção a autorização é obrigatória; em dev fica desligada para não
    # quebrar o contrato dos endpoints existentes.
    AUTH_REQUIRED = _bool("AUTH_REQUIRED", ENVIRONMENT == "production")
    TOKEN_MAX_AGE = _int("TOKEN_MAX_AGE", 86_400)

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get("CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]

    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = _int("SMTP_PORT", 587)
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")

    # Paginação
    PAGINA_PADRAO = 50
    PAGINA_MAXIMA = 200

    # Domínio
    VALID_STATUSES = ("pending", "in_progress", "done", "cancelled")
    VALID_ROLES = ("user", "admin", "manager")
    MIN_TITLE_LENGTH = 3
    MAX_TITLE_LENGTH = 200
    MIN_PASSWORD_LENGTH = 8
    DEFAULT_PRIORITY = 3
    DEFAULT_COLOR = "#000000"
    PRIORITY_MIN = 1
    PRIORITY_MAX = 5

    @classmethod
    def validate(cls) -> None:
        if not cls.SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY não definida. Copie .env.example para .env e defina um valor."
            )
