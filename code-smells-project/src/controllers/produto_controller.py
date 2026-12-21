"""Controller de produtos: traduz HTTP para chamadas de serviço."""
from flask import jsonify, request

from src.database.connection import get_db
from src.errors import ValidacaoError
from src.services import produto_service
from src.utils.pagination import pagina, parse_pagination


def listar():
    limit, offset = parse_pagination()
    dados, total = produto_service.listar(get_db(), limit, offset)
    return jsonify({
        "dados": dados,
        "sucesso": True,
        "paginacao": pagina(limit, offset, total),
    }), 200


def buscar():
    termo = request.args.get("q") or None
    categoria = request.args.get("categoria") or None
    preco_min = _float_arg("preco_min")
    preco_max = _float_arg("preco_max")
    limit, offset = parse_pagination()

    dados, total = produto_service.buscar(
        get_db(), termo, categoria, preco_min, preco_max, limit, offset
    )
    return jsonify({
        "dados": dados,
        "total": total,
        "sucesso": True,
        "paginacao": pagina(limit, offset, total),
    }), 200


def obter(produto_id: int):
    return jsonify({"dados": produto_service.obter(get_db(), produto_id),
                    "sucesso": True}), 200


def criar():
    payload = request.get_json(silent=True) or {}
    produto_id = produto_service.criar(get_db(), payload)
    return jsonify({
        "dados": {"id": produto_id},
        "sucesso": True,
        "mensagem": "Produto criado",
    }), 201


def atualizar(produto_id: int):
    payload = request.get_json(silent=True) or {}
    produto_service.atualizar(get_db(), produto_id, payload)
    return jsonify({"sucesso": True, "mensagem": "Produto atualizado"}), 200


def deletar(produto_id: int):
    produto_service.deletar(get_db(), produto_id)
    return jsonify({"sucesso": True, "mensagem": "Produto deletado"}), 200


def _float_arg(nome: str) -> float | None:
    valor = request.args.get(nome)
    if valor in (None, ""):
        return None
    try:
        return float(valor)
    except ValueError:
        raise ValidacaoError(f"{nome} deve ser numérico")
