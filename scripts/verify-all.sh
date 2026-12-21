#!/usr/bin/env bash
# Roda todos os gates de aceite e imprime uma tabela PASS/FAIL.
#
#   ./scripts/verify-all.sh
#
# Exit code 0 apenas se tudo passar. Nenhum gate é declarado OK sem a
# evidência que o sustenta.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="$ROOT/code-smells-project/.claude/skills/refactor-arch/scripts"
REPORTS="$ROOT/reports"
TMP="$(mktemp -d)"

PASS=0
FAIL=0
RESULTS=""

record() {
    local status="$1" gate="$2" detail="$3"
    if [ "$status" = "ok" ]; then PASS=$((PASS + 1)); else FAIL=$((FAIL + 1)); fi
    RESULTS="${RESULTS}$(printf '%-6s %-8s %-58s %s' "$status" "$gate" "$detail" "")"$'\n'
}

free_port() {
    lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null | xargs -r kill -9 2>/dev/null
}

wait_port() {
    local port="$1"
    for _ in $(seq 1 80); do
        if curl -s -o /dev/null --max-time 1 "http://127.0.0.1:$port/" 2>/dev/null; then return 0; fi
        sleep 0.25
    done
    return 1
}

# ---------------------------------------------------------------- G8: skill
echo "== G8: skill identica nos 3 projetos"
canonical="$ROOT/code-smells-project/.claude/skills/refactor-arch"
hash_of() {
    (cd "$1" && find . -type f \( -name '*.md' -o -name '*.py' \) | sort | xargs shasum | shasum | cut -d' ' -f1)
}
expected="$(hash_of "$canonical")"
for project in ecommerce-api-legacy task-manager-api; do
    actual="$(hash_of "$ROOT/$project/.claude/skills/refactor-arch")"
    if [ "$expected" = "$actual" ]; then
        record ok G8 "skill copiada em $project"
    else
        record FAIL G8 "skill divergente em $project (rode scripts/sync-skill.sh)"
    fi
done

# ------------------------------------------------- G1: deteccao de stack
echo "== G1: deteccao de stack"
for project in code-smells-project ecommerce-api-legacy task-manager-api; do
    out="$(python3 "$SKILL/detect_stack.py" "$ROOT/$project" 2>&1)"
    lang="$(printf '%s' "$out" | sed -n 's/^Language: *//p')"
    fw="$(printf '%s' "$out" | sed -n 's/^Framework: *//p')"
    if [ -n "$lang" ] && [ -n "$fw" ]; then
        record ok G1 "$project: $lang / $fw"
    else
        record FAIL G1 "$project: linguagem ou framework nao detectado"
    fi
done

# ------------------------------------------------- G2/G3: findings
echo "== G2/G3: findings por projeto"
for n in 1 2 3; do
    report="$REPORTS/audit-project-$n.md"
    if [ ! -f "$report" ]; then
        record FAIL G2 "audit-project-$n.md ausente"
        continue
    fi
    total=$(grep -c '^### \[' "$report" || true)
    criticos=$(grep -c '^### \[CRITICAL\]\|^### \[HIGH\]' "$report" || true)
    if [ "$total" -ge 5 ] && [ "$criticos" -ge 1 ]; then
        record ok G2 "project $n: $total findings, $criticos CRITICAL/HIGH"
    else
        record FAIL G2 "project $n: $total findings, $criticos CRITICAL/HIGH (minimo 5 e 1)"
    fi
done

# ------------------------------------------------- G4: boot + contrato
echo "== G4: boot + replay de contrato"

# --- Projeto 1
free_port 5060
cd "$ROOT/code-smells-project" || exit 1
# Banco novo a cada execução: é o que o avaliador encontra num clone limpo.
# Sem isso o gate testa um estado acumulado e esconde bugs de primeira execução.
rm -f loja.db
(PORT=5060 .venv/bin/python app.py > "$TMP/p1.log" 2>&1 &)
if wait_port 5060; then
    if python3 "$SKILL/replay_contract.py" \
        --baseline .refactor-arch/baseline.json \
        --base-url http://127.0.0.1:5060 \
        --out "$REPORTS/validation-project-1.json" \
        --allow-missing-keys "secret_key,db_path,debug,senha" > "$TMP/r1.log" 2>&1; then
        summary=$(sed -n 's/^  preserved \(.*\)$/preserved \1/p' "$TMP/r1.log" | head -1)
        record ok G4 "project 1: boot ok, $summary"
    else
        record FAIL G4 "project 1: replay falhou"
        echo "--- falhas do project 1:"
        grep -B1 -A3 "FAIL" "$TMP/r1.log" | head -20
    fi
