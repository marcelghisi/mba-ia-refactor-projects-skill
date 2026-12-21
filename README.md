# Skill `refactor-arch` — Refatoração Arquitetural Automatizada

Uma skill agêntica que audita um projeto legado e o refatora para MVC, em três
fases, com validação por contrato de API. Executada em três projetos de stacks e
maturidades diferentes.

**Resultado:** 58 findings auditados, 58 tratados, **0 regressões** em 42
requisições de contrato.

| Projeto | Stack | Antes | Findings | Depois |
|---|---|---|---|---|
| `code-smells-project` | Python + Flask 3.1.1 | monólito, 4 arquivos, 782 LOC | 21 (6 CRITICAL) | MVC em camadas, 17/17 rotas preservadas |
| `ecommerce-api-legacy` | Node.js + Express 4 | God Class, 3 arquivos, 180 LOC | 18 (6 CRITICAL) | camadas, 2/2 preservadas + 2/2 protegidas |
| `task-manager-api` | Python + Flask 3.0.0 | camadas no papel, 734 LOC em rotas | 19 (5 CRITICAL) | camadas reais, 20/20 rotas preservadas |

```bash
./scripts/verify-all.sh    # 17 gates, PASS: 17  FAIL: 0
```

---

## A) Análise Manual

Feita lendo o código dos três projetos antes de escrever qualquer linha da
skill. Os relatórios completos, com todas as linhas, estão em
`reports/audit-project-{1,2,3}.md`.

### Projeto 1 — `code-smells-project` (Python/Flask, e-commerce)

| Sev. | Problema | Local | Por que importa |
|---|---|---|---|
| CRITICAL | SQL Injection por concatenação | `models.py:28,47-50,57-61,109-111,291-297` (22 sítios) | Qualquer string do usuário vira SQL. `login_usuario` é contornável com `' OR '1'='1` |
| CRITICAL | Senhas em texto puro | `models.py:83,99,110,126-129`; `database.py:75-79` | Um dump do banco — ou a SQLi acima — entrega todas as senhas |
| CRITICAL | `SECRET_KEY` hardcoded | `app.py:7` | Quem lê o repo forja sessão |
| CRITICAL | Endpoints destrutivos sem auth | `app.py:47-57`, `app.py:59-78` | `/admin/query` executa SQL arbitrário; `/admin/reset-db` apaga tudo |
| CRITICAL | God Module | `models.py:1-314` | 4 domínios, 4 responsabilidades, nenhuma testável isoladamente |
| CRITICAL | Segredo e senha na resposta HTTP | `controllers.py:289`; `models.py:83,99` | `/health` publica a chave; `/usuarios` publica as senhas |
| HIGH | Lógica de negócio no controller | `controllers.py:24-96,188-220` | Regra presa ao HTTP, duplicada entre criar e atualizar |
| HIGH | Conexão global mutável | `database.py:4-10` | Sem isolamento por request; `check_same_thread=False` remove a única guarda |
| HIGH | Escrita multi-etapa sem transação | `models.py:133-169` | Pedido parcial e estoque baixado sem registro |
| HIGH | Nenhuma autenticação | `app.py:11-30` | O `tipo` (`admin`/`cliente`) existe e nunca é consultado |
| MEDIUM | N+1 | `models.py:171-201,203-233` | 1 + N + 2N consultas por listagem |
| MEDIUM | Validação duplicada | `controllers.py:24-62` vs `64-96` | A atualização já aceita categoria que a criação rejeita |
| MEDIUM | `except Exception` + `str(e)` ao cliente | `controllers.py` (16 sítios) | Vaza detalhe interno e perde o traceback |
| MEDIUM | Sem validação em `criar_usuario` | `controllers.py:146-165` | Aceita `not-an-email` e senha `1` |
| MEDIUM | Sem paginação | `models.py:4-22,72-87,203-233` | Funciona com 10 linhas, morre em produção |
| MEDIUM | `print` como logging, com e-mail | `controllers.py` (14 sítios) | PII em stdout |
| MEDIUM | CORS aberto | `app.py:9` | `CORS(app)` sem origens: qualquer site dirige a API |
| LOW | Magic numbers | `models.py:256-262` | Limiares de desconto sem nome |
| LOW | Nomenclatura | `id` sombreando builtin, `cursor2/3` | — |
| LOW | Imports mortos | `models.py:2`, `database.py:2` | — |
| LOW | APIs deprecated | `app.py:88`, `database.py:10` | `debug=True` fixo no entrypoint |

