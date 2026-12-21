# task-manager-api

API de Task Manager em Python/Flask. Já tinha camadas no papel; a skill
`refactor-arch` moveu a responsabilidade para dentro delas, sem reescrever a
estrutura.

## Como rodar

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env      # defina SECRET_KEY
.venv/bin/python seed.py  # popula o banco (rode antes do primeiro boot)
.venv/bin/python app.py
```

A aplicação sobe em `http://localhost:5000` (ou na porta de `PORT`).

## O que mudou (e o que não mudou)

**Não mudou:** a estrutura de diretórios. `models/`, `routes/`, `services/` e
`utils/` continuam onde estavam. Um refactor que renomeia pastas sem mover
responsabilidade não muda nada.

**Mudou:** a distribuição de linhas entre as camadas.

| Camada | Antes | Depois |
|---|---|---|
| `routes/` | 734 linhas, com regra de negócio | 173 linhas, só parse e status |
| `services/` | 49 linhas, nenhuma usada por rota | ~430 linhas, toda a regra |
| `utils/helpers.py` | 116 linhas, validador morto | removido |

O `process_task_data` de `utils/helpers.py` era um validador completo que
nenhuma rota importava, enquanto as rotas duplicavam a mesma validação inline.
Agora existe uma implementação só, em `schemas/validators.py`.

## Estrutura

```
config/settings.py            # ambiente, sem literais
errors.py                     # exceções de domínio
schemas/validators.py         # validação de task, user e category
models/                       # ORM + serialização
services/                     # regras: task, user, report, category, notification
routes/                       # blueprints finos
middlewares/error_handler.py  # handler único
utils/{time,auth,pagination}.py
app.py                        # create_app()
seed.py
```

## Segurança

- `SECRET_KEY` e credenciais SMTP vêm do ambiente.
- Senhas com PBKDF2-SHA256 (werkzeug). Linhas legadas em MD5 ou texto puro são
  aceitas uma vez e regravadas no login.
- `User.to_dict()` não inclui mais o hash da senha — antes ele vazava em
  `GET /users/<id>` e em `POST /login`.
- O token de login era `fake-jwt-token-<id>`: previsível, sem assinatura, sem
  expiração, e nada o verificava. Agora é um token assinado com expiração
  (`itsdangerous`), emitido com `expires_in`.
- CORS só com allowlist explícita.

### Autorização é opt-in — leia isto

`AUTH_REQUIRED` controla se as rotas exigem `Authorization: Bearer <token>`.
Ele é **false em desenvolvimento** e **true em produção** (`ENVIRONMENT=production`).

O motivo: o projeto original não tinha autenticação alguma, e ligar a guarda
por padrão quebraria o contrato dos 20 endpoints que a validação cobre. Em
produção a guarda está ligada e falha fechada.

```bash
# demonstrando a guarda
AUTH_REQUIRED=true .venv/bin/python app.py
curl -s -o /dev/null -w '%{http_code}\n' localhost:5000/tasks   # 401
```

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | Índice |
| GET | `/health` | Liveness |
| GET | `/tasks` | Lista paginada (`limit`, `offset`) |
| GET | `/tasks/<id>` | Detalhe |
| POST | `/tasks` | Cria |
| PUT | `/tasks/<id>` | Atualiza |
| DELETE | `/tasks/<id>` | Remove |
| GET | `/tasks/search` | Busca (`q`, `status`, `priority`, `user_id`) |
| GET | `/tasks/stats` | Contadores |
| GET | `/users` | Lista paginada |
| GET | `/users/<id>` | Detalhe com tasks |
| POST | `/users` | Cria |
| PUT | `/users/<id>` | Atualiza |
| DELETE | `/users/<id>` | Remove (com as tasks, na mesma transação) |
| GET | `/users/<id>/tasks` | Tasks do usuário |
| POST | `/login` | Autentica e emite token |
| GET | `/reports/summary` | Relatório agregado |
| GET | `/reports/user/<id>` | Relatório por usuário |
| GET/POST | `/categories` | Lista / cria |
| PUT/DELETE | `/categories/<id>` | Atualiza / remove |

## Mudanças de contrato

- O campo `password` deixou de aparecer em `GET /users/<id>` e em `POST /login`.
- `POST /login` passou a devolver `expires_in`.
- `GET /users/<id>/tasks` passou a devolver o shape completo da task (superset
  do anterior: campos adicionados, nenhum removido).

## Validação

```bash
.venv/bin/python app.py &
python3 .claude/skills/refactor-arch/scripts/replay_contract.py \
  --baseline .refactor-arch/baseline.json \
  --base-url http://127.0.0.1:5050 \
  --out ../../reports/validation-project-3.json \
  --allow-missing-keys "password"
```

Resultado: **20/20 rotas preservadas, 0 falhas.**

Relatório: `../reports/audit-project-3.md`.
