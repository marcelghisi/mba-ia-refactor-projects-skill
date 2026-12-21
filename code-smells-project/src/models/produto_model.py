"""Repositório de produtos: apenas SQL e mapeamento linha → dict."""
import sqlite3


_COLUNAS = "id, nome, descricao, preco, estoque, categoria, ativo, criado_em"


def _to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nome": row["nome"],
        "descricao": row["descricao"],
        "preco": row["preco"],
        "estoque": row["estoque"],
        "categoria": row["categoria"],
        "ativo": row["ativo"],
        "criado_em": row["criado_em"],
    }


def listar(conn: sqlite3.Connection, limit: int, offset: int) -> list[dict]:
    rows = conn.execute(
        f"SELECT {_COLUNAS} FROM produtos ORDER BY id LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return [_to_dict(row) for row in rows]


def contar(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]


def get_por_id(conn: sqlite3.Connection, produto_id: int) -> dict | None:
    row = conn.execute(
        f"SELECT {_COLUNAS} FROM produtos WHERE id = ?", (produto_id,)
    ).fetchone()
    return _to_dict(row) if row else None


def criar(conn: sqlite3.Connection, nome: str, descricao: str, preco: float,
          estoque: int, categoria: str) -> int:
    cursor = conn.execute(
        "INSERT INTO produtos (nome, descricao, preco, estoque, categoria)"
        " VALUES (?, ?, ?, ?, ?)",
        (nome, descricao, preco, estoque, categoria),
    )
    conn.commit()
    return cursor.lastrowid


def atualizar(conn: sqlite3.Connection, produto_id: int, nome: str, descricao: str,
              preco: float, estoque: int, categoria: str) -> None:
    conn.execute(
        "UPDATE produtos SET nome = ?, descricao = ?, preco = ?, estoque = ?,"
        " categoria = ? WHERE id = ?",
        (nome, descricao, preco, estoque, categoria, produto_id),
    )
    conn.commit()


def deletar(conn: sqlite3.Connection, produto_id: int) -> None:
    conn.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))
    conn.commit()


def buscar(conn: sqlite3.Connection, termo: str | None, categoria: str | None,
           preco_min: float | None, preco_max: float | None,
           limit: int, offset: int) -> list[dict]:
    """Filtros dinâmicos: a cláusula é montada, os valores são sempre bindados."""
    clausulas = ["1=1"]
    params: list = []

    if termo:
        clausulas.append("(nome LIKE ? OR descricao LIKE ?)")
        params.extend([f"%{termo}%", f"%{termo}%"])
    if categoria:
        clausulas.append("categoria = ?")
        params.append(categoria)
    if preco_min is not None:
        clausulas.append("preco >= ?")
        params.append(preco_min)
    if preco_max is not None:
        clausulas.append("preco <= ?")
        params.append(preco_max)

    params.extend([limit, offset])
    query = (
        f"SELECT {_COLUNAS} FROM produtos WHERE {' AND '.join(clausulas)}"
        " ORDER BY id LIMIT ? OFFSET ?"
    )
    rows = conn.execute(query, params).fetchall()
    return [_to_dict(row) for row in rows]


def contar_busca(conn: sqlite3.Connection, termo: str | None, categoria: str | None,
                 preco_min: float | None, preco_max: float | None) -> int:
    clausulas = ["1=1"]
    params: list = []
    if termo:
        clausulas.append("(nome LIKE ? OR descricao LIKE ?)")
        params.extend([f"%{termo}%", f"%{termo}%"])
    if categoria:
        clausulas.append("categoria = ?")
        params.append(categoria)
    if preco_min is not None:
        clausulas.append("preco >= ?")
        params.append(preco_min)
    if preco_max is not None:
        clausulas.append("preco <= ?")
        params.append(preco_max)
    query = f"SELECT COUNT(*) FROM produtos WHERE {' AND '.join(clausulas)}"
    return conn.execute(query, params).fetchone()[0]


def baixar_estoque(conn: sqlite3.Connection, produto_id: int, quantidade: int) -> None:
    conn.execute(
        "UPDATE produtos SET estoque = estoque - ? WHERE id = ?",
        (quantidade, produto_id),
    )
