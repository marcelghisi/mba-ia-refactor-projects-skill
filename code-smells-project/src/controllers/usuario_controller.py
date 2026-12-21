"""Controller de usuários e login."""
from flask import jsonify, request

from src.database.connection import get_db
from src.services import usuario_service
from src.utils.pagination import pagina, parse_pagination


def listar():
    limit, offset = parse_pagination()
    dados, total = usuario_service.listar(get_db(), limit, offset)
    return jsonify({
        "dados": dados,
        "sucesso": True,
        "paginacao": pagina(limit, offset, total),
    }), 200


def obter(usuario_id: int):
    return jsonify({"dados": usuario_service.obter(get_db(), usuario_id),
                    "sucesso": True}), 200


def criar():
    payload = request.get_json(silent=True) or {}
    usuario_id = usuario_service.criar(get_db(), payload)
    return jsonify({"dados": {"id": usuario_id}, "sucesso": True}), 201


def login():
    payload = request.get_json(silent=True) or {}
    usuario = usuario_service.autenticar(get_db(), payload)
    return jsonify({
        "dados": usuario,
        "sucesso": True,
        "mensagem": "Login OK",
    }), 200
