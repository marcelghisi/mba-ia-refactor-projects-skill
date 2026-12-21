# 05 — Refactoring Playbook

14 transformations. Each has: when to apply, the before/after shape, and how to verify it landed. Examples are shown in Python and Node where both are relevant — the pattern is the point, not the syntax.

---

## T-01 — Extract the configuration module

**Fixes** AP-01, AP-19, AP-23. **When** any literal secret, port, origin list or tunable threshold sits in source.

### Before (Python)
```python
app = Flask(__name__)
app.config["SECRET_KEY"] = "minha-chave-super-secreta-123"
app.config["DEBUG"] = True
CORS(app)
app.run(host="0.0.0.0", port=5000, debug=True)

desconto = 0
if faturamento > 10000:
    desconto = faturamento * 0.1
```

### After (Python)
```python
# config/settings.py
import os

class Settings:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
    DATABASE_PATH = os.environ.get("DATABASE_PATH", "loja.db")
    CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
    ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN")

    # business thresholds, named
    DESCONTO_ALTO = 10000
    DESCONTO_MEDIO = 5000
    DESCONTO_BAIXO = 1000
    TAXA_DESCONTO_ALTO = 0.10
    TAXA_DESCONTO_MEDIO = 0.05
    TAXA_DESCONTO_BAIXO = 0.02

    @classmethod
    def validate(cls):
        if not cls.SECRET_KEY:
            raise RuntimeError("SECRET_KEY is required")
```

```python
# services/relatorio_service.py
from config.settings import Settings as S

def _desconto(faturamento):
    if faturamento > S.DESCONTO_ALTO:
        return faturamento * S.TAXA_DESCONTO_ALTO
    if faturamento > S.DESCONTO_MEDIO:
        return faturamento * S.TAXA_DESCONTO_MEDIO
    if faturamento > S.DESCONTO_BAIXO:
        return faturamento * S.TAXA_DESCONTO_BAIXO
    return 0
```

### Before (Node)
```js
const config = {
    dbPass: "senha_super_secreta_prod_123",
    paymentGatewayKey: "pk_live_1234567890abcdef",
    port: 3000
};
```

### After (Node)
```js
// src/config/index.js
const required = (name) => {
    const v = process.env[name];
    if (!v) throw new Error(`${name} is required`);
    return v;
};

module.exports = {
    port: Number(process.env.PORT || 3000),
    database: { path: process.env.DATABASE_PATH || ':memory:' },
    payment: { gatewayKey: required('PAYMENT_GATEWAY_KEY') },
    adminToken: required('ADMIN_TOKEN'),
    corsOrigins: (process.env.CORS_ORIGINS || '').split(',').filter(Boolean)
};
```

Plus `.env.example` listing every key with a placeholder, and `.env` in `.gitignore`.

**Verify** `grep -rn "pk_live_\|super-secreta\|super_secreta" .` returns nothing outside `.env.example`.

---

## T-02 — Parameterize the queries

**Fixes** AP-02. **When** any variable reaches a query string.

### Before
```python
cursor.execute("SELECT * FROM produtos WHERE id = " + str(id))
cursor.execute(
    "INSERT INTO produtos (nome, preco) VALUES ('" + nome + "', " + str(preco) + ")"
)
```

### After
```python
cursor.execute("SELECT * FROM produtos WHERE id = ?", (id,))
cursor.execute(
    "INSERT INTO produtos (nome, preco) VALUES (?, ?)",
    (nome, preco),
)
```

Dynamic filters: build the **clause**, never the **value**.

```python
def buscar_produtos(termo, categoria=None):
    clauses, params = ["1=1"], []
    if termo:
        clauses.append("(nome LIKE ? OR descricao LIKE ?)")
        params += [f"%{termo}%", f"%{termo}%"]
    if categoria:
        clauses.append("categoria = ?")
        params.append(categoria)
    cursor.execute(f"SELECT * FROM produtos WHERE {' AND '.join(clauses)}", params)
```

Node: `db.get("SELECT ... WHERE id = ?", [id], cb)` — the existing code already uses this; the defect is Python-only in practice.

**Verify** `grep -n 'execute(.*+"' models/` returns nothing.

---

## T-03 — Split the God Module

**Fixes** AP-03. **When** one file holds persistence + rules + formatting for several domains.

### Before
```
models.py   (314 lines)
  get_todos_produtos, get_produto_por_id, criar_produto, atualizar_produto, deletar_produto
  get_todos_usuarios, login_usuario, criar_usuario
  criar_pedido, get_pedidos_usuario, get_todos_pedidos, atualizar_status_pedido
  relatorio_vendas, buscar_produtos
```