### Projeto 2 — `ecommerce-api-legacy` (Node/Express, LMS com checkout)

| Sev. | Problema | Local | Por que importa |
|---|---|---|---|
| CRITICAL | Chave de pagamento `pk_live_*` em código | `src/utils.js:1-7` | Exposição financeira: quem lê o repo cobra no gateway |
| CRITICAL | God Class | `src/AppManager.js:4-139` | Conexão, schema, seed, rotas, pagamento, relatório e delete na mesma classe |
| CRITICAL | "Hash" de senha em base64 | `src/utils.js:17-23` | Determinístico, sem salt, saída de 10 chars; usuários diferentes colidem |
| CRITICAL | Cartão e chave no log | `src/AppManager.js:45` | Violação PCI; os dados sobrevivem ao request |
| CRITICAL | Auth que não autentica | `src/AppManager.js:40-75` | `pwd` é aceito e ignorado: checkout como qualquer e-mail |
| CRITICAL | Sem transação nem cascade | `src/AppManager.js:50-63,131-137` | Matrícula sem pagamento; delete deixa órfãos e responde 200 |
| HIGH | Lógica no handler | `src/AppManager.js:28-78` | 50 linhas, 8 responsabilidades |
| HIGH | Estado global mutável | `src/utils.js:9-10,25` | `globalCache` cresce sem limite |
| HIGH | Sem DI | `src/AppManager.js:7`; `src/app.js:8-10` | Não dá para instanciar a app em teste |
| MEDIUM | N+1 no relatório | `src/AppManager.js:80-129` | 1 + N + 2N; ordem do array depende do timing |
| MEDIUM | Erros ignorados | `src/AppManager.js:57,104,106,133` | Falha de escrita reporta sucesso |
| MEDIUM | Sem validação de entrada | `src/AppManager.js:29-35` | Email e cartão sem formato; campos abreviados |
| MEDIUM | `console.log` como logging | `src/AppManager.js:45` | — |
| LOW | Magic strings | `"PAID"`/`"DENIED"` em 4 sítios | Um typo quebra o faturamento |
| LOW | Nomenclatura | `u, e, p, cid, cc` | A regra de pagamento é ilegível |
| LOW | Import morto | `totalRevenue` | — |
| LOW | `res.send` misto | `src/AppManager.js:38,48,84,135` | Cliente não parseia erro |

### Projeto 3 — `task-manager-api` (Python/Flask, task manager)

O caso mais interessante: **as camadas existem e não funcionam**.

| Sev. | Problema | Local | Por que importa |
|---|---|---|---|
| CRITICAL | `SECRET_KEY` hardcoded | `app.py:13` | — |
| CRITICAL | Credencial SMTP hardcoded | `services/notification_service.py:9-10` | Caixa de e-mail real; phishing do domínio da empresa |
| CRITICAL | MD5 sem salt para senha | `models/user.py:29,32` | Reversível com tabela pré-computada; seed com senha de 4 chars |
| CRITICAL | Hash de senha na resposta | `models/user.py:21` | `GET /users` vira dump de hashes |
| CRITICAL | Token falso | `routes/user_routes.py:207-211` | `fake-jwt-token-<id>`: previsível, sem assinatura, sem expiração, e nada verifica |
| HIGH | Regra dentro da rota | `routes/task_routes.py` (299 linhas) | Validação, serialização e cálculo de atraso no handler |
| HIGH | Serialização triplicada | `task_routes.py:16-59,69-80`; `user_routes.py:160-181` | Três shapes divergentes para a mesma task |
| HIGH | Service layer vazia | `services/` 49 LOC vs `routes/` 734 LOC | Separação no papel |
| HIGH | Validador morto | `utils/helpers.py:57-108` | `process_task_data` existe, nada importa, e as rotas duplicam a mesma lógica |
| MEDIUM | N+1 | `task_routes.py:41-57`; `report_routes.py:53-68,157-165` | 1 + 2N em `/tasks` |
| MEDIUM | 12 `except` nus | 3 arquivos de rota + helpers | Bug vira 500 sem rastro |
| MEDIUM | Sem paginação | `/tasks`, `/tasks/search`, `/users` | — |
| MEDIUM | `print` como logging | 9 sítios | — |
| MEDIUM | CORS aberto | `app.py:15` | — |
| MEDIUM | Validação ausente na atualização de categoria | `report_routes.py:190-209` | Renomeia para string vazia e quebra os relatórios |
| LOW | Constantes declaradas e ignoradas | `helpers.py:110-116` vs literais nas rotas | A fonte da verdade é a cópia |
| LOW | Nomenclatura | `p1`…`p5` | — |
| LOW | 22 `datetime.utcnow()` + 16 `Model.query.get()` | vários | Deprecado desde Python 3.12 / SQLAlchemy 2.0; o seed já imprime warning |
| LOW | Imports mortos | 5 arquivos | — |

