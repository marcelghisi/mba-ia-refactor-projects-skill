# ecommerce-api-legacy

LMS API com fluxo de checkout, em Node.js/Express. Refatorada de uma God Class
(`AppManager`) para camadas (MVC) pela skill `refactor-arch`.

## Como rodar

```bash
npm install
npm install-scripts approve sqlite3   # npm 12+ bloqueia install scripts por padrão
npm rebuild sqlite3

cp .env.example .env      # defina ADMIN_TOKEN e PAYMENT_GATEWAY_KEY
npm start
```

A aplicação sobe em `http://localhost:3000` (ou na porta de `PORT`). O banco
SQLite é em memória e carrega seeds no boot.

Exemplos de requisição em `api.http`.

## Estrutura

```
src/
├── config/index.js             # ambiente, sem literais
├── db/connection.js            # wrapper promise + transação
├── errors.js                   # erros de domínio com status
├── models/                     # um por agregado, só SQL
│   ├── user.model.js
│   ├── course.model.js
│   ├── enrollment.model.js
│   ├── payment.model.js
│   ├── auditLog.model.js
│   └── report.model.js
├── services/                   # regras de negócio
│   ├── checkout.service.js
│   ├── report.service.js
│   └── user.service.js
├── controllers/                # HTTP ↔ serviço
├── routes/index.js             # URL + guarda
├── middlewares/
│   ├── adminAuth.js
│   └── errorHandler.js
├── utils/
│   ├── logger.js               # redaction de cartão, e-mail e chave
│   └── password.js             # scrypt com salt
├── app.js                      # createApp(deps)
└── server.js                   # listen
```

`app.js` não chama `listen`. Isso permite instanciar a aplicação em teste sem
ocupar porta — no original, importar o módulo subia o servidor.

## Endpoints

| Método | Rota | Auth | Descrição |
|---|---|---|---|
| POST | `/api/checkout` | — | Matricula e registra pagamento |
| GET | `/api/admin/financial-report` | `X-Admin-Token` | Faturamento por curso |
| DELETE | `/api/users/:id` | `X-Admin-Token` | Remove usuário e dependências |

## Mudanças de contrato

**Duas rotas passaram a exigir `X-Admin-Token`.** No original não havia
autenticação alguma: qualquer cliente lia o faturamento da empresa e apagava
contas. Sem o header, a resposta é `401`. Com o header correto, o
comportamento é idêntico ao original.

```bash
curl -H "X-Admin-Token: $ADMIN_TOKEN" http://localhost:3000/api/admin/financial-report
```

Se `ADMIN_TOKEN` não estiver definido, as rotas recusam acesso em vez de abrir —
falha fechada.

**O `DELETE` agora remove as dependências** em uma transação. A mensagem de
sucesso não avisa mais que matrículas e pagamentos ficaram órfãos, porque não
ficam.

**Respostas de erro do checkout continuam em texto** (`Bad Request`,
`Curso não encontrado`, `Pagamento recusado`). Padronizá-las em JSON quebraria
os clientes existentes; a inconsistência foi mantida de propósito e está
registrada no relatório.

## Segurança

- Nenhuma credencial em código; tudo via ambiente com `.env.example`.
- Senhas com `scrypt` (salt por senha, comparação `timingSafeEqual`), usando só
  a stdlib — sem dependência nativa extra.
- Linhas legadas com hash fraco são aceitas uma vez e regravadas no login.
- O número do cartão nunca é logado; o logger redige cartão, e-mail e chave na
  borda, então nenhum chamador vaza por descuido.
- Checkout verifica a senha do usuário existente. No original o campo `pwd` era
  aceito e ignorado, então qualquer um fazia checkout como qualquer e-mail.

## Validação

```bash
ADMIN_TOKEN=test-admin PAYMENT_GATEWAY_KEY=test-key npm start &
python3 .claude/skills/refactor-arch/scripts/replay_contract.py \
  --baseline .refactor-arch/baseline.json \
  --base-url http://127.0.0.1:3000 \
  --out ../../reports/validation-project-2.json \
  --admin-token test-admin
```

Resultado: **2/2 rotas preservadas, 2/2 protegidas, 0 falhas.**

Relatório: `../reports/audit-project-2.md`.
