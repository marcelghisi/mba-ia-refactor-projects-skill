"""Repositório de usuários. A senha nunca sai daqui em formato de resposta."""
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

_COLUNAS_PUBLICAS = "id, nome, email, tipo, criado_em"


def _to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nome": row["nome"],
        "email": row["email"],
        "tipo": row["tipo"],
        "criado_em": row["criado_em"],
    }


def listar(conn: sqlite3.Connection, limit: int, offset: int) -> list[dict]:
    rows = conn.execute(
        f"SELECT {_COLUNAS_PUBLICAS} FROM usuarios ORDER BY id LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return [_to_dict(row) for row in rows]


def contar(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]


def get_por_id(conn: sqlite3.Connection, usuario_id: int) -> dict | None:
    row = conn.execute(
        f"SELECT {_COLUNAS_PUBLICAS} FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    return _to_dict(row) if row else None


def existe_email(conn: sqlite3.Connection, email: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM usuarios WHERE email = ?", (email,)
    ).fetchone() is not None


def criar(conn: sqlite3.Connection, nome: str, email: str, senha: str,
          tipo: str = "cliente") -> int:
    cursor = conn.execute(
        "INSERT INTO usuarios (nome, email, senha, tipo) VALUES (?, ?, ?, ?)",
        (nome, email, generate_password_hash(senha), tipo),
    )
    conn.commit()
    return cursor.lastrowid


def autenticar(conn: sqlite3.Connection, email: str, senha: str) -> dict | None:
    """Verifica a senha contra o hash e devolve apenas os campos públicos.

    Linhas legadas com senha em texto puro são aceitas uma vez e reescritas
    como hash — assim a migração não quebra quem já tinha conta.
    """
    row = conn.execute(
        f"SELECT {_COLUNAS_PUBLICAS}, senha FROM usuarios WHERE email = ?", (email,)
    ).fetchone()
    if row is None:
        return None

    armazenada = row["senha"] or ""
    if armazenada.startswith(("pbkdf2:", "scrypt:")):
        if not check_password_hash(armazenada, senha):
            return None
    else:
        if armazenada != senha:
            return None
        conn.execute(
            "UPDATE usuarios SET senha = ? WHERE id = ?",
            (generate_password_hash(senha), row["id"]),
        )
        conn.commit()

    return _to_dict(row)
