"""Ponto de entrada.

Mantém `python app.py` funcionando como antes. A montagem real vive em
`src/app.py:create_app`, para que a aplicação possa ser instanciada em testes
sem subir servidor.
"""
import logging
import secrets

from dotenv import load_dotenv

from src.app import create_app
from src.config.settings import Settings

load_dotenv()

logger = logging.getLogger(__name__)


def _ensure_secret(settings: type[Settings]) -> None:
    """Em produção exige SECRET_KEY. Em dev gera uma efêmera, com aviso."""
    if settings.SECRET_KEY:
        return
    if settings.ENVIRONMENT == "production":
        raise RuntimeError("SECRET_KEY é obrigatória em produção")
    settings.SECRET_KEY = secrets.token_hex(32)
    logger.warning(
        "SECRET_KEY ausente: usando chave efêmera. Sessões não sobrevivem ao restart."
    )


_ensure_secret(Settings)
app = create_app(Settings)


if __name__ == "__main__":
    app.run(host=Settings.HOST, port=Settings.PORT, debug=Settings.DEBUG)
