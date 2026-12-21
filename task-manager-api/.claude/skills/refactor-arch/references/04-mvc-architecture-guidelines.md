# 04 — MVC Architecture Guidelines

The target shape, the responsibility of each layer, and the import rules that keep it honest.

## The layers

| Layer | Knows about | Must never |
|---|---|---|
| **View / Route** | HTTP: method, path, status code, request parsing | Contain a business rule, touch the database, compute a total |
| **Controller** | The service interface, request/response mapping | Contain SQL, contain domain rules, import the DB driver |
| **Service / Domain** | Business rules, the repository interface | Know about `request`, `response`, status codes, HTTP |
| **Model / Repository** | Persistence: SQL, ORM, mapping row → object | Contain business rules, format for the API, raise HTTP errors |
| **Config** | Environment variables, defaults, validation | Be imported by the domain layer for anything but settings |
| **Middleware** | Cross-cutting: errors, auth, logging, CORS | Contain domain logic |

The single test that catches 80% of violations: **if a file mentions both `request`/`res` and `SELECT`, it is wrong.**

## Dependency rule

```
route → controller → service → repository → database
```

Imports point **downward only**. A repository that imports a service is a cycle. A service that imports a controller is a cycle.

Concretely:
- a service function receives plain data (dicts, dataclasses, entities) and returns plain data or raises a domain exception;
- a service never imports `flask.request`, `express.Request`, or a status code constant;
- a repository never raises `HTTPException` or calls `res.status()`.

## Where does a piece of code go?

| The code… | Goes to |
|---|---|
| reads `request.args` / `req.body` | Route |
| checks `if not nome` / `if (!name)` | Service (as a rule) or a validator module |
| computes a total, applies a discount, decrements stock | Service |
| runs `SELECT` / `db.session.query` | Repository |
| builds `{"dados": ..., "sucesso": True}` | Controller |
| sets `status=201` | Route or Controller |
| reads `os.environ` | Config |
| writes a log line | Middleware or an injected logger |
| catches an exception and maps it to a status code | Error middleware |

## Target layouts

Adapt to the project. These are starting points, not mandates.

### Python / Flask

```
src/  (or the existing package root)
├── config/settings.py          # env-driven, one object per environment
├── database/connection.py      # connection factory + schema
├── models/                     # repositories: one file per aggregate
│   ├── produto_model.py
│   └── pedido_model.py
├── services/                   # business rules
│   ├── produto_service.py
│   └── pedido_service.py
├── controllers/                # HTTP orchestration
│   └── produto_controller.py
├── views/routes.py             # blueprints, URL map only
├── middlewares/error_handler.py
└── app.py                      # create_app() — composition root
wsgi.py
```

`create_app()` is the composition root: it builds config, the connection, registers blueprints and error handlers. Nothing else constructs dependencies.

### Node / Express

```
src/
├── config/index.js
├── db/connection.js
├── models/                     # one file per aggregate
├── services/
├── controllers/
├── routes/index.js
├── middlewares/{errorHandler,auth}.js
├── utils/logger.js
├── app.js                      # createApp() — composition root
└── server.js                   # listen()
```

`app.js` exports a configured app and never calls `listen`. `server.js` calls `listen`. That split is what makes the app testable.

### Projects that already have layers

If `models/`, `routes/`, `services/` already exist, **do not restructure them**. The problem is that logic leaked across the boundary. Fix the leaks:

- move validation from `routes/` into `services/`;
- make routes thin: parse → call service → return;
- stop reimplementing `to_dict` inside routes — use the model's;
- add the missing layer only if it is genuinely absent.

A refactor that renames directories without moving responsibility has changed nothing.

## Naming

| Element | Convention | Example |
|---|---|---|
| Repository file | `<aggregate>_model.py` / `<aggregate>.model.js` | `produto_model.py` |
| Service file | `<aggregate>_service.py` / `<aggregate>.service.js` | `pedido_service.py` |
| Controller file | `<aggregate>_controller.py` / `<aggregate>.controller.js` | `produto_controller.py` |
| Service function | verb + noun | `criar_pedido`, `calcular_total` |
| Repository function | `get_` / `find_` / `create_` / `update_` / `delete_` | `get_produto_por_id` |
| Domain error | `<Thing>Error` | `EstoqueInsuficienteError` |

Keep the project's existing language for identifiers (Portuguese domain terms stay Portuguese). Do not translate the domain — that breaks the API contract and the reader's model of the system.

## Error handling

One handler, one envelope.

```python
# middlewares/error_handler.py
@app.errorhandler(AppError)
def handle_app_error(err):
    return jsonify({"erro": err.message, "sucesso": False}), err.status
```

Rules:
- domain code raises `AppError` subclasses with a message and a status;
- the handler logs the traceback server-side and returns **only** the message;
- `str(e)` from an unexpected exception never reaches the client;
- unhandled exceptions return a generic 500 and a correlation id.

## Configuration

- one module, read from the environment, with explicit defaults;
- fail fast on a missing required secret in production;
- `.env.example` documents every key; `.env` is gitignored;
- no literal secret anywhere in the tree, including tests and seeds.

## Preserving the contract

The refactor changes **structure**, not **behavior**. For every endpoint:

- same path, same method;
- same response shape (keys and types), same status codes on the happy path;
- same error semantics where they were already correct.

Behavior changes are allowed only for the security fixes the audit approved, and must be listed in the Phase 3 output.
