"""Handler único de erros: loga o traceback, devolve só a mensagem."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from errors import AppError

logger = logging.getLogger(__name__)


def register(app) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        logger.info('erro de domínio: %s', error.message)
        return jsonify({'error': error.message}), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return jsonify({'error': error.description or error.name}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected(error: Exception):
        logger.exception('erro não tratado')
        return jsonify({'error': 'Erro interno'}), 500
