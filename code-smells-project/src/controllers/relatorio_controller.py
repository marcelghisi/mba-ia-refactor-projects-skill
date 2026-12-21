"""Controller de relatórios e health."""
from datetime import datetime, timezone

from flask import current_app, jsonify

from src.database.connection import get_db
from src.models import pedido_model, produto_model, usuario_model
from src.services import relatorio_service


def vendas():
    return jsonify({"dados": relatorio_service.vendas(get_db()), "sucesso": True}), 200


def health():
    """Liveness apenas. Não expõe segredo, caminho de banco nem flag de debug."""
    conn = get_db()
    return jsonify({
        "status": "ok",
        "database": "connected",
        "counts": {
            "produtos": produto_model.contar(conn),
            "usuarios": usuario_model.contar(conn),
            "pedidos": pedido_model.contar(conn),
        },
        "versao": current_app.config["APP_VERSION"],
        "ambiente": current_app.config["ENVIRONMENT"],
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }), 200


def index():
    return jsonify({
        "mensagem": "Bem-vindo à API da Loja",
        "versao": current_app.config["APP_VERSION"],
        "endpoints": {
            "produtos": "/produtos",
            "usuarios": "/usuarios",
            "pedidos": "/pedidos",
            "login": "/login",
            "relatorios": "/relatorios/vendas",
            "health": "/health",
        },
    })
