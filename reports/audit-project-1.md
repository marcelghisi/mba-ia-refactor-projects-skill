# Architecture Audit Report

**Project:** code-smells-project
**Stack:** Python + Flask 3.1.1
**Files:** 4 analyzed | ~782 lines of code
**Date:** 2026-12-21
**Auditor:** refactor-arch (Phase 2)

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 6 |
| HIGH | 4 |
| MEDIUM | 7 |
| LOW | 4 |
| **Total** | **21** |

**Architecture verdict:** The project is a monolith in the strictest sense: `app.py` holds the entire route table and two destructive admin endpoints, `controllers.py` holds both HTTP orchestration and business validation, `models.py` holds every SQL query for four different domains plus the discount rule, and `database.py` holds the connection singleton and the seed. There is no service layer, no error boundary and no configuration. Every layer that MVC separates is collapsed into four files, and the only import direction is "everything imports everything". The target is a `src/` tree with `config/`, `models/` (repositories), `services/` (rules), `controllers/`, `views/routes.py` and a `create_app()` composition root.

## Findings

### [CRITICAL] Hardcoded Credentials — AP-01

**File:** `app.py:7`

**Description:** The Flask signing key is a string literal assigned into `app.config`. It is the only secret the application uses, and it lives in source control.

**Impact:** Anyone with read access to the repository — every contributor, every clone, every fork — can forge a signed session and impersonate any user. Rotating it requires a code change and a redeploy.

**Recommendation:** T-01 — read `SECRET_KEY` from the environment, fail fast when absent, and ship a `.env.example` with a placeholder only.

---

### [CRITICAL] SQL Injection by Concatenation — AP-02

**File:** `models.py:28, 47-50, 57-61, 68, 92, 109-111, 126-129, 140, 148-151, 155, 158-161, 164-166, 174, 188, 192, 220, 224, 280, 291-297` (22 sites)

**Description:** Every query in the file is assembled by string concatenation with user input. `get_produto_por_id` does `"SELECT * FROM produtos WHERE id = " + str(id)`; `criar_produto` interpolates `nome`, `descricao`, `preco`, `estoque` and `categoria` directly into the `INSERT`; `login_usuario` interpolates `email` and `senha` into the `WHERE`; `buscar_produtos` builds the whole `WHERE` clause from `request.args`.

**Impact:** Any caller can read, modify or destroy the entire database. A product named `x', 'y', 0, 0, 'geral'); DROP TABLE usuarios; --` is a working attack through the public `POST /produtos` endpoint. The `login_usuario` query is exploitable to bypass authentication entirely with `' OR '1'='1`.

**Recommendation:** T-02 — parameterized queries everywhere (`?` with a tuple). For `buscar_produtos`, build the clause list and bind the values, never concatenate.

---

### [CRITICAL] Plaintext Password Storage — AP-04

**File:** `models.py:83, 99, 110, 126-129`; `database.py:75-79`

**Description:** Passwords are stored as plaintext in the `usuarios.senha` column, seeded as plaintext, inserted as plaintext, and compared as plaintext in `login_usuario`'s `WHERE email = ... AND senha = ...`. There is no hashing anywhere in the project.

**Impact:** A single database dump — or a single SQL injection, which this project also has — exposes every user's password in clear text. Because users reuse passwords, the blast radius extends beyond this application.

**Recommendation:** T-07 — `werkzeug.security.generate_password_hash` / `check_password_hash` with PBKDF2-SHA256. Migrate the seed to hashed values; on login, upgrade any row that still holds plaintext.

---

### [CRITICAL] Unauthenticated Destructive and Arbitrary-Execution Endpoints — AP-05

**File:** `app.py:47-57` (`POST /admin/reset-db`), `app.py:59-78` (`POST /admin/query`)

**Description:** `/admin/reset-db` deletes every row of all four tables. `/admin/query` accepts an arbitrary SQL string from the request body and executes it, returning the rows for `SELECT` and committing anything else. Neither route has any authentication, and `CORS(app)` allows any origin to call them.

**Impact:** Any client that can reach port 5000 can truncate the database or read the `usuarios` table — including the plaintext passwords — in a single request. This is remote code execution against the data layer.

