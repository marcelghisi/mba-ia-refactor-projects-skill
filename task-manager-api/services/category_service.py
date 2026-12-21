"""Regras de categoria."""
from database import db
from errors import NaoEncontradoError
from models.category import Category
from models.task import Task
from schemas import validators


def listar() -> list[dict]:
    """Uma query de contagem. Antes era um count() por categoria."""
    contagem = dict(
        db.session.query(Task.category_id, db.func.count(Task.id))
        .group_by(Task.category_id)
        .all()
    )
    categorias = Category.query.order_by(Category.id).all()
    return [{**c.to_dict(), 'task_count': contagem.get(c.id, 0)} for c in categorias]


def obter(cat_id: int) -> Category:
    categoria = db.session.get(Category, cat_id)
    if categoria is None:
        raise NaoEncontradoError('Categoria não encontrada')
    return categoria


def criar(payload: dict) -> Category:
    dados = validators.category(payload)
    categoria = Category()
    categoria.name = dados['name']
    categoria.description = dados.get('description', '')
    categoria.color = dados.get('color', '#000000')
    db.session.add(categoria)
    db.session.commit()
    return categoria


def atualizar(cat_id: int, payload: dict) -> Category:
    categoria = obter(cat_id)
    dados = validators.category(payload, parcial=True)
    for campo, valor in dados.items():
        setattr(categoria, campo, valor)
    db.session.commit()
    return categoria


def deletar(cat_id: int) -> None:
    categoria = obter(cat_id)
    db.session.delete(categoria)
    db.session.commit()
