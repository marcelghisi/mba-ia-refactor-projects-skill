"""Composition root: monta config, banco, rotas e handlers.

Nada aqui é importado pelo domínio. É o único lugar que conhece todas as peças.
"""
import logging

from flask import Flask
from flask_cors import CORS

from src.config.settings import Settings
from src.database import connection
from src.middlewares import error_handler
from src.views.routes import api

APP_VERSION = "1.0.0"


def create_app(settings: type[Settings] | None = None) -> Flask:
    settings = settings or Settings
    settings.validate()

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.SECRET_KEY,
        DEBUG=settings.DEBUG,
        DATABASE_PATH=settings.DATABASE_PATH,
        APP_VERSION=APP_VERSION,
        ENVIRONMENT=settings.ENVIRONMENT,
    )

    logging.basicConfig(
        level=logging.DEBUG if settings.DEBUG else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    if settings.CORS_ORIGINS:
        CORS(app, origins=settings.CORS_ORIGINS)

    connection.init_app(app)
    app.register_blueprint(api)
    error_handler.register(app)

    return app
