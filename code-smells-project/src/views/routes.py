"""Registro de rotas. Só mapeamento de URL — nenhuma lógica."""
from flask import Blueprint

from src.controllers import (
    pedido_controller,
    produto_controller,
    relatorio_controller,
    usuario_controller,
)

api = Blueprint("api", __name__)


# Produtos
api.add_url_rule("/produtos", "listar_produtos", produto_controller.listar,
                 methods=["GET"])
api.add_url_rule("/produtos/busca", "buscar_produtos", produto_controller.buscar,
                 methods=["GET"])
api.add_url_rule("/produtos/<int:produto_id>", "buscar_produto",
                 produto_controller.obter, methods=["GET"])
api.add_url_rule("/produtos", "criar_produto", produto_controller.criar,
                 methods=["POST"])
api.add_url_rule("/produtos/<int:produto_id>", "atualizar_produto",
                 produto_controller.atualizar, methods=["PUT"])
api.add_url_rule("/produtos/<int:produto_id>", "deletar_produto",
                 produto_controller.deletar, methods=["DELETE"])

# Usuários
api.add_url_rule("/usuarios", "listar_usuarios", usuario_controller.listar,
                 methods=["GET"])
api.add_url_rule("/usuarios/<int:usuario_id>", "buscar_usuario",
                 usuario_controller.obter, methods=["GET"])
api.add_url_rule("/usuarios", "criar_usuario", usuario_controller.criar,
                 methods=["POST"])
api.add_url_rule("/login", "login", usuario_controller.login, methods=["POST"])

# Pedidos
api.add_url_rule("/pedidos", "criar_pedido", pedido_controller.criar,
                 methods=["POST"])
api.add_url_rule("/pedidos", "listar_todos_pedidos", pedido_controller.listar,
                 methods=["GET"])
api.add_url_rule("/pedidos/usuario/<int:usuario_id>", "listar_pedidos_usuario",
                 pedido_controller.listar_por_usuario, methods=["GET"])
api.add_url_rule("/pedidos/<int:pedido_id>/status", "atualizar_status_pedido",
                 pedido_controller.atualizar_status, methods=["PUT"])

# Relatórios e infraestrutura
api.add_url_rule("/relatorios/vendas", "relatorio_vendas",
                 relatorio_controller.vendas, methods=["GET"])
api.add_url_rule("/health", "health_check", relatorio_controller.health,
                 methods=["GET"])
api.add_url_rule("/", "index", relatorio_controller.index, methods=["GET"])
