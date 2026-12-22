# 02 — Anti-pattern Catalog

23 entries. Each has a **deterministic detection signal** (grep-able or AST-visible), the severity in the challenge's scale, and the playbook transformation that fixes it.

## Severity scale

| Level | Meaning |
|---|---|
| **CRITICAL** | Breaks correctness or exposes sensitive data. Credentials in source, injection, passwords recoverable, an endpoint that is itself the vulnerability, total collapse of responsibility separation. |
| **HIGH** | Strong MVC/SOLID violation. Business rules trapped in transport, no injection boundary, mutable global state, multi-step writes without a transaction, authentication that does not authenticate. |
| **MEDIUM** | Standardization, duplication, moderate performance. N+1, duplicated validation, swallowed errors, missing pagination, logging misuse, permissive CORS. |
| **LOW** | Readability. Magic numbers, naming, dead code, deprecated APIs. |

When a finding could be two levels, take the lower one and say why. Inflation is the most common failure mode of an audit.

---

## CRITICAL

### AP-01 — Hardcoded Credentials

**Signals**
```
SECRET_KEY\s*=\s*["'][^"']+["']
(password|passwd|pwd|dbPass|apiKey|api_key|token|secret)\s*[:=]\s*["'][^"']+["']
pk_live_|sk_live_|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}
smtplib.*login\([^)]*["'][^"']+["']
```
JavaScript adds three shapes the Python-oriented patterns miss:
```
\bpass\s*:\s*["'][^"']+["']        # object property, not an identifier binding
\|\|\s*["'][^"']+["']              # fallback default: `pwd || "123456"`
\?\?\s*["'][^"']+["']              # nullish fallback, same defect
```
Also: a literal assigned as a **dict key** (`app.config["SECRET_KEY"] = "..."`). Dict keys and JS object properties are the two shapes automated scanners miss and they are the most common.

**False positives** — `"changeme"`, `os.environ.get(...)`, `process.env.X || ''`, `.env.example` placeholders, test fixtures with obviously fake values. A `||` fallback is *not* always a finding: `process.env.PORT || '3000'` is fine, `pwd || '123456'` is a hardcoded credential. Judge by what the value is used for.

**Impact** — anyone with read access to the repo has production access.

**Fix** — T-01.

### AP-02 — SQL Injection by Concatenation

**Signals**
```
execute\(\s*["'][^"']*["']\s*\+
execute\(f["']
execute\(\s*["'][^"']*%s[^"']*["']\s*%
"\s*\+\s*(str\(|id\b|termo|nome|categoria)
```
Any query string built with `+`, f-string, `%` or `.format()` where a variable reaches it.

**False positives** — concatenation of a **constant** (a static `WHERE` clause chosen from an allowlist) is safe. Parameter binding (`?`, `%s` with a tuple, `$1`) is safe.

**Impact** — full database read/write; in SQLite, often file read.

**Fix** — T-02.

### AP-03 — God Class / God Module

**Signals**
- one file > ~250 LOC
- ≥ 3 distinct responsibilities in that file: routing, validation, business rule, persistence, formatting, configuration
- a class whose methods touch the database, the HTTP layer and the domain at once

**False positives** — a genuinely large but cohesive module (a single domain with many fields) is not a God Module. The test is **responsibility count**, not line count.

**Impact** — nothing can be tested or changed in isolation.

**Fix** — T-03.

### AP-04 — Plaintext or Weak Password Storage

**Signals**
```
hashlib\.md5\(|hashlib\.sha1\(|createHash\(['"]md5
senha\s+TEXT|pass\s+TEXT               # schema with no length/format intent
WHERE.*senha\s*=\s*["']
password\s*==|senha\s*==|stored\s*===\s*plain|pass\s*===\s*
base64.*password|password.*base64
```
**False positives** — MD5 used as a **cache key** or non-security checksum is not this finding. Only password/auth use counts. And `password TEXT` / `pass TEXT` is the *correct* column type for a bcrypt/scrypt/argon2 hash, which is also TEXT — so a `TEXT` column is only a signal when the code stores or compares a raw value, not when it stores a hash.

**Impact** — every password is recoverable from a database dump, often instantly.

**Fix** — T-07.

### AP-05 — Unauthenticated Destructive or Arbitrary-Execution Endpoint