---

## B) Construção da Skill

### Anatomia

```
.claude/skills/refactor-arch/
├── SKILL.md                              # orquestra as 3 fases
├── references/
│   ├── 01-project-analysis.md            # detecção de stack, boot, spec
│   ├── 02-antipattern-catalog.md         # 23 anti-patterns + APIs deprecated
│   ├── 03-audit-report-template.md       # formato fixo do relatório
│   ├── 04-mvc-architecture-guidelines.md # responsabilidades e regra de import
│   ├── 05-refactoring-playbook.md        # 14 transformações antes/depois
│   └── 06-validation-protocol.md         # boot, replay, definição de pronto
└── scripts/
    ├── detect_stack.py                   # mede stack, domínio, camadas, rotas
    ├── capture_contract.py               # grava o contrato antes de tocar
    └── replay_contract.py                # compara depois e falha explícita
```

### Decisão central: prompt + conhecimento + medição

A skill tem três camadas com papéis diferentes. O `SKILL.md` decide **o que
fazer e em que ordem**; as referências carregam **conhecimento de domínio**; os
scripts produzem **fatos**.

A separação existe porque confiar no modelo para "detectar a stack" produz
resultado diferente a cada execução — e o critério de aceite exige detecção
correta nos 3/3 projetos. `detect_stack.py` lê manifests, conta LOC por camada e
extrai tabelas por DDL/ORM; o modelo confirma ou corrige. Nas três execuções, a
detecção foi idêntica e correta.

Um exemplo concreto de por que medir importa: o `task-manager-api` tem
`models/`, `services/`, `routes/` e `utils/`. Um olhar rápido diz "já está em
camadas". O script conta 734 linhas em `routes/` e 49 em `services/` e classifica
como **"partial (layers exist, logic concentrated in routes)"**. Foi essa
medição que orientou a Fase 3 a mover responsabilidade em vez de reorganizar
pastas.

### Contrato antes da refatoração

O ponto mais frágil de "refatore para MVC" é quebrar comportamento sem
perceber. Não há testes no repositório base, então "continua funcionando" seria
opinião.

A Fase 1 sobe a aplicação original, executa cada rota com fixtures e grava a
**forma** da resposta — status, content-type, chaves e tipos, nunca valores. A
Fase 3 reexecuta e compara. Valores divergem legitimamente (ids, timestamps,
totais); a forma não pode.

Cada rota é classificada em três listas, e a classificação é declarada, não
implícita:

| Lista | Significado |
|---|---|
| `preserved` | mesmo status, shape compatível |
| `protected` | mesmo path, agora exige credencial (401 → 200) |
| `removed` | o endpoint **era** a vulnerabilidade, com motivo registrado |

O comparador permite **adição** de campos (retrocompatível) e **remoção** apenas
de chaves declaradas em `--allow-missing-keys` — é assim que a remoção do campo
`password` fica registrada como decisão, em vez de virar um teste afrouxado.

### Catálogo: 23 anti-patterns

Distribuídos em CRITICAL (6), HIGH (5), MEDIUM (7), LOW (5). Cada entrada tem
sinal de detecção grep-ável, falso-positivo comum, impacto e a transformação que
resolve.

