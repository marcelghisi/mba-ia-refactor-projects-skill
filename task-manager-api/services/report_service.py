"""Relatórios agregados. Sem N+1: contagens em GROUP BY, não por linha."""
from collections import defaultdict
from datetime import timedelta

from database import db
from models.category import Category
from models.task import Task
from models.user import User
from utils.time import utcnow


def _por_status(query) -> dict:
    return dict(
        query.group_by(Task.status).with_entities(Task.status, db.func.count(Task.id)).all()
    )


def _overdue_list() -> list[dict]:
    agora = utcnow()
    tasks = Task.query.filter(
        Task.due_date.isnot(None),
        Task.due_date < agora,
        Task.status.notin_(['done', 'cancelled']),
    ).order_by(Task.id).all()
    return [
        {
            'id': t.id,
            'title': t.title,
            'due_date': str(t.due_date),
            'days_overdue': (agora - t.due_date).days,
        }
        for t in tasks
    ]


def _produtividade_por_usuario() -> list[dict]:
    """Uma query agrupada por (user_id, status) no lugar de uma por usuário."""
    agregado = db.session.query(
        Task.user_id, Task.status, db.func.count(Task.id)
    ).group_by(Task.user_id, Task.status).all()

    por_usuario: dict = defaultdict(lambda: {'total': 0, 'completed': 0})
    for user_id, status, quantidade in agregado:
        if user_id is None:
            continue
        por_usuario[user_id]['total'] += quantidade
        if status == 'done':
            por_usuario[user_id]['completed'] += quantidade

    stats = []
    for usuario in User.query.order_by(User.id).all():
        dados = por_usuario[usuario.id]
        total = dados['total']
        stats.append({
            'user_id': usuario.id,
            'user_name': usuario.name,
            'total_tasks': total,
            'completed_tasks': dados['completed'],
            'completion_rate': round((dados['completed'] / total) * 100, 2) if total else 0,
        })
    return stats


def summary() -> dict:
    agora = utcnow()
    sete_dias = agora - timedelta(days=7)

    status = _por_status(Task.query)
    prioridade = dict(
        db.session.query(Task.priority, db.func.count(Task.id))
        .group_by(Task.priority)
        .all()
    )
    overdue = _overdue_list()

    return {
        'generated_at': str(agora),
        'overview': {
            'total_tasks': sum(status.values()),
            'total_users': User.query.count(),
            'total_categories': Category.query.count(),
        },
        'tasks_by_status': {
            'pending': status.get('pending', 0),
            'in_progress': status.get('in_progress', 0),
            'done': status.get('done', 0),
            'cancelled': status.get('cancelled', 0),
        },
        'tasks_by_priority': {
            'critical': prioridade.get(1, 0),
            'high': prioridade.get(2, 0),
            'medium': prioridade.get(3, 0),
            'low': prioridade.get(4, 0),
            'minimal': prioridade.get(5, 0),
        },
        'overdue': {
            'count': len(overdue),
            'tasks': overdue,
        },
        'recent_activity': {
            'tasks_created_last_7_days': Task.query.filter(
                Task.created_at >= sete_dias
            ).count(),
            'tasks_completed_last_7_days': Task.query.filter(
                Task.status == 'done', Task.updated_at >= sete_dias
            ).count(),
        },
        'user_productivity': _produtividade_por_usuario(),
    }


def user_report(user_id: int) -> dict:
    usuario = db.session.get(User, user_id)
    if usuario is None:
        from errors import NaoEncontradoError
        raise NaoEncontradoError('Usuário não encontrado')

    contagem = _por_status(Task.query.filter(Task.user_id == user_id))
    total = sum(contagem.values())

    overdue = Task.query.filter(
        Task.user_id == user_id,
        Task.due_date.isnot(None),
        Task.due_date < utcnow(),
        Task.status.notin_(['done', 'cancelled']),
    ).count()

    alta = Task.query.filter(
        Task.user_id == user_id, Task.priority <= 2
    ).count()

    done = contagem.get('done', 0)
    return {
        'user': {
            'id': usuario.id,
            'name': usuario.name,
            'email': usuario.email,
        },
        'statistics': {
            'total_tasks': total,
            'done': done,
            'pending': contagem.get('pending', 0),
            'in_progress': contagem.get('in_progress', 0),
            'cancelled': contagem.get('cancelled', 0),
            'overdue': overdue,
            'high_priority': alta,
            'completion_rate': round((done / total) * 100, 2) if total else 0,
        },
    }