### After
```
models/produto_model.py    -> 5 functions, only SQL + row mapping
models/usuario_model.py    -> 4 functions
models/pedido_model.py     -> 4 functions, plus itens
services/produto_service.py -> validation + orchestration
services/pedido_service.py  -> stock rule, total, transaction
services/relatorio_service.py -> aggregation + discount rule
```

**Procedure**
1. Group functions by **aggregate** (the noun they operate on), not by call order.
2. Move them file by file, running the app after each move.
3. Do not rewrite the SQL in this step — T-02 is a separate, smaller change. Mixing a move with a rewrite makes both unverifiable.

**Verify** no file over ~250 LOC with more than one responsibility; every original function still exists somewhere (`grep -rn "def get_produto_por_id"`).

---

## T-04 — Extract the service layer

**Fixes** AP-07, AP-08. **When** a route handler contains a domain rule.

### Before
```python
def criar_pedido():
    dados = request.get_json()
    usuario_id = dados.get("usuario_id")
    itens = dados.get("itens", [])
    if not usuario_id:
        return jsonify({"erro": "Usuario ID é obrigatório"}), 400
    if not itens:
        return jsonify({"erro": "Pedido deve ter pelo menos 1 item"}), 400

    resultado = models.criar_pedido(usuario_id, itens)   # stock rule lives in SQL
    if "erro" in resultado:
        return jsonify({"erro": resultado["erro"], "sucesso": False}), 400

    print("ENVIANDO EMAIL: Pedido " + str(resultado["pedido_id"]))
    return jsonify({"dados": resultado, "sucesso": True}), 201
```

### After
```python
# services/pedido_service.py
class EstoqueInsuficienteError(AppError):
    status = 400
    def __init__(self, nome):
        super().__init__(f"Estoque insuficiente para {nome}")

class PedidoService:
    def __init__(self, pedido_repo, produto_repo, notifier):
        self.pedido_repo = pedido_repo
        self.produto_repo = produto_repo
        self.notifier = notifier

    def criar(self, usuario_id, itens):
        if not itens:
            raise ValidacaoError("Pedido deve ter pelo menos 1 item")
        total = self._validar_estoque(itens)
        pedido_id = self.pedido_repo.criar(usuario_id, itens, total)
        self.notifier.pedido_criado(pedido_id, usuario_id)
        return {"pedido_id": pedido_id, "total": total}

    def _validar_estoque(self, itens):
        total = 0
        for item in itens:
            produto = self.produto_repo.get_por_id(item["produto_id"])
            if produto is None:
                raise ValidacaoError(f"Produto {item['produto_id']} não encontrado")
            if produto["estoque"] < item["quantidade"]:
                raise EstoqueInsuficienteError(produto["nome"])
            total += produto["preco"] * item["quantidade"]
        return total
```

```python
# controllers/pedido_controller.py
def criar_pedido():
    dados = request.get_json(silent=True) or {}
    if not dados.get("usuario_id"):
        raise ValidacaoError("Usuario ID é obrigatório")
    resultado = current_app.pedido_service.criar(
        dados["usuario_id"], dados.get("itens", [])
    )
    return jsonify({"dados": resultado, "sucesso": True,
                    "mensagem": "Pedido criado com sucesso"}), 201
```

Node equivalent: `checkout.service.js` exports `checkout(payload, deps)`, throws `PaymentDeclinedError`, and the controller only maps errors to status codes.

**Verify** `grep -n "SELECT\|db\." controllers/` returns nothing.

---

## T-05 — Thin routes, explicit controller

**Fixes** AP-07, AP-14, AP-16. **When** a route both parses and decides.

### Before (Node — 50 lines in one handler, business logic inline)
```js
app.post('/api/checkout', (req, res) => {
    let u = req.body.usr, e = req.body.eml, cid = req.body.c_id, cc = req.body.card;
    if (!u || !e || !cid || !cc) return res.status(400).send("Bad Request");
    // ... nested callbacks doing payment, enrollment, audit
});
```