| Sev. | Anti-patterns |
|---|---|
| CRITICAL | AP-01 credenciais hardcoded · AP-02 SQL injection · AP-03 God Module · AP-04 senha fraca · AP-05 endpoint destrutivo sem auth · AP-06 exposição de dado sensível |
| HIGH | AP-07 lógica no controller · AP-08 sem service layer · AP-09 estado global · AP-10 sem DI · AP-11 sem transação · AP-12 auth quebrada |
| MEDIUM | AP-13 N+1 · AP-14 duplicação · AP-15 `except` genérico · AP-16 validação ausente · AP-17 sem paginação · AP-18 `print` como log · AP-23 CORS permissivo |
| LOW | AP-19 magic numbers · AP-20 nomenclatura · AP-21 código morto · AP-22 **APIs deprecated** |

O AP-22 tem sub-tabela própria com 12 substituições (`datetime.utcnow()` →
`now(timezone.utc)`, `Model.query.get()` → `session.get()`, `new Buffer()` →
`Buffer.from()`, `res.send(obj)` → `res.json()`, `hashlib.md5` para senha →
`werkzeug`/`bcrypt`). Foi o achado mais frequente no projeto 3: 22 ocorrências de
`utcnow()` que já imprimiam `DeprecationWarning` no seed.

### Playbook: 14 transformações

T-01 config · T-02 SQL parametrizado · T-03 split do God Module · T-04 service
layer · T-05 rota fina e controller · T-06 erro centralizado · T-07 hash de senha
· T-08 eliminar N+1 · T-09 transação · T-10 app factory e DI · T-11 APIs
deprecated · T-12 proteger ou remover endpoint · T-13 paginação · T-14 logging
com redaction.

Cada uma tem antes/depois em Python **e** Node quando o padrão atravessa as duas
stacks, mais a forma de verificar que pegou.

### Como a agnosticidade foi garantida

Não foi uma intenção — foi um teste. A skill foi escrita no projeto 1, executada
no 2 (stack diferente) e no 3 (mesma stack, maturidade diferente). Cada execução
expôs algo que a anterior não tinha:

| Execução | O que só apareceu ali |
|---|---|
| Projeto 1 | Porta hardcoded impede boot; precisa de wrapper e vira achado |
| Projeto 2 | Sem ORM: o "banco" está em `CREATE TABLE` no código; callback hell em vez de N+1 clássico |
| Projeto 3 | Camadas existentes: a Fase 3 tem que **melhorar**, não reescrever; `utcnow` e `query.get` como classe de defeito |

Nenhuma entrada do catálogo é específica de um projeto: a matriz de cobertura
mostra 22/22 no projeto 1, 17/22 no 2 e 20/22 no 3, e nenhum projeto depende de
um anti-pattern exclusivo.

### Ferramenta auxiliar: lagune.ai

Instalei o plugin (`lagune@lagune` 0.23.1) como **segunda opinião de segurança**,
fora do entregável. O fluxo agêntico não rodou (billing do Claude Code), então
usei os checkers determinísticos do próprio plugin.

Resultado em `reports/analysis-crosscheck.md`: **3 achados, todos já
catalogados** — SMTP hardcoded, MD5 para senha, comparação timing-unsafe. A
ferramenta **não detectou** o `SECRET_KEY` em `app.py:7` (atribuição de chave de
dicionário), nem `dbPass`/`pk_live_*` em objeto JS, nem o cartão no log, e não
tem checker de SQL injection — 22 sítios passaram.

Conclusão prática: o catálogo não cresceu por causa dele. Dois candidatos
(AP-24 dependência vulnerável, AP-25 ReDoS) foram **descartados** por falta de
evidência; o AP-23 (CORS) entrou por inspeção manual, não por indicação da
ferramenta. Isso responde de forma empírica se usar a ferramenta tornaria a
skill complexa: não tornaria, porque não havia nada a importar.

### Desafios encontrados e como foram resolvidos

**1. Porta 5000 ocupada pelo AirPlay Receiver.** Os dois projetos Flask
hardcodam 5000. No baseline, o boot falhou. Em vez de "consertar o ambiente",
tratei como o que era: a evidência do achado AP-19. O boot dos originais usa um
wrapper em porta alternativa, e a skill passa a exigir porta configurável — o
que também impede que ela mesma quebre em qualquer Mac com AirPlay ligado.

