"""Regras de relatório: agregação e política de desconto."""
from src.config.settings import Settings
from src.models import pedido_model


def _desconto(faturamento: float) -> float:
    if faturamento > Settings.DESCONTO_ALTO:
        return faturamento * Settings.TAXA_DESCONTO_ALTO
    if faturamento > Settings.DESCONTO_MEDIO:
        return faturamento * Settings.TAXA_DESCONTO_MEDIO
    if faturamento > Settings.DESCONTO_BAIXO:
        return faturamento * Settings.TAXA_DESCONTO_BAIXO
    return 0.0


def vendas(conn) -> dict:
    agregado = pedido_model.agregados(conn)
    faturamento = agregado["faturamento"]
    total_pedidos = agregado["total_pedidos"]
    desconto = _desconto(faturamento)

    return {
        "total_pedidos": total_pedidos,
        "faturamento_bruto": round(faturamento, 2),
        "desconto_aplicavel": round(desconto, 2),
        "faturamento_liquido": round(faturamento - desconto, 2),
        "pedidos_pendentes": agregado["pendentes"],
        "pedidos_aprovados": agregado["aprovados"],
        "pedidos_cancelados": agregado["cancelados"],
        "ticket_medio": round(faturamento / total_pedidos, 2) if total_pedidos else 0,
    }