**Recommendation:** T-12 — remove both routes. Arbitrary SQL cannot be made safe by parameterization; the capability belongs in a CLI script (`scripts/reset_db.py`) and a migration tool, not in an HTTP surface.

---

### [CRITICAL] God Module — AP-03

**File:** `models.py:1-314`

**Description:** One file holds the data access for four aggregates (produtos, usuarios, pedidos, itens_pedido), the row→dict formatting repeated four times, the stock validation and order-total business rule inside `criar_pedido`, the discount policy in `relatorio_vendas`, and the dynamic filter construction in `buscar_produtos`. 314 lines, four responsibilities, no seams.

**Impact:** Nothing can be tested in isolation — exercising the discount rule requires a database, a request and a Flask context. Any change to `produtos` risks the order flow because they share the file and the connection.

**Recommendation:** T-03 — split into `models/{produto,usuario,pedido}_model.py` (persistence only), `services/{produto,usuario,pedido,relatorio}_service.py` (rules), and move the discount policy into `relatorio_service.py`.

---

### [CRITICAL] Sensitive Data Exposure — AP-06

**File:** `controllers.py:264-290` (`/health` returns `secret_key` and `db_path`); `models.py:83, 99` (password in the user payload)

**Description:** The health endpoint builds a JSON body that includes the application `secret_key`, the absolute database path, the debug flag and the environment name. Separately, `get_todos_usuarios` and `get_usuario_por_id` return the `senha` column to the caller, so `GET /usuarios` publishes every password in the response body.

**Impact:** Two of the most sensitive values in the system are served over an unauthenticated GET. This makes the plaintext-password finding remotely exploitable without SQL injection.

**Recommendation:** T-04 / T-14 — the health endpoint reports liveness only. The user serializer never includes the password column; the login response returns an identity, not a credential.

---

### [HIGH] Business Logic Inside Controllers, No Service Layer — AP-07 / AP-08

**File:** `controllers.py:24-96` (product create/update), `controllers.py:188-220` (order creation), `controllers.py:237-255` (status transition)

**Description:** The controllers contain the domain rules themselves: required-field checks, negative-price and negative-stock rules, the 2–200 character name rule, the closed list of valid categories, the "order must have at least one item" rule and the status-transition notification. `criar_pedido` in `models.py:133-169` then performs the stock check and total calculation inside the persistence function. The rule is therefore split across two layers and duplicated in neither.

**Impact:** The rules cannot be reused by a CLI, a job or a second entry point, and cannot be unit-tested without an HTTP request. A change to the category list requires editing a controller that also handles serialization.

**Recommendation:** T-04 — `ProdutoService` and `PedidoService` own validation and rules; controllers only parse the request, call the service and map the result to a status code.

---

### [HIGH] Global Mutable Connection Singleton — AP-09

**File:** `database.py:4-10`

**Description:** `db_connection` is a module-level global, created lazily with `check_same_thread=False`, shared by every request and every module. Schema creation and seeding run as a side effect of the first `get_db()` call.

**Impact:** There is no request isolation and no way to give a test its own database — importing the module twice shares one connection. `check_same_thread=False` removes the only guard SQLite offers against concurrent misuse, so two threads can interleave on the same cursor.

**Recommendation:** T-10 — a `Database` object built in `create_app()` and injected into repositories; one connection per request or a pool, never a module global.

---

### [HIGH] Multi-Step Write Without a Transaction — AP-11

**File:** `models.py:133-169`

**Description:** `criar_pedido` inserts the order, then loops over the items inserting rows and decrementing stock, and commits once at the end. If any iteration fails — a missing product, a constraint violation, an exception in the `UPDATE` — the earlier inserts remain in the connection buffer, and the `commit` at the end either commits a partial order or leaves the connection in an unknown state. The stock is decremented in the same loop, so a failure after the decrement leaves stock lost.

**Impact:** Orders can exist with missing items, and stock can be decremented for an order that was never persisted.

**Recommendation:** T-09 — explicit `BEGIN` / `COMMIT` / `ROLLBACK` around the whole operation, with the stock decrement inside the same boundary.

---

### [HIGH] No Authentication or Authorization — AP-12