### After
```js
// routes/index.js
router.post('/checkout', checkoutController.checkout);

// controllers/checkout.controller.js
exports.checkout = async (req, res, next) => {
    try {
        const result = await checkoutService.checkout(req.body, req.app.locals.deps);
        res.status(201).json(result);
    } catch (err) { next(err); }
};

// services/checkout.service.js
exports.checkout = async ({ usr, eml, pwd, c_id, card }, { db, payments, logger }) => {
    if (!usr || !eml || !c_id || !card) throw new ValidationError('Bad Request');
    const course = await db.courses.findActive(c_id);
    if (!course) throw new NotFoundError('Curso não encontrado');
    // ... the whole flow, transactional, no req/res in sight
    return { msg: 'Sucesso', enrollment_id: enrollmentId };
};
```

**Deduplicate validation** at the same time: create/update share one validator.

```python
# services/produto_service.py
def validar(dados, *, parcial=False):
    erros = []
    if not parcial or "nome" in dados:
        nome = (dados.get("nome") or "").strip()
        if not nome:
            erros.append("Nome é obrigatório")
        elif not 2 <= len(nome) <= 200:
            erros.append("Nome deve ter entre 2 e 200 caracteres")
    # ... preco, estoque, categoria
    if erros:
        raise ValidacaoError(erros)
```

**Verify** every route function is ≤ ~15 lines; no `request.get_json` appears twice with the same checks.

---

## T-06 — Centralized error handling

**Fixes** AP-15. **When** every handler repeats `try/except`.

### Before
```python
def listar_produtos():
    try:
        ...
    except Exception as e:
        print("ERRO: " + str(e))
        return jsonify({"erro": str(e)}), 500
```

### After
```python
# errors.py
class AppError(Exception):
    status = 500
    def __init__(self, message, status=None):
        super().__init__(message)
        self.message = message
        if status:
            self.status = status

class ValidacaoError(AppError):
    status = 400

class NaoEncontradoError(AppError):
    status = 404
```

```python
# middlewares/error_handler.py
def register(app):
    @app.errorhandler(AppError)
    def handle(err):
        return jsonify({"erro": err.message, "sucesso": False}), err.status

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        app.logger.exception("unhandled")
        return jsonify({"erro": "Erro interno", "sucesso": False}), 500
```

The handler becomes: `produtos = service.listar(); return jsonify({"dados": produtos, "sucesso": True}), 200`.

Node: `app.use(errorHandler)` as the **last** middleware, with `next(err)` everywhere and a typed error carrying `status`.

**Verify** `grep -rn "except Exception" .` count drops sharply; `grep -rn "str(e)" .` returns nothing in a response.

---

## T-07 — Password hashing with salt

**Fixes** AP-04. **When** passwords are stored plaintext, MD5, SHA1 or a hand-rolled "hash".

### Before
```python
import hashlib
def set_password(self, pwd):
    self.password = hashlib.md5(pwd.encode()).hexdigest()
```

```js
function badCrypto(pwd) {
    let hash = "";
    for (let i = 0; i < 10000; i++) hash += Buffer.from(pwd).toString('base64').substring(0, 2);
    return hash.substring(0, 10);
}
```

### After (Python)
```python
from werkzeug.security import generate_password_hash, check_password_hash

def set_password(self, pwd):
    self.password = generate_password_hash(pwd, method="pbkdf2:sha256:600000")

def check_password(self, pwd):
    return check_password_hash(self.password, pwd)
```

### After (Node)
```js
const bcrypt = require('bcrypt');
const hashPassword = (pwd) => bcrypt.hash(pwd, 12);
const verifyPassword = (pwd, hash) => bcrypt.compare(pwd, hash);
```

**Migration of existing rows** — never silently break existing users. Two acceptable options:

1. Add a `password_algo` column; on login, if `algo == 'legacy'` and the plaintext/md5 matches, rehash and store the new hash.
2. Rehash everything at deploy time from a known plaintext set — only when the dataset is a seed.

**Also** stop returning the hash: `to_dict()` must not include `password`. The login response returns an identity, not a credential.

**Verify** the DB column no longer contains the seed password; `check_password` works for a newly created user.

---

## T-08 — Eliminate N+1

**Fixes** AP-13. **When** a query runs inside a loop over rows.

### Before
```python
for row in rows:
    cursor2.execute("SELECT * FROM itens_pedido WHERE pedido_id = " + str(row["id"]))
    for item in cursor2.fetchall():
        cursor3.execute("SELECT nome FROM produtos WHERE id = " + str(item["produto_id"]))
```

