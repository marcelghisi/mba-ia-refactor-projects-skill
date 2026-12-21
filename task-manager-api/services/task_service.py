"""Regras de task. As rotas ficam finas; a regra mora aqui."""
from sqlalchemy.orm import joinedload

from database import db
from errors import NaoEncontradoError
from models.category import Category
from models.task import Task
from models.user import User
from schemas import validators
from utils.time import utcnow


def _validar_referencias(dados: dict) -> None:
    user_id = dados.get('user_id')
    if user_id is not None and db.session.get(User, user_id) is None:
        raise NaoEncontradoError('Usuário não encontrado')
    category_id = dados.get('category_id')
    if category_id is not None and db.session.get(Category, category_id) is None:
        raise NaoEncontradoError('Categoria não encontrada')


def _aplicar(task: Task, dados: dict) -> None:
    for campo, valor in dados.items():
        setattr(task, campo, valor)


def listar(limit: int, offset: int) -> list[dict]:
    """Uma query com eager loading. Antes: 1 + 2N por causa de query.get no laço."""
    tasks = (
        Task.query
        .options(joinedload(Task.user), joinedload(Task.category))
        .order_by(Task.id)
        .limit(limit)
        .offset(offset)
        .all()
    )
    return [task.to_dict(include_relations=True) for task in tasks]


def obter(task_id: int) -> Task:
    task = db.session.get(Task, task_id)
    if task is None:
        raise NaoEncontradoError('Task não encontrada')
    return task


def criar(payload: dict) -> Task:
    dados = validators.task(payload)
    _validar_referencias(dados)

    task = Task()
    _aplicar(task, dados)
    db.session.add(task)
    db.session.commit()
    return task


def atualizar(task_id: int, payload: dict) -> Task:
    task = obter(task_id)
    dados = validators.task(payload, parcial=True)
    _validar_referencias(dados)

    _aplicar(task, dados)
    task.updated_at = utcnow()
    db.session.commit()
    return task


def deletar(task_id: int) -> None:
    task = obter(task_id)
    db.session.delete(task)
    db.session.commit()


def buscar(*, termo: str = '', status: str = '', priority=None,
           user_id=None, limit: int, offset: int) -> list[dict]:
    consulta = Task.query.options(joinedload(Task.user), joinedload(Task.category))

    if termo:
        consulta = consulta.filter(
            db.or_(Task.title.like(f'%{termo}%'), Task.description.like(f'%{termo}%'))
        )
    if status:
        consulta = consulta.filter(Task.status == status)
    if priority is not None:
        consulta = consulta.filter(Task.priority == priority)
    if user_id is not None:
        consulta = consulta.filter(Task.user_id == user_id)

    tasks = consulta.order_by(Task.id).limit(limit).offset(offset).all()
    return [task.to_dict(include_relations=True) for task in tasks]


def stats() -> dict:
    contagem = dict(
        db.session.query(Task.status, db.func.count(Task.id))
        .group_by(Task.status)
        .all()
    )
    total = sum(contagem.values())

    overdue = Task.query.filter(
        Task.due_date.isnot(None),
        Task.due_date < utcnow(),
        Task.status.notin_(['done', 'cancelled']),
    ).count()

    done = contagem.get('done', 0)
    return {
        'total': total,
        'pending': contagem.get('pending', 0),
        'in_progress': contagem.get('in_progress', 0),
        'done': done,
        'cancelled': contagem.get('cancelled', 0),
        'overdue': overdue,
        'completion_rate': round((done / total) * 100, 2) if total else 0,
    }