**File:** `app.py:11-30` (route table), `controllers.py:167-186` (`/login`)

**Description:** `/login` verifies the password and returns the user object. It issues no token, sets no session and creates no cookie. No route — including `/admin/*`, `/relatorios/vendas` and the destructive `DELETE /produtos/<id>` — checks who is calling. The `tipo` column (`admin` / `cliente`) exists but is never consulted.

**Impact:** Authentication is decorative. Anyone can delete any product, read the financial report and list every user, with or without logging in. The role column suggests an authorization model that does not exist.

**Recommendation:** T-12 — a real credential on login, an `admin_required` guard on administrative routes, and role checks where the `tipo` column already implies them.

---

### [MEDIUM] N+1 Query Pattern — AP-13

**File:** `models.py:171-201` (`get_pedidos_usuario`), `models.py:203-233` (`get_todos_pedidos`)

**Description:** For each order, a second cursor fetches its items; for each item, a third cursor fetches the product name. Three levels of nested queries, executed per row.

**Impact:** `GET /pedidos` with 100 orders and 3 items each issues 1 + 100 + 300 queries. Response time grows linearly with data volume, which is invisible in development and fatal in production.

**Recommendation:** T-08 — one `JOIN` across `pedidos`, `itens_pedido` and `produtos`, grouped in memory by order id.

---

### [MEDIUM] Duplicated Validation and Row Mapping — AP-14

**File:** `controllers.py:24-62` vs `controllers.py:64-96`; `models.py:12-21, 31-40, 79-86, 304-313`

**Description:** `criar_produto` and `atualizar_produto` contain the same twelve validation branches, differing only in whether the record must already exist. The row→dict mapping for a product appears four times with identical keys, and the same for a user twice.

**Impact:** A rule changes in one copy and silently diverges in the other. The update path already accepts a category that the create path rejects, because the category allowlist was not copied into `atualizar_produto`.

**Recommendation:** T-05 — one `validar_produto(dados, parcial=False)` in the service, and one `_row_to_dict` per repository.

---

### [MEDIUM] Broad Exception Swallowing and Internal Leakage — AP-15

**File:** `controllers.py:10-12, 21-22, 60-62, 95-96, 108-109, 125-126, 133-134, 143-144, 164-165, 185-186, 218-220, 226-227, 234-235, 254-255, 261-262, 291-292`

**Description:** Every handler wraps its body in `try / except Exception` and returns `{"erro": str(e)}` with status 500. The exception text is sent to the client, and in several cases also printed.

**Impact:** Internal detail — SQL fragments, file paths, driver messages — reaches the caller, which turns an error into an information leak. Simultaneously the traceback is lost, so a real bug looks like a generic 500.

**Recommendation:** T-06 — a typed `AppError` hierarchy, one error handler that logs the traceback and returns only the message, and a generic 500 body for unexpected exceptions.

---

### [MEDIUM] Missing Input Validation on User Creation — AP-16

**File:** `controllers.py:146-165`

**Description:** `criar_usuario` checks only that name, email and password are non-empty. There is no email format check, no password strength rule, no duplicate-email check and no length bound, while the product handler applies six rules to comparable fields.

**Impact:** The users table accepts `not-an-email` as an email and `1` as a password, and accepts the same email twice, which makes login ambiguous.

**Recommendation:** T-05 — the same validator discipline as products, plus a uniqueness check against the repository.

---

### [MEDIUM] Missing Pagination — AP-17

**File:** `models.py:4-22` (`get_todos_produtos`), `models.py:72-87` (`get_todos_usuarios`), `models.py:203-233` (`get_todos_pedidos`)

**Description:** Three collection endpoints execute an unbounded `SELECT *` and return every row, with no `LIMIT`, `OFFSET` or total.

**Impact:** The endpoints work perfectly with ten seed rows and degrade without warning as the table grows; `GET /pedidos` is also N+1, so the two multiply.

**Recommendation:** T-13 — `limit` / `offset` with a default and a maximum, plus a `paginacao` object carrying the total.

---

### [MEDIUM] `print` as Logging, With User Data — AP-18

**File:** `controllers.py:8, 11, 57, 61, 106, 161, 179, 182, 208-210, 219, 248, 250`; `app.py:56, 83-86`