**Signals**
```
@app\.(route|post)\(["'][^"']*(admin|reset|debug|exec|query)
request\.get_json\(\).*sql
cursor\.execute\(\s*(query|sql|dados\.get)
DELETE FROM|DROP TABLE|TRUNCATE
app\.delete\(.*\)  without auth middleware
```
**Impact** — arbitrary code/data execution by anyone who can reach the port.

**Fix** — T-12. This is the one case where removing the endpoint is correct.

### AP-06 — Sensitive Data Exposure

**Signals**
```
["'](senha|password|passwd|secret|secret_key|token)["']\s*:\s*
console\.log\(.*(card|cartão|cc\b|password|senha)
print\(.*(senha|password|secret|token)
to_dict.*password
```
Three shapes: the field appears in an API response, in a log line, or in an error payload (`return jsonify({"erro": str(e)})` can leak connection strings).

**Impact** — passwords, card numbers and secrets leave the system through the normal channel.

**Fix** — T-14 (logging) and T-04/T-05 (serialization boundary).

---

## HIGH

### AP-07 — Business Logic in Controller

**Signals**
- a route handler > ~40 lines
- a handler containing both validation and persistence
- domain rules (discount tiers, stock decrement, status transitions) inside the handler

**Impact** — the rule cannot be reused or tested without an HTTP request.

**Fix** — T-04, T-05.

### AP-08 — Missing Service Layer

**Signals**
- transport imports the data layer directly (`from models import ...` inside a route)
- no `services/` or `domain/` directory, or one that exists but is not imported by routes
- multi-step operations written inline in the handler

**Impact** — no place for a transaction, no seam for testing.

**Fix** — T-04.

### AP-09 — Global Mutable State / Connection Singleton

**Signals**
```
^global\s+\w+
^let\s+\w+\s*=\s*\{\}|^let\s+\w+\s*=\s*0
module\.exports\s*=\s*\{[^}]*\b(cache|state|total)
^db_connection\s*=\s*None
check_same_thread\s*=\s*False
```
**Impact** — shared state across requests; tests contaminate each other; no request isolation.

**Fix** — T-10.

### AP-10 — Missing Dependency Injection

**Signals**
- concrete collaborators constructed inside the handler (`NotificationService()`, `new AppManager()`)
- module-level imports of infrastructure in the domain layer
- no way to substitute a dependency in a test

**Fix** — T-10.

### AP-11 — Multi-step Write Without a Transaction

**Signals**
- 2+ `INSERT`/`UPDATE`/`DELETE` in one operation with no single commit/rollback boundary
- nested callbacks each writing independently (Node)
- a delete that leaves referencing rows orphaned

**Impact** — partial writes on failure; orphaned rows; totals that no longer reconcile.

**Fix** — T-09.

### AP-12 — Broken or Fake Authentication

**Signals**
```
['"]fake[-_]?token|token.*\+\s*str\(user\.id\)
if not user\.active|no auth decorator on admin routes
login.*WHERE.*senha\s*=\s*\?
token\s*!==\s*|token\s*==\s*          # non-constant-time credential compare
```
Also: a `/login` that returns a user object without issuing a verifiable credential; admin routes with no guard at all; a token that is a predictable string built from an id.

**Impact** — authentication is decorative; anyone is any user.

**Fix** — T-12.

---

## MEDIUM

### AP-13 — N+1 Query

**Signals**
```
for .*:\s*\n\s+.*\.(query|get|filter|findOne|find)\(
\.forEach\(.*=>\s*\{[\s\S]{0,200}?\.get\(
\.query\.get\(.*\)\s*$          # inside a loop over rows
```
**Impact** — response time grows linearly with row count; the classic production cliff.

**Fix** — T-08.

### AP-14 — Duplicated Validation or Serialization

**Signals**
- the same validation block in 2+ handlers (create/update pairs are the usual case)
- a row→dict mapping repeated 3+ times
- `to_dict` reimplemented inside a route instead of used from the model

**Impact** — a rule changes in one place and silently diverges in the other.

**Fix** — T-05.

### AP-15 — Broad Exception Swallowing

**Signals**
```
except\s*:\s*$                  # bare
except Exception as e:\s*\n\s+return.*500
catch\s*\(e\)\s*\{\s*\}
return jsonify\(\{"erro":\s*str\(e\)\}
```
Two distinct defects, often together: swallowing (bug becomes a 500 with no trace) and leaking (`str(e)` reaches the client).

**Fix** — T-06.

### AP-16 — Missing Input Validation on Route