**2. npm 12 bloqueia install scripts.** `sqlite3` não compilava o binding nativo
e o app morria no boot. Fix: `npm install-scripts approve sqlite3`, que grava
`allowScripts` no `package.json`. Mantido no repositório de propósito: sem isso,
quem avaliar em npm 12+ não consegue rodar.

**3. `DELETE` não é reexecutável.** O primeiro round-trip deu 17/18: apagar o
mesmo recurso duas vezes retorna 404. A correção não foi afrouxar o teste, foi
aplicar a semântica do HTTP: `DELETE` aceita 200/204/404.

**4. Migração de senha legada.** Trocar MD5/texto puro por hash quebra quem já
tem conta. A solução está no playbook (T-07) e nos dois projetos: a senha antiga
é aceita **uma vez** e regravada como hash. Sem isso, o replay do projeto 1 dava
401 no login — exatamente o sintoma que o problema causaria em produção.

**5. Drift entre as cópias da skill.** O projeto 3 rodou com uma versão anterior
do `replay_contract.py` e falhou por argumento desconhecido. O `sync-skill.sh`
compara SHA-256 das três cópias; agora faz parte do `verify-all.sh` (G8).

**6. Estado de banco no teste de contrato.** O spec do projeto 3 assume os ids
do seed (task 11, user 4). Rodar duas vezes falhava por id já existente. O
`verify-all.sh` re-semeia antes de validar — o contrato exige estado conhecido,
não estado herdado.

**7. Refatorar sem reescrever (projeto 3).** A tentação era criar
`controllers/`. Mas o projeto já tinha `routes/`, e mover arquivo sem mover
responsabilidade não muda nada. A decisão foi manter a estrutura e mover 560
linhas de regra para `services/`. O relatório da Fase 2 propunha `controllers/`;
a Fase 3 divergiu e a divergência está registrada no commit — um plano é uma
proposta, não um contrato.

---

## C) Resultados

### Findings por projeto

| Projeto | CRITICAL | HIGH | MEDIUM | LOW | Total |
|---|---|---|---|---|---|
| 1 — code-smells-project | 6 | 4 | 7 | 4 | **21** |
| 2 — ecommerce-api-legacy | 6 | 4 | 4 | 4 | **18** |
| 3 — task-manager-api | 5 | 4 | 6 | 4 | **19** |
| **Total** | **17** | **12** | **17** | **12** | **58** |

Todos os três passam o mínimo exigido: ≥5 findings e ≥1 CRITICAL/HIGH.

### Antes / depois

**Projeto 1** — 4 arquivos, 782 linhas

```
ANTES                          DEPOIS
app.py        (88)             app.py            (34)  entry point
controllers.py(292)            wsgi.py            (8)
models.py     (314)            src/
database.py    (86)            ├── app.py         (48)  create_app()
                               ├── errors.py      (33)
                               ├── config/settings.py      (58)
                               ├── database/connection.py  (141)
                               ├── models/                 (3 arquivos)
                               ├── services/               (4 arquivos)
                               ├── controllers/            (4 arquivos)
                               ├── views/routes.py         (54)
                               ├── middlewares/error_handler.py (29)
                               └── utils/pagination.py     (26)
```

**Projeto 2** — 3 arquivos, 180 linhas

```
ANTES                          DEPOIS
src/app.js        (14)         src/
src/AppManager.js(141)         ├── app.js      (19)  createApp(deps)
src/utils.js       (25)        ├── server.js   (24)  listen
                               ├── config/index.js
                               ├── db/connection.js      (transação + promise)
                               ├── models/     (6 arquivos)
                               ├── services/   (3 arquivos)
                               ├── controllers/(3 arquivos)
                               ├── routes/index.js
                               ├── middlewares/ (auth + error)
                               └── utils/      (logger com redaction, scrypt)
```

**Projeto 3** — mesma estrutura, responsabilidade redistribuída

```
ANTES                                   DEPOIS
routes/     734 linhas (com regra)      routes/      173 linhas (só HTTP)
services/    49 linhas (não usado)      services/    ~430 linhas (regra)
utils/helpers.py 116 (validador morto)  removido
models/     122 linhas                  models/     ~160 (serialização única)
—                                       config/settings.py
—                                       schemas/validators.py
—                                       middlewares/error_handler.py
```

### Checklist de validação

#### Fase 1 — Análise

