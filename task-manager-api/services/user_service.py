"""Regras de usuário: criação, atualização, exclusão e login."""
from sqlalchemy.orm import joinedload

from config.settings import Settings
from database import db
from errors import ConflitoError, NaoAutorizadoError, NaoEncontradoError, ValidacaoError
from models.task import Task
from models.user import User
from schemas import validators


def listar(limit: int, offset: int) -> list[dict]:
    usuarios = (
        User.query
        .options(joinedload(User.tasks))
        .order_by(User.id)
        .limit(limit)
        .offset(offset)
        .all()
    )
    return [
        {**usuario.to_dict(), 'task_count': len(usuario.tasks)}
        for usuario in usuarios
    ]


def obter(user_id: int) -> User:
    usuario = db.session.get(User, user_id)
    if usuario is None:
        raise NaoEncontradoError('Usuário não encontrado')
    return usuario


def obter_com_tasks(user_id: int) -> dict:
    usuario = obter(user_id)
    return {**usuario.to_dict(), 'tasks': [t.to_dict() for t in usuario.tasks]}


def criar(payload: dict) -> User:
    dados = validators.user(payload)
    if User.query.filter_by(email=dados['email']).first():
        raise ConflitoError('Email já cadastrado')

    usuario = User()
    usuario.name = dados['name']
    usuario.email = dados['email']
    usuario.role = dados['role']
    usuario.set_password(dados['password'])

    db.session.add(usuario)
    db.session.commit()
    return usuario


def atualizar(user_id: int, payload: dict) -> User:
    usuario = obter(user_id)
    dados = validators.user(payload, parcial=True)

    email = dados.get('email')
    if email and email != usuario.email:
        existente = User.query.filter_by(email=email).first()
        if existente is not None:
            raise ConflitoError('Email já cadastrado')
        usuario.email = email

    if 'name' in dados:
        usuario.name = dados['name']
    if 'role' in dados:
        usuario.role = dados['role']
    if 'active' in dados:
        usuario.active = dados['active']
    if 'password' in dados:
        usuario.set_password(dados['password'])

    db.session.commit()
    return usuario


def deletar(user_id: int) -> None:
    usuario = obter(user_id)
    # Uma transação: tasks e usuário saem juntos.
    for task in Task.query.filter_by(user_id=user_id).all():
        db.session.delete(task)
    db.session.delete(usuario)
    db.session.commit()


def login(payload: dict) -> dict:
    from utils.auth import issue_token

    email = (payload.get('email') or '').strip().lower()
    password = payload.get('password') or ''
    if not email or not password:
        raise ValidacaoError('Email e senha são obrigatórios')

    usuario = User.query.filter_by(email=email).first()
    if usuario is None or not usuario.check_password(password):
        raise NaoAutorizadoError('Credenciais inválidas')
    if not usuario.active:
        raise NaoAutorizadoError('Usuário inativo')

    db.session.commit()  # persiste upgrade de hash legado, se houve
    return {
        'message': 'Login realizado com sucesso',
        'user': usuario.to_dict(),
        'token': issue_token(usuario.id, Settings.SECRET_KEY),
        'expires_in': Settings.TOKEN_MAX_AGE,
    }


def tasks_do_usuario(user_id: int) -> list[dict]:
    usuario = obter(user_id)
    return [task.to_dict() for task in usuario.tasks]
