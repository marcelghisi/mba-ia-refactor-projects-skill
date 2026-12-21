"""Composition root. Monta config, banco, blueprints e handlers."""
import logging
import secrets

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS

from config.settings import Settings
from database import db
from middlewares.error_handler import register as register_error_handlers
from routes.report_routes import report_bp
from routes.task_routes import task_bp
from routes.user_routes import user_bp
from utils.time import utcnow

load_dotenv()

APP_VERSION = '1.0'
logger = logging.getLogger(__name__)


def _ensure_secret(settings) -> None:
    if settings.SECRET_KEY:
        return
    if settings.ENVIRONMENT == 'production':
        raise RuntimeError('SECRET_KEY é obrigatória em produção')
    settings.SECRET_KEY = secrets.token_hex(32)
    logger.warning(
        'SECRET_KEY ausente: usando chave efêmera. Tokens não sobrevivem ao restart.'
    )


def create_app(settings=None) -> Flask:
    settings = settings or Settings
    _ensure_secret(settings)

    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=settings.DATABASE_URI,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY=settings.SECRET_KEY,
        AUTH_REQUIRED=settings.AUTH_REQUIRED,
        TOKEN_MAX_AGE=settings.TOKEN_MAX_AGE,
        DEBUG=settings.DEBUG,
        APP_VERSION=APP_VERSION,
    )

    logging.basicConfig(
        level=logging.DEBUG if settings.DEBUG else logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s %(message)s',
    )

    if settings.CORS_ORIGINS:
        CORS(app, origins=settings.CORS_ORIGINS)

    db.init_app(app)
    app.register_blueprint(task_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(report_bp)
    register_error_handlers(app)

    @app.route('/health')
    def health():
        return jsonify({'status': 'ok', 'timestamp': str(utcnow())})

    @app.route('/')
    def index():
        return jsonify({'message': 'Task Manager API', 'version': APP_VERSION})

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == '__main__':
    app.run(host=Settings.HOST, port=Settings.PORT, debug=Settings.DEBUG)
