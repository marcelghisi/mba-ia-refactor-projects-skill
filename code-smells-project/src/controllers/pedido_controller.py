"""Controller de pedidos."""
from flask import jsonify, request

from src.database.connection import get_db
from src.services import pedido_service
from src.utils.pagination import pagina, parse_pagination


def criar():
    payload = request.get_json(silent=True) or {}
    resultado = pedido_service.criar(get_db(), payload)
    return jsonify({
        "dados": resultado,
        "sucesso": True,
        "mensagem": "Pedido criado com sucesso",
    }), 201


def listar():
    limit, offset = parse_pagination()
    dados, total = pedido_service.listar(get_db(), limit, offset)
    return jsonify({
        "dados": dados,
        "sucesso": True,
        "paginacao": pagina(limit, offset, total),
    }), 200


def listar_por_usuario(usuario_id: int):
    dados = pedido_service.listar_do_usuario(get_db(), usuario_id)
    return jsonify({"dados": dados, "sucesso": True}), 200


def atualizar_status(pedido_id: int):
    payload = request.get_json(silent=True) or {}
    pedido_service.atualizar_status(get_db(), pedido_id, payload)
    return jsonify({"sucesso": True, "mensagem": "Status atualizado"}), 200
