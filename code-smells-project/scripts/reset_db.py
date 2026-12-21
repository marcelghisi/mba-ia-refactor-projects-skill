"""Substituto do antigo POST /admin/reset-db.

O endpoint existia sem autenticação e apagava o banco inteiro via HTTP. A
capacidade continua existindo, mas só como comando local e com confirmação.

    python -m scripts.reset_db --yes
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config.settings import Settings  # noqa: E402
from src.database.connection import Database  # noqa: E402

TABELAS = ("itens_pedido", "pedidos", "produtos", "usuarios")


def main() -> int:
    parser = argparse.ArgumentParser(description="Apaga todos os dados do banco.")
    parser.add_argument("--yes", action="store_true", help="confirma a operação")
    parser.add_argument("--db", default=Settings.DATABASE_PATH)
    args = parser.parse_args()

    if not args.yes:
        print(f"Isto apagaria {args.db}. Repita com --yes para confirmar.")
        return 1

    conn = Database(args.db).connect()
    try:
        for tabela in TABELAS:
            conn.execute(f"DELETE FROM {tabela}")
        conn.commit()
        print(f"Banco {args.db} limpo.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
