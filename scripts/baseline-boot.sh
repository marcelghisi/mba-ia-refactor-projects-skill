#!/usr/bin/env bash
# Sobe os 3 projetos originais e registra o baseline de boot + endpoints.
# Uso: scripts/baseline-boot.sh > reports/baseline-boot.txt
#
# Portas: 5000 e 5050/5051 em vez de 5000 porque o AirPlay Receiver do macOS
# ocupa a 5000. Os projetos Flask hardcodam 5000, entao o boot e feito por um
# wrapper que importa a app e sobe na porta livre. Isso e limitacao do codigo
# original, nao do ambiente de teste.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY1="$ROOT/code-smells-project/.venv/bin/python"
PY3="$ROOT/task-manager-api/.venv/bin/python"

wait_port() {
  local port="$1"
  for _ in $(seq 1 60); do
    if curl -s -o /dev/null --max-time 1 "http://127.0.0.1:$port/" 2>/dev/null; then return 0; fi
    sleep 0.25
  done
  return 1
}

run_spec() {
  local port="$1" spec="$2"
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    case "$line" in \#*) continue ;; esac
    local method rest path body code
    method="${line%% *}"
    rest="${line#* }"
    path="${rest%% *}"
    body=""
    [ "$rest" != "$path" ] && body="${rest#* }"
    if [ -n "$body" ]; then
      code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X "$method" \
        -H 'Content-Type: application/json' -d "$body" "http://127.0.0.1:$port$path")
    else
      code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X "$method" "http://127.0.0.1:$port$path")
    fi
    printf '  %-6s %-42s %s\n' "$method" "$path" "$code"
  done < "$spec"
}

header() {
  echo
  echo "================================================================"
  echo "$1"
  echo "================================================================"
}

header "PROJECT 1 — code-smells-project (Python/Flask)"
cd "$ROOT/code-smells-project" || exit 1
"$PY1" -c "
import sys; sys.argv=['app.py']
import app as m
m.app.run(host='127.0.0.1', port=5050, debug=False, use_reloader=False)
" > /tmp/base-p1.log 2>&1 &
P1=$!
if wait_port 5050; then
  echo "Boot: OK (porta 5050; original fixa 5000)"
  run_spec 5050 "$ROOT/scripts/specs/project-1.txt"
else
  echo "Boot: FALHOU"
  head -20 /tmp/base-p1.log
fi
kill "$P1" 2>/dev/null; wait "$P1" 2>/dev/null

header "PROJECT 2 — ecommerce-api-legacy (Node.js/Express)"
cd "$ROOT/ecommerce-api-legacy" || exit 1
node src/app.js > /tmp/base-p2.log 2>&1 &
P2=$!
if wait_port 3000; then
  echo "Boot: OK (porta 3000)"
  run_spec 3000 "$ROOT/scripts/specs/project-2.txt"
else
  echo "Boot: FALHOU"
  head -20 /tmp/base-p2.log
fi
kill "$P2" 2>/dev/null; wait "$P2" 2>/dev/null

header "PROJECT 3 — task-manager-api (Python/Flask)"
cd "$ROOT/task-manager-api" || exit 1
if [ ! -f instance/tasks.db ]; then
  echo "Seed: executando (banco ausente)"
  "$PY3" seed.py > /tmp/base-p3-seed.log 2>&1
else
  echo "Seed: banco existente"
fi
"$PY3" -c "
import sys; sys.argv=['app.py']
import app as m
m.app.run(host='127.0.0.1', port=5051, debug=False, use_reloader=False)
" > /tmp/base-p3.log 2>&1 &
P3=$!
if wait_port 5051; then
  echo "Boot: OK (porta 5051; original fixa 5000)"
  run_spec 5051 "$ROOT/scripts/specs/project-3.txt"
else
  echo "Boot: FALHOU"
  head -20 /tmp/base-p3.log
fi
kill "$P3" 2>/dev/null; wait "$P3" 2>/dev/null

echo
echo "Fim do baseline."
