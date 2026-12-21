# code-smells-project

API de E-commerce em Python/Flask, refatorada de um monólito de 4 arquivos para
uma arquitetura em camadas (MVC) pela skill `refactor-arch`.

## Como rodar

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env      # defina SECRET_KEY
.venv/bin/python app.py
```

A aplicação sobe em `http://localhost:5000` (ou na porta definida em `PORT`).
O banco SQLite (`loja.db`) é criado no primeiro boot, já com produtos e usuários
de exemplo. As senhas de seed são gravadas com hash PBKDF2-SHA256.

`SECRET_KEY` ausente em `development` gera uma chave efêmera com aviso; em
`ENVIRONMENT=production` a aplicação se recusa a subir.

## Estrutura

```
src/
├── config/settings.py          # configuração via ambiente, sem literais
├── database/connection.py      # schema, seed e conexão por request
├── errors.py                   # exceções de domínio
├── models/                     # repositórios: apenas SQL parametrizado
│   ├── produto_model.py
│   ├── usuario_model.py
│   └── pedido_model.py
├── services/                   # regras de negócio, sem HTTP
│   ├── produto_service.py
│   ├── usuario_service.py
│   ├── pedido_service.py
│   └── relatorio_service.py
├── controllers/                # tradução HTTP ↔ serviço
├── views/routes.py             # apenas mapeamento de URL
├── middlewares/error_handler.py
├── utils/pagination.py
└── app.py                      # create_app() — composition root
app.py                          # entry point (mantém `python app.py`)
scripts/reset_db.py             # substituto do antigo POST /admin/reset-db
```

Regra de dependência: `route → controller → service → repository → database`,
sempre para baixo. Nenhum serviço importa `flask`.

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | Índice da API |
| GET | `/health` | Liveness e contadores (sem segredos) |
| GET | `/produtos` | Lista paginada (`limit`, `offset`) |
| GET | `/produtos/busca` | Busca (`q`, `categoria`, `preco_min`, `preco_max`) |
| GET | `/produtos/<id>` | Detalhe |
| POST | `/produtos` | Cria |
| PUT | `/produtos/<id>` | Atualiza |
| DELETE | `/produtos/<id>` | Remove |
| GET | `/usuarios` | Lista paginada |
| GET | `/usuarios/<id>` | Detalhe |
| POST | `/usuarios` | Cria (email único, senha ≥ 6) |
| POST | `/login` | Autentica |
| GET | `/pedidos` | Lista paginada |
| GET | `/pedidos/usuario/<id>` | Pedidos do usuário |
| POST | `/pedidos` | Cria (valida estoque, transacional) |
| PUT | `/pedidos/<id>/status` | Altera status (devolve estoque ao cancelar) |
| GET | `/relatorios/vendas` | Agregados e desconto |

## Mudanças de contrato

Duas rotas foram **removidas** por decisão de segurança, com substituto:

- `POST /admin/query` — executava SQL arbitrário. Não existe versão segura;
  use um cliente SQL diretamente no banco.
- `POST /admin/reset-db` — apagava o banco sem autenticação. Substituto:
  `python -m scripts.reset_db --yes`.

Dois campos sensíveis deixaram de ser retornados:

- `GET /health` não devolve mais `secret_key`, `db_path` nem `debug`.
- `GET /usuarios` e `GET /usuarios/<id>` não devolvem mais o campo `senha`.

## Validação

```bash
# contrato capturado antes da refatoração
.venv/bin/python -c "import app as m; m.app.run(port=5050)" &
python3 .claude/skills/refactor-arch/scripts/replay_contract.py \
  --baseline .refactor-arch/baseline.json \
  --base-url http://127.0.0.1:5050 \
  --out ../../reports/validation-project-1.json \
  --allow-missing-keys "secret_key,db_path,debug,senha"
```

Resultado: **17/17 rotas preservadas, 1 removida por segurança, 0 falhas.**

Relatório da auditoria que originou esta refatoração:
`../reports/audit-project-1.md`.
