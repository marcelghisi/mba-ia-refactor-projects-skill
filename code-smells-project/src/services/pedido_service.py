"""Regras de pedido: estoque, total, transição de status e notificação."""
import logging

from src.config.settings import Settings
from src.errors import EstoqueInsuficienteError, NaoEncontradoError, ValidacaoError
from src.models import pedido_model, produto_model, usuario_model

logger = logging.getLogger(__name__)


def validar_itens(itens) -> list[dict]:
    if not isinstance(itens, list) or not itens:
        raise ValidacaoError("Pedido deve ter pelo menos 1 item")

    normalizados = []
    for item in itens:
        if not isinstance(item, dict):
            raise ValidacaoError("Item inválido")
        produto_id = item.get("produto_id")
        quantidade = item.get("quantidade")
        if not isinstance(produto_id, int) or isinstance(produto_id, bool):
            raise ValidacaoError("produto_id deve ser inteiro")
        if not isinstance(quantidade, int) or isinstance(quantidade, bool) or quantidade < 1:
            raise ValidacaoError("quantidade deve ser inteiro positivo")
        normalizados.append({"produto_id": produto_id, "quantidade": quantidade})
    return normalizados


def criar(conn, payload: dict) -> dict:
    usuario_id = payload.get("usuario_id")
    if not isinstance(usuario_id, int) or isinstance(usuario_id, bool):
        raise ValidacaoError("Usuario ID é obrigatório")

    if usuario_model.get_por_id(conn, usuario_id) is None:
        raise NaoEncontradoError("Usuário não encontrado")

    itens = validar_itens(payload.get("itens"))

    # Estoque e preço são resolvidos antes de qualquer escrita.
    itens_com_preco = []
    total = 0.0
    for item in itens:
        produto = produto_model.get_por_id(conn, item["produto_id"])
        if produto is None:
            raise ValidacaoError(f"Produto {item['produto_id']} não encontrado")
        if produto["estoque"] < item["quantidade"]:
            raise EstoqueInsuficienteError(produto["nome"])
        total += produto["preco"] * item["quantidade"]
        itens_com_preco.append({
            "produto_id": item["produto_id"],
            "quantidade": item["quantidade"],
            "preco_unitario": produto["preco"],
        })

    pedido_id = pedido_model.criar(conn, usuario_id, itens_com_preco, total)

    # Notificação: o "canal" é o logger, não print. Um adapter real entra aqui.
    logger.info("pedido criado", extra={"pedido_id": pedido_id, "usuario_id": usuario_id})

    return {"pedido_id": pedido_id, "total": round(total, 2)}


def listar_do_usuario(conn, usuario_id: int) -> list[dict]:
    if usuario_model.get_por_id(conn, usuario_id) is None:
        raise NaoEncontradoError("Usuário não encontrado")
    return pedido_model.listar_por_usuario(conn, usuario_id)


def listar(conn, limit: int, offset: int) -> tuple[list[dict], int]:
    return pedido_model.listar(conn, limit, offset), pedido_model.contar(conn)


def atualizar_status(conn, pedido_id: int, payload: dict) -> None:
    novo_status = (payload.get("status") or "").strip()
    if novo_status not in Settings.STATUS_PEDIDO_VALIDOS:
        raise ValidacaoError(
            "Status inválido. Válidos: " + ", ".join(Settings.STATUS_PEDIDO_VALIDOS)
        )

    pedido = pedido_model.get_por_id(conn, pedido_id)
    if pedido is None:
        raise NaoEncontradoError("Pedido não encontrado")

    pedido_model.atualizar_status(conn, pedido_id, novo_status)

    if novo_status == "cancelado" and pedido["status"] != "cancelado":
        pedido_model.restaurar_estoque(conn, pedido_id)

    logger.info(
        "status de pedido alterado",
        extra={"pedido_id": pedido_id, "status": novo_status},
    )
