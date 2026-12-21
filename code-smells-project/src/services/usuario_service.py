"""Regras de usuário: validação, unicidade e autenticação."""
import re

from src.errors import ConflitoError, NaoAutorizadoError, NaoEncontradoError, ValidacaoError
from src.models import usuario_model

EMAIL_RE = re.compile(r"^[a-zA-Z0-9+_.-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
SENHA_MINIMA = 6
TIPOS_VALIDOS = ("cliente", "admin")


def validar(payload: dict) -> dict:
    erros = []

    nome = (payload.get("nome") or "").strip()
    if not nome:
        erros.append("Nome é obrigatório")
    elif len(nome) > 100:
        erros.append("Nome muito longo")

    email = (payload.get("email") or "").strip().lower()
    if not email:
        erros.append("Email é obrigatório")
    elif not EMAIL_RE.match(email):
        erros.append("Email inválido")

    senha = payload.get("senha") or ""
    if not senha:
        erros.append("Senha é obrigatória")
    elif len(senha) < SENHA_MINIMA:
        erros.append(f"Senha deve ter no mínimo {SENHA_MINIMA} caracteres")

    tipo = payload.get("tipo", "cliente")
    if tipo not in TIPOS_VALIDOS:
        erros.append("Tipo inválido. Válidos: " + ", ".join(TIPOS_VALIDOS))

    if erros:
        raise ValidacaoError("; ".join(erros))
    return {"nome": nome, "email": email, "senha": senha, "tipo": tipo}


def listar(conn, limit: int, offset: int) -> tuple[list[dict], int]:
    return usuario_model.listar(conn, limit, offset), usuario_model.contar(conn)


def obter(conn, usuario_id: int) -> dict:
    usuario = usuario_model.get_por_id(conn, usuario_id)
    if usuario is None:
        raise NaoEncontradoError("Usuário não encontrado")
    return usuario


def criar(conn, payload: dict) -> int:
    dados = validar(payload)
    if usuario_model.existe_email(conn, dados["email"]):
        raise ConflitoError("Email já cadastrado")
    return usuario_model.criar(
        conn, dados["nome"], dados["email"], dados["senha"], dados["tipo"]
    )


def autenticar(conn, payload: dict) -> dict:
    email = (payload.get("email") or "").strip().lower()
    senha = payload.get("senha") or ""
    if not email or not senha:
        raise ValidacaoError("Email e senha são obrigatórios")

    usuario = usuario_model.autenticar(conn, email, senha)
    if usuario is None:
        raise NaoAutorizadoError("Email ou senha inválidos")
    return usuario
