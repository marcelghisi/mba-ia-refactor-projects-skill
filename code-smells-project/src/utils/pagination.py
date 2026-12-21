"""Leitura de parâmetros HTTP comuns, sem acoplar o domínio ao Flask."""
from flask import request

from src.config.settings import Settings


def parse_pagination() -> tuple[int, int]:
    """limit/offset com defaults e teto. Valores inválidos caem no default."""
    try:
        limit = int(request.args.get("limit", Settings.PAGINA_PADRAO))
    except (TypeError, ValueError):
        limit = Settings.PAGINA_PADRAO
    try:
        offset = int(request.args.get("offset", 0))
    except (TypeError, ValueError):
        offset = 0
    limit = max(1, min(limit, Settings.PAGINA_MAXIMA))
    offset = max(0, offset)
    return limit, offset


def pagina(limit: int, offset: int, total: int) -> dict:
    return {"limit": limit, "offset": offset, "total": total}
