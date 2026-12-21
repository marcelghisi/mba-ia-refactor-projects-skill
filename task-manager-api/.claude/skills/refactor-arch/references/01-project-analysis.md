# 01 — Project Analysis

How to determine language, framework, database, domain and current architecture without guessing.

## 1. Language detection

Read the file inventory, not your impression. Weight by file count and by presence of a manifest.

| Evidence | Conclusion |
|---|---|
| `requirements.txt`, `pyproject.toml`, `setup.py`, `*.py` | Python |
| `package.json`, `*.js`/`*.ts` (not in `node_modules`) | JavaScript / TypeScript |
| `go.mod`, `*.go` | Go |
| `pom.xml`, `build.gradle`, `*.java` | Java |
| `Gemfile`, `*.rb` | Ruby |
| `composer.json`, `*.php` | PHP |
| `Cargo.toml`, `*.rs` | Rust |

Ignore `node_modules/`, `.venv/`, `venv/`, `dist/`, `build/`, `target/`, `vendor/`, `__pycache__/`. A project's language is decided by its **first-party** source, never by what a dependency ships.

Mixed projects are normal (a Python API with a JS frontend). Report the **backend** language and say so.

## 2. Framework detection

Read the manifest for the dependency, then confirm in the entry point.

| Language | Manifest signal | Code signal |
|---|---|---|
| Python | `flask`, `django`, `fastapi`, `litestar` | `Flask(__name__)`, `django.urls`, `FastAPI()` |
| Node | `express`, `fastify`, `koa`, `nestjs` | `require('express')`, `new Fastify()` |
| Ruby | `rails`, `sinatra` | `Rails.application`, `Sinatra::Base` |
| PHP | `laravel/framework`, `symfony/*` | `Illuminate\`, `Symfony\Component` |

Framework **version**: from the manifest pin (`flask==3.1.1`), from `package.json` (`^4.18.2`), or from the installed metadata (`pip show flask`, `npm ls express`). If the pin is a range, report the range and say so — do not silently claim a version.

No framework is a valid answer. A stdlib HTTP server is a framework-less project, and the analysis still applies.

## 3. Database detection

Look for the driver, the connection string, and the schema.

| Signal | Database |
|---|---|
| `sqlite3`, `.db`/`.sqlite` files, `sqlite:///` | SQLite |
| `psycopg2`, `asyncpg`, `pg`, `postgres://` | PostgreSQL |
| `mysqlclient`, `pymysql`, `mysql2` | MySQL |
| `mongodb`, `mongoose`, `pymongo` | MongoDB |
| `SQLAlchemy`, `Prisma`, `Sequelize`, `TypeORM`, `GORM` | ORM — report the ORM **and** the underlying DB |

**Table discovery** — three sources, in order of reliability:

1. ORM models: `class X(db.Model)` → `__tablename__`, or `db.Table('name')`, or Prisma `model X {}`.
2. Raw DDL: `CREATE TABLE IF NOT EXISTS <name>` in migration, bootstrap or connection code.
3. Query strings: `FROM <name>`, `INSERT INTO <name>`, `UPDATE <name>`.

Report the union. A table that exists only in a `CREATE TABLE` and never in a query is still a table.

## 4. Domain detection

The domain is what the app *does*, read from route names, entity names and field vocabulary — not from the README, which may lie or be outdated.

Method:
1. List the resource nouns from routes: `/produtos`, `/pedidos`, `/usuarios` → produtos, pedidos, usuarios.
2. List the entities from models/tables.
3. Intersect. The intersection is the domain.
4. Describe it in one line: `<kind of system> (<main resources>)`.

Examples:
- `E-commerce API (produtos, pedidos, usuários)` — resources form a purchase flow.
- `LMS API (courses, enrollments, payments)` — resources form an education/commerce flow.
- `Task Manager API (tasks, users, categories)` — resources form a work-tracking flow.

If the resources do not form a coherent flow, say what they are and flag that the domain is mixed. That itself is a finding (God Module).

## 5. Architecture mapping

Classify into one of three shapes, and justify with counts.

| Shape | Evidence | Typical verdict |
|---|---|---|
| **Monolithic** | ≤ 5 source files, or one file holding routing + logic + queries | Total absence of separation |
| **Partial layers** | directories like `models/`, `routes/`, `services/` exist, but logic still lives in routes | Separation exists on paper, leaks in practice |
| **Layered** | each layer has one responsibility and imports only downward | Refactor is local, not structural |

Then measure the leak, per file:

- lines of code (`wc -l`)
- number of distinct responsibilities in the file (routing / validation / business rule / persistence / formatting / config)
- longest function

A file over ~250 LOC with ≥ 3 responsibilities is a God Module candidate — confirm it in Phase 2, do not report it from this count alone.

## 6. Booting the project (needed for the contract baseline)

Phase 1 requires the app to run. Boot it the way the project intends, on a port you control.

### Port collisions are normal

`5000` is taken by AirPlay Receiver on macOS (`ControlCenter`). `3000`, `8000` and `8080` are commonly occupied too. Never conclude "the app is broken" from an `Address already in use`; check the listener first:

```bash
lsof -nP -iTCP:5000 -sTCP:LISTEN
```

If the port is taken and the app hardcodes it, that is itself a finding (AP-19: hardcoded port). Boot on a free port via a wrapper instead of editing source:

```bash
# Flask / FastAPI: import the app object, run on another port
python3 -c "import app as m; m.app.run(port=5050, debug=False, use_reloader=False)"
uvicorn main:app --port 5050
```

```bash
# Express: honour PORT if the code reads it, otherwise wrap
PORT=3050 node src/app.js
node -e "process.env.PORT=3050; require('./src/app.js')"
```

### Per-stack setup

| Stack | Install | Seed | Run |
|---|---|---|---|
| Python + pip | `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` | `python seed.py` if present | see wrapper above |
| Node + npm | `npm install` | automatic in most seeds | `npm start` or `node src/app.js` |

**npm 12+ blocks install scripts by default.** A native module (`sqlite3`, `bcrypt`, `sharp`) will fail to load with `Could not locate the bindings file`. Fix it explicitly, and record that you did:

```bash
npm install-scripts approve <pkg>
npm rebuild <pkg>
```

## 7. Building the contract spec

Enumerate **every** route. Sources: route decorators, `app.add_url_rule`, blueprint registrations, Express `app.get/post/...`, or the framework's route table.

One line per request in `spec.txt`:

```
GET /produtos
GET /produtos/1
POST /produtos {"nome":"X","preco":10,"estoque":5}
PUT /pedidos/1/status {"status":"aprovado"}
```

Rules:
- Use real ids that exist after seeding. If you do not know them, create the resource first and use the id the API returns.
- **Capture against a clean, freshly seeded database.** A baseline taken on a dirty database records the wrong statuses for stateful steps — a `DELETE` of an id that does not exist returns 404, and the same request on a clean database returns 200. That mismatch looks like a regression in Phase 3 when it is an error in Phase 1.
- Never use an email or password from a seed you did not create — create your own fixture (`*@example.com`) so the spec is portable and carries no personal data.
- Include at least one write per resource, so Phase 3 cannot "pass" by making writes silently fail.
- Include the endpoints you suspect are vulnerabilities. You need their baseline before you can justify removing them.
- Prefer requests that do not depend on a specific id. When the id is unavoidable (a seeded record), state it in the spec comment so the next reader knows the coupling.