else
    record FAIL G4 "project 1: nao subiu na porta 5060"
fi
free_port 5060

# --- Projeto 2
free_port 3060
cd "$ROOT/ecommerce-api-legacy" || exit 1
(ADMIN_TOKEN=verify-token PAYMENT_GATEWAY_KEY=verify-key PORT=3060 node src/server.js > "$TMP/p2.log" 2>&1 &)
if wait_port 3060; then
    if python3 "$SKILL/replay_contract.py" \
        --baseline .refactor-arch/baseline.json \
        --base-url http://127.0.0.1:3060 \
        --out "$REPORTS/validation-project-2.json" \
        --admin-token verify-token > "$TMP/r2.log" 2>&1; then
        summary=$(sed -n 's/^  protected \(.*\)$/protected \1/p' "$TMP/r2.log" | head -1)
        record ok G4 "project 2: boot ok, $summary"
    else
        record FAIL G4 "project 2: replay falhou"
        echo "--- falhas do project 2:"
        grep -B1 -A3 "FAIL" "$TMP/r2.log" | head -20
    fi
else
    record FAIL G4 "project 2: nao subiu na porta 3060"
fi
free_port 3060

# --- Projeto 3
free_port 5061
cd "$ROOT/task-manager-api" || exit 1
# O spec assume os ids do seed (task 11, user 4). Semear sempre deixa o estado
# deterministico; sem isso o replay passa ou falha conforme o histórico local.
.venv/bin/python seed.py > "$TMP/p3-seed.log" 2>&1
(PORT=5061 .venv/bin/python app.py > "$TMP/p3.log" 2>&1 &)
if wait_port 5061; then
    if python3 "$SKILL/replay_contract.py" \
        --baseline .refactor-arch/baseline.json \
        --base-url http://127.0.0.1:5061 \
        --out "$REPORTS/validation-project-3.json" \
        --allow-missing-keys "password" > "$TMP/r3.log" 2>&1; then
        summary=$(sed -n 's/^  preserved \(.*\)$/preserved \1/p' "$TMP/r3.log" | head -1)
        record ok G4 "project 3: boot ok, $summary"
    else
        record FAIL G4 "project 3: replay falhou"
        echo "--- falhas do project 3:"
        grep -B1 -A3 "FAIL" "$TMP/r3.log" | head -20
    fi
else
    record FAIL G4 "project 3: nao subiu na porta 5061"
    tail -5 "$TMP/p3.log"
fi
free_port 5061

# ------------------------------------------------- G5: gate de confirmacao
echo "== G5: gate de confirmacao na Fase 2"
for n in 1 2 3; do
    if grep -q "Phase 2 complete. Proceed with refactoring" "$REPORTS/audit-project-$n.md"; then
        record ok G5 "audit-project-$n.md termina pedindo confirmacao"
    else
        record FAIL G5 "audit-project-$n.md sem o bloco de confirmacao"
    fi
done

# ------------------------------------------------- G6/G7: skill completeness
echo "== G6/G7: catalogo e playbook"
catalog="$ROOT/code-smells-project/.claude/skills/refactor-arch/references/02-antipattern-catalog.md"
playbook="$ROOT/code-smells-project/.claude/skills/refactor-arch/references/05-refactoring-playbook.md"
n_ap=$(grep -c '^### AP-' "$catalog" || true)
n_t=$(grep -c '^## T-' "$playbook" || true)
[ "$n_ap" -ge 8 ] && record ok G6 "$n_ap anti-patterns no catalogo" || record FAIL G6 "$n_ap anti-patterns (minimo 8)"
[ "$n_t" -ge 8 ] && record ok G7 "$n_t transformacoes no playbook" || record FAIL G7 "$n_t transformacoes (minimo 8)"
if grep -qi "deprecated" "$catalog"; then
    record ok G6 "catalogo cobre APIs deprecated"
else
    record FAIL G6 "catalogo sem secao de APIs deprecated"
fi

# ---------------------------------------------------------------- relatorio
echo
echo "=================================================================="
printf '%-6s %-8s %-58s\n' "STATUS" "GATE" "EVIDENCIA"
echo "=================================================================="
printf '%s' "$RESULTS"
echo "=================================================================="
echo "PASS: $PASS   FAIL: $FAIL"
echo "=================================================================="

rm -rf "$TMP"
[ "$FAIL" -eq 0 ]