### After (one query, grouped in memory)
```python
def get_todos_pedidos():
    cursor.execute("""
        SELECT p.id, p.usuario_id, p.status, p.total, p.criado_em,
               i.produto_id, i.quantidade, i.preco_unitario, pr.nome AS produto_nome
        FROM pedidos p
        LEFT JOIN itens_pedido i ON i.pedido_id = p.id
        LEFT JOIN produtos pr ON pr.id = i.produto_id
        ORDER BY p.id
    """)
    pedidos = {}
    for row in cursor.fetchall():
        pedido = pedidos.setdefault(row["id"], {
            "id": row["id"], "usuario_id": row["usuario_id"],
            "status": row["status"], "total": row["total"],
            "criado_em": row["criado_em"], "itens": [],
        })
        if row["produto_id"] is not None:
            pedido["itens"].append({
                "produto_id": row["produto_id"],
                "produto_nome": row["produto_nome"] or "Desconhecido",
                "quantidade": row["quantidade"],
                "preco_unitario": row["preco_unitario"],
            })
    return list(pedidos.values())
```

ORM equivalent: eager loading instead of lazy per-row access.
```python
from sqlalchemy.orm import joinedload
tasks = Task.query.options(joinedload(Task.user), joinedload(Task.category)).all()
```

Aggregates: one `GROUP BY` instead of a query per group.

**Verify** query count does not grow with row count. Log the SQL count for 1 row and for 10 rows; it must be identical.

---

## T-09 — Transaction boundary

**Fixes** AP-11. **When** one operation writes to 2+ tables.

### Before
```python
cursor.execute("INSERT INTO pedidos ...")
for item in itens:
    cursor.execute("INSERT INTO itens_pedido ...")
    cursor.execute("UPDATE produtos SET estoque = estoque - ? ...")
db.commit()
```

If the third item fails, the order exists with partial items and decremented stock.

### After
```python
def criar(self, usuario_id, itens, total):
    db = get_db()
    try:
        db.execute("BEGIN")
        pedido_id = self._inserir_pedido(db, usuario_id, total)
        for item in itens:
            self._inserir_item(db, pedido_id, item)
            self._baixar_estoque(db, item)
        db.commit()
        return pedido_id
    except Exception:
        db.rollback()
        raise
```

Node with `sqlite3`: wrap in `db.serialize` + explicit `BEGIN`/`COMMIT`/`ROLLBACK`, or use a `withTransaction(db, fn)` helper.

**Delete cascade** — when deleting a parent, delete or reassign children in the same transaction. A `DELETE FROM users` that leaves `enrollments` and `payments` orphaned is this defect.

**Verify** inject a failure on the last write; the database must be unchanged.

---

## T-10 — App factory and dependency injection

**Fixes** AP-09, AP-10. **When** the connection is a module-level global, or collaborators are constructed inside handlers.

### Before
```python
db_connection = None
def get_db():
    global db_connection
    if db_connection is None:
        db_connection = sqlite3.connect(db_path, check_same_thread=False)
    return db_connection
```

```python
manager = new AppManager();   // constructs its own db
manager.setupRoutes(app);
```

### After (Python)
```python
def create_app(settings=None):
    settings = settings or Settings()
    settings.validate()
    app = Flask(__name__)
    app.config.update(SECRET_KEY=settings.SECRET_KEY, DEBUG=settings.DEBUG)

    db = Database(settings.DATABASE_PATH)
    produto_repo = ProdutoRepository(db)
    app.produto_service = ProdutoService(produto_repo)
    app.pedido_service = PedidoService(PedidoRepository(db), produto_repo, Notifier())

    register_routes(app)
    register_error_handlers(app)
    return app
```

Dependencies hang off `app`, are created once, and are injected into services. No module-level mutable state.

### After (Node)
```js
// src/app.js
function createApp(deps) {
    const app = express();
    app.use(express.json());
    app.locals.deps = deps;
    app.use('/api', routes);
    app.use(errorHandler);
    return app;
}

// src/server.js
const db = createDb(config.database);
const app = createApp({ db, payments: new PaymentGateway(config.payment), logger });
app.listen(config.port);
```

**Verify** two app instances can be created in one process without sharing state (a test can do this).

---

## T-11 — Replace deprecated APIs

**Fixes** AP-22. **When** the catalog table matches.

```python
# before
created_at = db.Column(db.DateTime, default=datetime.utcnow)
task = Task.query.get(task_id)
app.run(debug=True)

# after
from datetime import datetime, timezone
created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
task = db.session.get(Task, task_id)
app.run(debug=settings.DEBUG)
```

```js
// before
res.send({ msg: "ok" });
const buf = new Buffer(data);

// after
res.json({ msg: "ok" });
const buf = Buffer.from(data);
```