**Description:** Fourteen `print` calls stand in for logging. Several include user data: the login success and failure lines print the email, and `criar_usuario` prints the email of every account created. The order flow prints three fake notification dispatches.

**Impact:** No levels, no timestamps, no correlation id, and no way to silence or route output. Email addresses land in stdout and therefore in whatever collects it.

**Recommendation:** T-14 — a logger with a redaction filter; log ids, not emails.

---

### [MEDIUM] Permissive CORS — AP-23

**File:** `app.py:9`

**Description:** `CORS(app)` with no origin argument allows every origin. Combined with the absence of authentication, any website can drive this API on behalf of a visitor.

**Impact:** A malicious page can call `POST /admin/query` or `DELETE /produtos/1` from the victim's browser.

**Recommendation:** T-01 — an explicit origin allowlist read from configuration.

---

### [LOW] Magic Numbers and Magic Strings — AP-19

**File:** `models.py:256-262` (discount thresholds and rates); `app.py:88` and `database.py:5` (port and database path)

**Description:** The discount policy is written as `if faturamento > 10000: desconto = faturamento * 0.1` with four more literal branches. The port 5000 and the database filename `loja.db` are literals.

**Impact:** Nobody reading the code can tell whether 10000 means revenue, item count or cents, and the values cannot be changed without a deploy.

**Recommendation:** T-01 — named constants for the thresholds and rates, configuration for the port and path.

---

### [LOW] Poor Naming — AP-20

**File:** `models.py:24, 54, 65, 89, 122, 187-193, 219-225`; `controllers.py:14, 56, 64, 98, 160`

**Description:** `id` shadows the builtin in every repository function, `cursor2` and `cursor3` name cursors by ordinal, `dados` is used for every request body, and `tipo` carries a domain role without saying so.

**Impact:** The shadowing makes `id(...)` unusable inside those functions and confuses readers about whether the parameter is a Python object or a database key.

**Recommendation:** Naming pass during T-03 — `produto_id`, `cursor_itens`, `cursor_produto`, `payload`.

---

### [LOW] Dead Imports — AP-21

**File:** `models.py:2` (`sqlite3` imported and never used); `database.py:2` (`os` imported and never used)

**Description:** Two imports that nothing references.

**Impact:** Noise that implies a dependency which does not exist.

**Recommendation:** Remove during the transformation that touches each file.

---

### [LOW] Deprecated APIs — AP-22

**File:** `app.py:88`; `database.py:10`

**Description:** `app.run(debug=True)` hardcodes the debugger on in the entry point. `sqlite3.connect(..., check_same_thread=False)` relies on the legacy shared-connection pattern.

**Impact:** The debugger is enabled regardless of environment, which in Werkzeug also enables the interactive console on error pages.

**Recommendation:** T-11 — `debug` from configuration, and a connection-per-request model instead of the shared handle.

## Anti-patterns checked and not found

- AP-05 (partial) — no endpoint accepts a shell command; the arbitrary-execution risk is SQL, not OS
- AP-10 — no service exists to inject, so the defect is AP-08 rather than a missing injection point
- AP-22 (Node-specific) — no `new Buffer` or `res.send(object)`

## Deprecated APIs

| Deprecated | Location | Replacement |
|---|---|---|
| `app.run(debug=True)` | `app.py:88` | `debug` from configuration |
| `sqlite3.connect(..., check_same_thread=False)` | `database.py:10` | connection per request / pool |
| `@app.add_url_rule` string route map | `app.py:11-30` | blueprints, for grouping and guards |

## Proposed Target Structure

```
src/
├── config/settings.py
├── database/connection.py
├── models/
│   ├── produto_model.py
│   ├── usuario_model.py
│   └── pedido_model.py
├── services/
│   ├── produto_service.py
│   ├── usuario_service.py
│   ├── pedido_service.py
│   └── relatorio_service.py
├── controllers/
│   ├── produto_controller.py
│   ├── usuario_controller.py
│   ├── pedido_controller.py
│   └── relatorio_controller.py
├── views/routes.py
├── middlewares/error_handler.py
└── app.py
wsgi.py
```

## Confirmation

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
