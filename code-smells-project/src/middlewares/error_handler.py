"""Handler único de erros: loga o traceback, devolve só a mensagem."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from src.errors import AppError

logger = logging.getLogger(__name__)


def register(app) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        logger.info("erro de domínio: %s", error.message)
        return jsonify({"erro": error.message, "sucesso": False}), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return jsonify({
            "erro": error.description or error.name,
            "sucesso": False,
        }), error.code

    @app.errorhandler(Exception)
    def handle_unexpected(error: Exception):
        logger.exception("erro não tratado")
        # O texto da exceção nunca chega ao cliente.
        return jsonify({"erro": "Erro interno", "sucesso": False}), 500
