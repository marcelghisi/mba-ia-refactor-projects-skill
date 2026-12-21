"""Repositório de pedidos.

`criar` roda dentro de uma única transação: pedido, itens e baixa de estoque
commitam juntos ou não acontecem. `listar` e `listar_por_usuario` usam um
JOIN para evitar N+1.
"""
import sqlite3

_SELECT_PEDIDOS = """
    SELECT p.id, p.usuario_id, p.status, p.total, p.criado_em,
           i.produto_id, i.quantidade, i.preco_unitario,
           pr.nome AS produto_nome
    FROM pedidos p
    LEFT JOIN itens_pedido i ON i.pedido_id = p.id
    LEFT JOIN produtos pr ON pr.id = i.produto_id
"""


def _agrupar(rows: list[sqlite3.Row]) -> list[dict]:
    pedidos: dict[int, dict] = {}
    for row in rows:
        pedido = pedidos.setdefault(row["id"], {
            "id": row["id"],
            "usuario_id": row["usuario_id"],
            "status": row["status"],
            "total": row["total"],
            "criado_em": row["criado_em"],
            "itens": [],
        })
        if row["produto_id"] is not None:
            pedido["itens"].append({
                "produto_id": row["produto_id"],
                "produto_nome": row["produto_nome"] or "Desconhecido",
                "quantidade": row["quantidade"],
                "preco_unitario": row["preco_unitario"],
            })
    return list(pedidos.values())


def listar(conn: sqlite3.Connection, limit: int, offset: int) -> list[dict]:
    rows = conn.execute(
        _SELECT_PEDIDOS
        + " ORDER BY p.id LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return _agrupar(rows)


def contar(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]


def listar_por_usuario(conn: sqlite3.Connection, usuario_id: int) -> list[dict]:
    rows = conn.execute(
        _SELECT_PEDIDOS + " WHERE p.usuario_id = ? ORDER BY p.id",
        (usuario_id,),
    ).fetchall()
    return _agrupar(rows)


def criar(conn: sqlite3.Connection, usuario_id: int, itens: list[dict],
          total: float) -> int:
    """Uma transação: pedido + itens + baixa de estoque."""
    with conn:
        cursor = conn.execute(
            "INSERT INTO pedidos (usuario_id, status, total) VALUES (?, 'pendente', ?)",
            (usuario_id, total),
        )
        pedido_id = cursor.lastrowid
        for item in itens:
            conn.execute(
                "INSERT INTO itens_pedido"
                " (pedido_id, produto_id, quantidade, preco_unitario)"
                " VALUES (?, ?, ?, ?)",
                (pedido_id, item["produto_id"], item["quantidade"],
                 item["preco_unitario"]),
            )
            conn.execute(
                "UPDATE produtos SET estoque = estoque - ? WHERE id = ?",
                (item["quantidade"], item["produto_id"]),
            )
    return pedido_id


def get_por_id(conn: sqlite3.Connection, pedido_id: int) -> dict | None:
    rows = conn.execute(
        _SELECT_PEDIDOS + " WHERE p.id = ?", (pedido_id,)
    ).fetchall()
    pedidos = _agrupar(rows)
    return pedidos[0] if pedidos else None


def atualizar_status(conn: sqlite3.Connection, pedido_id: int, status: str) -> None:
    conn.execute(
        "UPDATE pedidos SET status = ? WHERE id = ?", (status, pedido_id)
    )
    conn.commit()


def restaurar_estoque(conn: sqlite3.Connection, pedido_id: int) -> None:
    """Cancelamento devolve o estoque dos itens do pedido."""
    with conn:
        for item in conn.execute(
            "SELECT produto_id, quantidade FROM itens_pedido WHERE pedido_id = ?",
            (pedido_id,),
        ).fetchall():
            conn.execute(
                "UPDATE produtos SET estoque = estoque + ? WHERE id = ?",
                (item["quantidade"], item["produto_id"]),
            )


def agregados(conn: sqlite3.Connection) -> dict:
    """Uma query para todos os contadores — antes eram cinco."""
    row = conn.execute(
        """
        SELECT COUNT(*) AS total,
               COALESCE(SUM(total), 0) AS faturamento,
               SUM(CASE WHEN status = 'pendente' THEN 1 ELSE 0 END) AS pendentes,
               SUM(CASE WHEN status = 'aprovado' THEN 1 ELSE 0 END) AS aprovados,
               SUM(CASE WHEN status = 'cancelado' THEN 1 ELSE 0 END) AS cancelados
        FROM pedidos
        """
    ).fetchone()
    return {
        "total_pedidos": row["total"],
        "faturamento": row["faturamento"] or 0,
        "pendentes": row["pendentes"] or 0,
        "aprovados": row["aprovados"] or 0,
        "cancelados": row["cancelados"] or 0,
    }
