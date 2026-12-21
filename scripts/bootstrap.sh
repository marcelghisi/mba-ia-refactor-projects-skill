#!/usr/bin/env bash
# Instala as dependências dos três projetos a partir do zero.
# Usado no clean-room para provar que a entrega é auto-suficiente.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python3.12}"

echo "== code-smells-project"
cd "$ROOT/code-smells-project"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env

echo "== ecommerce-api-legacy"
cd "$ROOT/ecommerce-api-legacy"
npm install --silent
# npm 12+ bloqueia install scripts; sqlite3 precisa compilar o binding nativo.
if ! find node_modules/sqlite3 -name "*.node" 2>/dev/null | grep -q .; then
    npm install-scripts approve sqlite3 >/dev/null 2>&1 || true
    npm rebuild sqlite3 >/dev/null 2>&1 || true
fi
[ -f .env ] || cp .env.example .env

echo "== task-manager-api"
cd "$ROOT/task-manager-api"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
.venv/bin/python seed.py

echo
echo "bootstrap concluído."