| Item | P1 | P2 | P3 |
|---|---|---|---|
| Linguagem detectada corretamente | ✅ Python | ✅ JavaScript | ✅ Python |
| Framework detectado corretamente | ✅ Flask 3.1.1 | ✅ Express ^4.18.2 | ✅ Flask 3.0.0 |
| Domínio descrito corretamente | ✅ E-commerce | ✅ LMS | ✅ Task manager |
| Nº de arquivos condiz | ✅ 4 | ✅ 3 | ✅ 15 |

#### Fase 2 — Auditoria

| Item | P1 | P2 | P3 |
|---|---|---|---|
| Relatório segue o template | ✅ | ✅ | ✅ |
| Cada finding tem arquivo e linha | ✅ | ✅ | ✅ |
| Ordenados CRITICAL → LOW | ✅ | ✅ | ✅ |
| Mínimo de 5 findings | ✅ 21 | ✅ 18 | ✅ 19 |
| Detecção de API deprecated | ✅ | ✅ | ✅ 22 ocorrências |
| Pausa e pede confirmação | ✅ | ✅ | ✅ |

#### Fase 3 — Refatoração

| Item | P1 | P2 | P3 |
|---|---|---|---|
| Estrutura segue MVC | ✅ | ✅ | ✅ |
| Config extraída, sem hardcoded | ✅ | ✅ | ✅ |
| Models abstraem os dados | ✅ | ✅ | ✅ |
| Views/Routes separadas | ✅ | ✅ | ✅ |
| Controllers concentram o fluxo | ✅ | ✅ | ⚠️ rotas finas¹ |
| Error handling centralizado | ✅ | ✅ | ✅ |
| Entry point claro | ✅ | ✅ | ✅ |
| Aplicação inicia sem erros | ✅ | ✅ | ✅ |
| Endpoints originais respondem | ✅ 17/17 | ✅ 2/2 + 2/2 | ✅ 20/20 |

¹ No projeto 3 a camada de controller foi fundida nas rotas finas: o projeto já
tinha `routes/`, e criar `controllers/` que apenas delegam seria renomear pastas
sem mover responsabilidade. As rotas caíram de 734 para 173 linhas.

### Logs das aplicações rodando após a refatoração

`./scripts/verify-all.sh` — 17 gates:

```
STATUS GATE     EVIDENCIA
ok     G8       skill copiada em ecommerce-api-legacy
ok     G8       skill copiada em task-manager-api
ok     G1       code-smells-project: Python / Flask 3.1.1
ok     G1       ecommerce-api-legacy: JavaScript / Express ^4.18.2 (range)
ok     G1       task-manager-api: Python / Flask 3.0.0
ok     G2       project 1: 21 findings, 10 CRITICAL/HIGH
ok     G2       project 2: 18 findings, 10 CRITICAL/HIGH
ok     G2       project 3: 19 findings, 9 CRITICAL/HIGH
ok     G4       project 1: boot ok, preserved 17/17
ok     G4       project 2: boot ok, protected 2/2
ok     G4       project 3: boot ok, preserved 20/20
ok     G5       audit-project-1.md termina pedindo confirmacao
ok     G5       audit-project-2.md termina pedindo confirmacao
ok     G5       audit-project-3.md termina pedindo confirmacao
ok     G6       23 anti-patterns no catalogo
ok     G7       14 transformacoes no playbook
ok     G6       catalogo cobre APIs deprecated
PASS: 17   FAIL: 0
```

Boot do projeto 2, com o logger já redigindo:

```json
{"ts":"2026-12-21T17:53:34.711Z","level":"info","message":"LMS API ouvindo","port":3000}
```

Contrato do projeto 3:

```
preserved  GET /tasks                                 200 ok
preserved  POST /login                                200 ok
preserved  GET /reports/summary                       200 ok
preserved 20/20   protected 0/0   removed 0   failed 0
```

Guarda de autorização do projeto 3 (`AUTH_REQUIRED=true`):

```
GET /tasks sem token   -> 401
POST /login            -> 200 (token emitido: 53 chars)
GET /tasks com token   -> 200
```

### Como a skill se comportou em stacks diferentes

**Python/Flask monolítico (projeto 1):** o caso mais direto. A Fase 3 foi
majoritariamente criação — não havia camada nenhuma. O risco estava em preservar
o contrato de 18 rotas enquanto tudo mudava de lugar.

