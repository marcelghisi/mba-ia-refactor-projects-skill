"""Paginação por query string, sem envelope para não mudar o shape da resposta."""
from flask import request

from config.settings import Settings


def limites() -> tuple[int, int]:
    try:
        limit = int(request.args.get('limit', Settings.PAGINA_PADRAO))
    except (TypeError, ValueError):
        limit = Settings.PAGINA_PADRAO
    try:
        offset = int(request.args.get('offset', 0))
    except (TypeError, ValueError):
        offset = 0
    return max(1, min(limit, Settings.PAGINA_MAXIMA)), max(0, offset)