**Signals**
- a handler that persists `request.get_json()` fields with no type/format/range check
- a create endpoint with no duplicate check where the schema has a unique column
- no length bound on a free-text field

**Fix** — T-05.

### AP-17 — Missing Pagination

**Signals**
```
SELECT \* FROM \w+["']\s*\)              # no LIMIT
\.query\.all\(\)|\.find\(\)|\.all\(\)
```
on a collection endpoint.

**Impact** — the endpoint works in development and dies in production.

**Fix** — T-13.

### AP-18 — print/console.log as Logging, and PII in Logs

**Signals**
```
^\s*print\(
console\.log\(
```
combined with user data, tokens, cards or emails in the message.

**Impact** — no levels, no correlation, no redaction; PII lands in stdout and in every log aggregator.

**Fix** — T-14.

### AP-23 — Permissive CORS

**Signals**
```
CORS\(app\)              # no origins argument
cors\(\)                 # no options
Access-Control-Allow-Origin.*\*
```
**False positive** — an explicitly scoped origin list (`CORS(app, origins=["https://app.example.com"])`) is not this finding.

**Impact** — any site can call the API with the user's credentials.

**Fix** — T-01 (configuration) — origins belong in config, not in code.

---

## LOW

### AP-19 — Magic Numbers and Magic Strings

**Signals** — numeric literals with domain meaning outside a named constant:
```
> 10000|> 5000|> 1000        # thresholds
\* 0\.1|\* 0\.05|\* 0\.02    # rates
port\s*=\s*\d{4}
["'](PAID|DENIED|pendente|aprovado)["']
```
**Impact** — the rule is invisible; nobody can tell whether 10000 means revenue or item count.

**Fix** — T-01.

### AP-20 — Poor Naming

**Signals**
- identifiers of 1–2 characters in non-loop scope (`u`, `e`, `p`, `cc`, `cid`)
- shadowing a builtin (`id`, `list`, `type`, `data`)
- domain terms abbreviated beyond recognition (`usr`, `eml`, `pwd`, `c_id`)
- `cursor2`, `cursor3`, `dados2`

**Fix** — naming pass during T-03/T-04. No separate transformation.

### AP-21 — Dead Code / Unused Imports

**Signals**
```
import (json|os|sys|time|math|hashlib)\b   # then never referenced
require\(['"]...['"]\)                      # unused binding
```
plus functions defined and never called, and modules that exist but nothing imports.

**Fix** — prune during the transformation that touches the file.

### AP-22 — Deprecated API

**Signals and replacements**

| Deprecated | Replacement | Since |
|---|---|---|
| `datetime.utcnow()` | `datetime.now(timezone.utc)` | Python 3.12 |
| `datetime.utcfromtimestamp()` | `datetime.fromtimestamp(ts, timezone.utc)` | Python 3.12 |
| `Model.query.get(id)` | `db.session.get(Model, id)` | SQLAlchemy 2.0 |
| `Model.query.filter_by()` in new code | `db.session.execute(select(...))` | SQLAlchemy 2.0 |
| `app.run(debug=True)` in entrypoint | `FLASK_DEBUG` via config/env | Flask 2.x |
| `@app.before_first_request` | lifespan / app factory | Flask 2.3 |
| `new Buffer(x)` | `Buffer.from(x)` | Node 8 |
| `res.send(object)` | `res.json(object)` | Express 4 |
| `req.param()` | `req.params` / `req.query` | Express 4 |
| `body-parser` as separate dep | `express.json()` | Express 4.16 |
| `crypto.createCipher` | `crypto.createCipheriv` | Node 10 |
| `hashlib.md5` for security | `werkzeug.security` / `bcrypt` / `argon2` | — |

**Impact** — silent breakage on the next runtime upgrade, and in the `utcnow` case, an actual runtime warning today.

**Fix** — T-11.

---

## Detection order

Walk the code in this order; it keeps findings coherent and avoids reporting a symptom as a cause.

1. Entry point — configuration, secrets, debug flags, route registration
2. Routing — endpoint inventory, auth guards
3. Controllers — AP-07, AP-14, AP-16, AP-15
4. Data access — AP-02, AP-13, AP-11, AP-17
5. Models — AP-04, AP-06
6. Utils/config — AP-01, AP-09, AP-19, AP-21, AP-22
7. Cross-cutting — AP-03, AP-05, AP-12, AP-18, AP-23