**Watch for the schema consequence**: `utcnow()` returned naive datetimes; `now(timezone.utc)` returns aware ones. Comparisons against existing naive columns will raise `TypeError`. Either keep the column naive (store `datetime.now(timezone.utc).replace(tzinfo=None)`) or migrate the column. Choose one and say which.

**Verify** the runtime warning is gone; `grep -rn "utcnow\|\.query\.get(" .` returns nothing.

---

## T-12 — Protect or remove the dangerous endpoint

**Fixes** AP-05, AP-12. **When** an endpoint is the vulnerability, or an admin surface has no guard.

**Decision rule**

| The endpoint | Action |
|---|---|
| Executes caller-supplied SQL | **Remove.** No parameterization makes this safe. |
| Wipes the database | **Remove.** Replace with a CLI script. |
| Exposes financial/aggregate data | **Protect** with a token from config. |
| Destroys a resource | **Protect** with a token from config. |

### Protect
```python
# middlewares/auth.py
from functools import wraps
from flask import request, current_app
from errors import AppError

class NaoAutorizadoError(AppError):
    status = 401

def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        token = request.headers.get("X-Admin-Token")
        if not token or token != current_app.config["ADMIN_TOKEN"]:
            raise NaoAutorizadoError("Credencial administrativa inválida")
        return fn(*a, **kw)
    return wrapper
```

```js
// middlewares/adminAuth.js
module.exports = (config) => (req, res, next) => {
    if (req.get('X-Admin-Token') !== config.adminToken) {
        return res.status(401).json({ error: 'Unauthorized' });
    }
    next();
};
```

### Remove and replace
```python
# scripts/reset_db.py — the capability survives, without an HTTP surface
"""Uso: python -m scripts.reset_db --yes"""
```

**Verify** the protected route returns 401 without the header and 200 with it; the removed route returns 404 and the replacement script works.

---

## T-13 — Pagination

**Fixes** AP-17. **When** a collection endpoint returns every row.

### Before
```python
def listar_produtos():
    produtos = models.get_todos_produtos()
    return jsonify({"dados": produtos, "sucesso": True}), 200
```

### After
```python
def listar_produtos():
    limit, offset = parse_pagination(request.args)   # defaults 50, max 200
    total = produto_repo.count()
    produtos = produto_repo.listar(limit=limit, offset=offset)
    return jsonify({
        "dados": produtos,
        "sucesso": True,
        "paginacao": {"limit": limit, "offset": offset, "total": total},
    }), 200
```

**Contract note** — adding a key is backward compatible; removing or renaming `dados` is not. Keep `dados` exactly as it was.

**Verify** `GET /produtos?limit=1` returns 1 item and a `total` larger than 1.

---

## T-14 — Structured logging with redaction

**Fixes** AP-18, AP-06. **When** `print`/`console.log` is the logging strategy, or PII reaches the log.

### Before
```python
print("Login bem-sucedido: " + email)
print("ENVIANDO EMAIL: Pedido " + str(id))
console.log(`Processando cartão ${cc} na chave ${config.paymentGatewayKey}`)
```

### After
```python
# utils/logger.py
import logging, re

REDACT = [
    (re.compile(r"\b\d{12,19}\b"), "[card]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
]

class RedactingFilter(logging.Filter):
    def filter(self, record):
        msg = record.getMessage()
        for pattern, tag in REDACT:
            msg = pattern.sub(tag, msg)
        record.msg, record.args = msg, ()
        return True

def get_logger(name):
    logger = logging.getLogger(name)
    logger.addFilter(RedactingFilter())
    return logger
```

```python
logger.info("login ok", extra={"user_id": user_id})
logger.info("pedido criado", extra={"pedido_id": pedido_id})
```

Node: `pino` with `redact: ['req.headers.authorization', '*.card', '*.email']`.

**Verify** trigger a login and a checkout; the log contains ids and no email, no card, no key.

---

## Order of application

Apply in severity order, and **stop after each step to run the app**. A refactor that is not running is not a refactor.

1. T-01 config (everything else depends on it)
2. T-02 parameterized queries
3. T-07 password hashing
4. T-12 protect/remove endpoints
5. T-03 split God Module
6. T-04 service layer
7. T-05 thin routes
8. T-09 transactions
9. T-08 N+1
10. T-06 error handling
11. T-13 pagination
12. T-14 logging
13. T-11 deprecated APIs
14. naming, magic numbers, dead code (last, they touch everything)
