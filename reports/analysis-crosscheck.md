# Cross-check de segurança — lagune.ai × análise manual

Data: 2026-12-21
Escopo: os 3 projetos originais (antes da refatoração)
Ferramenta: `lagune` 0.23.1 (plugin `lagune@lagune`, escopo de usuário)

---

## 1. Objetivo

Segunda opinião independente sobre os achados de **segurança**, para verificar se a análise manual deixou passar algo relevante. Não é fonte do catálogo de anti-patterns da skill: a skill `refactor-arch` precisa continuar autossuficiente.

## 2. Como foi executado

O fluxo agêntico (`/lagune-detect`) exige o Claude Code, que está bloqueado nesta máquina por billing da assinatura (`claude -p` retorna erro de plano/pagamento). Foi usado o **CLI determinístico** do próprio plugin, que não depende de modelo:

```bash
LAGUNE=~/.claude/plugins/cache/lagune/lagune/0.23.1/lib/bin/index.js

cd delivery/mba-ia-refactor-projects-skill
for c in secrets crypto cors jwt dependency regex network infra interpreter agent; do
  node "$LAGUNE" read "$c"
done
```

Vantagem sobre o fluxo agêntico: o resultado é reproduzível e auditável, sem variação de amostragem.

## 3. Resultado bruto

Três achados, em dois arquivos:

| # | Checker | Arquivo | Achado |
|---|---|---|---|
| L1 | `secrets` | `task-manager-api/services/notification_service.py` | literal ligado a identificador com nome de secret (credencial SMTP) |
| L2 | `crypto` | `task-manager-api/models/user.py` | digest MD5/SHA-1 usado para senha |
| L3 | `crypto` | `task-manager-api/models/user.py` | comparação de digest sem `hmac.compare_digest` (timing-unsafe) |
| L4 | `dependency` | `ecommerce-api-legacy/package-lock.json` | `sqlite3@5.1.7` executa install script |

Checkers sem achado: `cors`, `jwt`, `regex`, `infra`, `interpreter`, `agent`. `network` exige `-u` e não se aplica a análise estática.

## 4. Reconciliação com a análise manual

| lagune | Análise manual | Situação |
|---|---|---|
| L1 (SMTP hardcoded) | AP-01 — `notification_service.py:9-10` | **concordância** |
| L2 (MD5 para senha) | AP-04 — `models/user.py:29,32` | **concordância** |
| L3 (timing-unsafe) | não catalogado | **novo, mas fora de escopo** — ver §6 |
| L4 (install script) | artefato do nosso próprio fix de ambiente | **falso positivo** — ver §6 |

Resultado: **zero achados de segurança que a análise manual não tivesse**, e zero anti-patterns novos admissíveis.

## 5. O que o lagune não detectou

Todos verificados manualmente com `grep -n`; severidade pela escala do desafio.

| Achado | Local | Sev. | Por que o checker não pegou |
|---|---|---|---|
| `SECRET_KEY` hardcoded | `code-smells-project/app.py:7` | CRITICAL | atribuição em forma de chave de dicionário (`app.config["SECRET_KEY"] = ...`), não binding de identificador |
| `SECRET_KEY` devolvido na resposta HTTP | `code-smells-project/controllers.py:289` | CRITICAL | exposição em payload, não em declaração |
| Credencial de banco hardcoded | `ecommerce-api-legacy/src/utils.js:3` | CRITICAL | literal em objeto JS (`{ dbPass: ... }`) |
| Chave de gateway de pagamento hardcoded | `ecommerce-api-legacy/src/utils.js:4` | CRITICAL | idem |
| Número de cartão em log | `ecommerce-api-legacy/src/AppManager.js:45` | CRITICAL | log de PII; nenhum checker cobre logging |
| "Hash" de senha em base64 | `ecommerce-api-legacy/src/utils.js:17-23` | CRITICAL | não é `hashlib`/`crypto`; é laço manual de base64 |
| Senha em texto puro + login sem verificação | `code-smells-project/models.py:83,99,110` | CRITICAL | armazenamento/comparação direta, sem primitiva de hash |
| SQL Injection por concatenação | `code-smells-project/models.py` — **22 sítios** | CRITICAL | não existe checker de SQLi no lagune |
| Execução de SQL arbitrário via endpoint | `code-smells-project/app.py:59-78` | CRITICAL | análise de fluxo, não de padrão |
| CORS totalmente aberto | `code-smells-project/app.py:9`, `task-manager-api/app.py:15` | MEDIUM | o checker `cors` procura allowlist *contornável*, não ausência de allowlist |
| Ausência de autenticação/autorização | todos os 3 projetos | HIGH | não há checker de authz |

## 6. Candidatos avaliados e descartados

Aplicando a regra de admissão do plano (§2.7 — sinal determinístico + ocorrência em ≥2 projetos + transformação pareada):

| Candidato | Veredito | Motivo |
|---|---|---|
| AP-23 CORS permissivo | **mantido** | evidência própria (`CORS(app)` sem origens em 2 projetos), sinal de grep trivial. Não veio do lagune — o checker dele não cobre ausência de allowlist. |
| AP-24 Dependência desatualizada/vulnerável | **descartado** | o checker `dependency` só olha install scripts, não versão nem CVE. Sem evidência de vulnerabilidade real, viraria regra especulativa. |
| AP-25 Regex/entrada sem limite (ReDoS) | **descartado** | o checker `regex` não achou padrão inseguro, e a inspeção manual confirma: as regex dos 3 projetos são lineares. A hipótese estava errada. |
| L3 timing-unsafe comparison | **descartado do catálogo** | real, mas é refinamento de AP-04; entra como nota da transformação T-07, não como anti-pattern próprio. |
| L4 install script do sqlite3 | **falso positivo** | consequência do nosso próprio `npm install-scripts approve sqlite3`, não do código original. |

## 7. Conclusão

**O catálogo não precisa crescer por causa do lagune.** De 3 achados de segurança, 2 já estavam catalogados e 1 é refinamento. O único item que entra (AP-23 CORS) veio da inspeção manual, não da ferramenta.

Isso responde de forma empírica à preocupação de que usar o lagune tornaria a skill mais complexa: **não tornaria, porque não há nada a importar.** A ferramenta é boa no que faz — pegou MD5 e credencial SMTP corretamente — mas a superfície de detecção dela é estreita demais para servir de fonte de catálogo. O valor real dela aqui foi outro: confirmou que os achados mais óbvios eram mesmo achados, e mostrou que a análise manual está mais completa que a ferramenta nos pontos que importam.

Estado final: **22 anti-patterns + AP-23 = 23**. Teto de 25 preservado.
