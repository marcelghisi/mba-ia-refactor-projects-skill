"""Configuração da aplicação, lida do ambiente com defaults seguros."""
import os


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Settings:
    """Uma instância por processo. Nenhum segredo vive no código."""

    SECRET_KEY = os.environ.get("SECRET_KEY")
    DEBUG = _bool("DEBUG", False)
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = _int("PORT", 5000)
    DATABASE_PATH = os.environ.get("DATABASE_PATH", "loja.db")
    ENVIRONMENT = os.environ.get("ENVIRONMENT", "development")

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get("CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]

    # Regras de desconto — antes eram literais soltos em models.py
    DESCONTO_ALTO = 10_000
    DESCONTO_MEDIO = 5_000
    DESCONTO_BAIXO = 1_000
    TAXA_DESCONTO_ALTO = 0.10
    TAXA_DESCONTO_MEDIO = 0.05
    TAXA_DESCONTO_BAIXO = 0.02

    # Paginação
    PAGINA_PADRAO = 50
    PAGINA_MAXIMA = 200

    # Domínio
    CATEGORIAS_VALIDAS = (
        "informatica", "moveis", "vestuario", "geral", "eletronicos", "livros",
    )
    STATUS_PEDIDO_VALIDOS = ("pendente", "aprovado", "enviado", "entregue", "cancelado")

    @classmethod
    def validate(cls) -> None:
        if not cls.SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY não definida. Copie .env.example para .env e defina um valor."
            )