**Node/Express (projeto 2):** a maior diferença foi de forma, não de conteúdo. O
"banco" está em `CREATE TABLE` dentro do código; o N+1 aparece como callbacks
aninhados com contador manual, não como query em laço; e a ausência de ORM fez
a camada de repositório ser SQL explícito. O catálogo não precisou de nenhuma
entrada nova — os padrões atravessaram as stacks.

**Python/Flask com camadas (projeto 3):** o mais difícil, e o mais realista. A
skill precisou resistir à tentação de reescrever. O que a salvou foi a medição de
LOC por camada: sem ela, a Fase 1 diria "layered" e a Fase 3 reorganizaria
pastas. Com ela, o diagnóstico foi "camadas existem, lógica concentrada nas
rotas", e a refatoração moveu 560 linhas em vez de renomear diretórios.

---

## D) Como Executar

### Pré-requisitos

| Item | Versão | Observação |
|---|---|---|
| Python | 3.12 | 3.15 funciona nos projetos, mas os pins de 2024 não são garantidos |
| Node.js | 20 ou 22 | Node 24 exige `npm install-scripts approve sqlite3` |
| Claude Code | 2.1+ | ou outra ferramenta com suporte a skills |

### Setup

```bash
# Projeto 1
cd code-smells-project
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # defina SECRET_KEY

# Projeto 2
cd ../ecommerce-api-legacy
npm install
npm install-scripts approve sqlite3 && npm rebuild sqlite3
cp .env.example .env          # defina ADMIN_TOKEN e PAYMENT_GATEWAY_KEY

# Projeto 3
cd ../task-manager-api
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/python seed.py
```

### Executar a skill

```bash
cd code-smells-project && claude "/refactor-arch"
cd ../ecommerce-api-legacy && claude "/refactor-arch"
cd ../task-manager-api && claude "/refactor-arch"
```

A skill pausa ao fim da Fase 2 e espera `y`. Isso é obrigatório, não opcional:
nenhum arquivo é modificado antes da confirmação.

### Validar

```bash
./scripts/verify-all.sh          # 17 gates, exit 0 se tudo passar
```

O script sobe cada aplicação em porta própria, reexecuta o contrato gravado antes
da refatoração e compara status e shape. Falha com exit code ≠ 0 se qualquer rota
`preserved` mudar de status ou perder campo.

Validação individual:

```bash
cd code-smells-project
PORT=5050 .venv/bin/python app.py &
python3 .claude/skills/refactor-arch/scripts/replay_contract.py \
  --baseline .refactor-arch/baseline.json \
  --base-url http://127.0.0.1:5050 \
  --out ../../reports/validation-project-1.json \
  --allow-missing-keys "secret_key,db_path,debug,senha"
```

### Ordem sugerida

1. `./scripts/verify-all.sh` — confirma que tudo funciona de ponta a ponta
2. Ler `reports/audit-project-1.md` — o relatório que originou a primeira refatoração
3. Ler `code-smells-project/.claude/skills/refactor-arch/SKILL.md` — as três fases
4. Comparar `reports/validation-project-*.json` com o resultado do script

### Nota sobre a execução deste repositório

A skill foi executada como agente neste ambiente (OpenCode), seguindo o
`SKILL.md` — o mesmo artefato que o `claude "/refactor-arch"` carrega. O
resultado é o que está commitado: relatórios, código e validação. O comando do
Claude Code está documentado acima porque é o caminho canônico da ferramenta.

---

## Estrutura do repositório

```
.
├── README.md                      # este documento
├── scripts/
│   ├── sync-skill.sh              # copia a skill e verifica SHA-256
│   ├── verify-all.sh              # 17 gates
│   └── baseline-boot.sh           # boot dos 3 originais (evidência)
├── reports/
│   ├── audit-project-{1,2,3}.md   # saída da Fase 2
│   ├── validation-project-{1,2,3}.json
│   ├── analysis-crosscheck.md     # lagune × análise manual
│   └── baseline-boot.txt
├── code-smells-project/           # skill canônica + código refatorado
├── ecommerce-api-legacy/          # cópia da skill + código refatorado
└── task-manager-api/              # cópia da skill + código refatorado
```
