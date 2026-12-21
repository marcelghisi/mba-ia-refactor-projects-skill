"""Utilitário de tempo.

`datetime.utcnow()` está deprecado desde Python 3.12. As colunas do banco são
naive, então o helper remove o tzinfo explicitamente em vez de mudar o schema.
"""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
