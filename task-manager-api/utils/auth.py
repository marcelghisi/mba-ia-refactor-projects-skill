"""Token assinado com expiração. Substitui o 'fake-jwt-token-<id>' original."""
from functools import wraps

from flask import current_app, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from errors import NaoAutorizadoError

SALT = 'auth-token'


def _serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt=SALT)


def issue_token(user_id: int, secret: str) -> str:
    return _serializer(secret).dumps({'user_id': user_id})


def read_token(token: str, secret: str, max_age: int) -> dict | None:
    try:
        return _serializer(secret).loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


def login_required(view):
    """Guarda opt-in.

    Fica inativa em desenvolvimento para não quebrar o contrato dos endpoints
    existentes, e obrigatória quando ENVIRONMENT=production ou AUTH_REQUIRED=true.
    """
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_app.config['AUTH_REQUIRED']:
            return view(*args, **kwargs)

        header = request.headers.get('Authorization', '')
        token = header[7:] if header.startswith('Bearer ') else ''
        dados = read_token(
            token,
            current_app.config['SECRET_KEY'],
            current_app.config['TOKEN_MAX_AGE'],
        )
        if dados is None:
            raise NaoAutorizadoError('Token inválido ou expirado')
        request.user_id = dados['user_id']
        return view(*args, **kwargs)

    return wrapper
