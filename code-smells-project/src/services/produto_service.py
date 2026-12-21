"""Regras de produto: validação e orquestração. Não conhece HTTP."""
from src.config.settings import Settings
from src.errors import NaoEncontradoError, ValidacaoError
from src.models import produto_model


def validar(payload: dict, *, parcial: bool = False) -> dict:
    """Uma única validação para criar e atualizar.

    `parcial=True` só exige os campos presentes no payload — o que corrige a
    divergência em que a atualização aceitava categoria fora da lista.
    """
    dados = {}
    erros = []

    if not parcial or "nome" in payload:
        nome = (payload.get("nome") or "").strip()
        if not nome:
            erros.append("Nome é obrigatório")
        elif len(nome) < 2:
            erros.append("Nome muito curto")
        elif len(nome) > 200:
            erros.append("Nome muito longo")
        else:
            dados["nome"] = nome

    if not parcial or "preco" in payload:
        preco = payload.get("preco")
        if preco is None:
            erros.append("Preço é obrigatório")
        elif not isinstance(preco, (int, float)) or isinstance(preco, bool):
            erros.append("Preço deve ser numérico")
        elif preco < 0:
            erros.append("Preço não pode ser negativo")
        else:
            dados["preco"] = float(preco)

    if not parcial or "estoque" in payload:
        estoque = payload.get("estoque")
        if estoque is None:
            erros.append("Estoque é obrigatório")
        elif not isinstance(estoque, int) or isinstance(estoque, bool):
            erros.append("Estoque deve ser inteiro")
        elif estoque < 0:
            erros.append("Estoque não pode ser negativo")
        else:
            dados["estoque"] = estoque

    if not parcial or "categoria" in payload:
        categoria = payload.get("categoria", "geral")
        if categoria not in Settings.CATEGORIAS_VALIDAS:
            erros.append(
                "Categoria inválida. Válidas: " + ", ".join(Settings.CATEGORIAS_VALIDAS)
            )
        else:
            dados["categoria"] = categoria

    if "descricao" in payload or not parcial:
        dados["descricao"] = (payload.get("descricao") or "").strip()

    if erros:
        raise ValidacaoError("; ".join(erros))
    return dados


def listar(conn, limit: int, offset: int) -> tuple[list[dict], int]:
    return produto_model.listar(conn, limit, offset), produto_model.contar(conn)


def buscar(conn, termo, categoria, preco_min, preco_max,
           limit: int, offset: int) -> tuple[list[dict], int]:
    resultados = produto_model.buscar(
        conn, termo, categoria, preco_min, preco_max, limit, offset
    )
    total = produto_model.contar_busca(conn, termo, categoria, preco_min, preco_max)
    return resultados, total


def obter(conn, produto_id: int) -> dict:
    produto = produto_model.get_por_id(conn, produto_id)
    if produto is None:
        raise NaoEncontradoError("Produto não encontrado")
    return produto


def criar(conn, payload: dict) -> int:
    dados = validar(payload)
    return produto_model.criar(
        conn, dados["nome"], dados["descricao"], dados["preco"],
        dados["estoque"], dados["categoria"],
    )


def atualizar(conn, produto_id: int, payload: dict) -> None:
    atual = obter(conn, produto_id)
    dados = validar(payload, parcial=True)
    merged = {**atual, **dados}
    produto_model.atualizar(
        conn, produto_id, merged["nome"], merged.get("descricao") or "",
        merged["preco"], merged["estoque"], merged["categoria"],
    )


def deletar(conn, produto_id: int) -> None:
    obter(conn, produto_id)
    produto_model.deletar(conn, produto_id)
