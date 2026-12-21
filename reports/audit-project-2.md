# Architecture Audit Report

**Project:** ecommerce-api-legacy
**Stack:** JavaScript (Node.js) + Express ^4.18.2
**Files:** 3 analyzed | ~180 lines of code
**Date:** 2026-12-21
**Auditor:** refactor-arch (Phase 2)

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 6 |
| HIGH | 4 |
| MEDIUM | 4 |
| LOW | 4 |
| **Total** | **18** |

**Architecture verdict:** A textbook God Class. `AppManager` owns the database connection, the schema, the seed data, the three routes, the payment rule, the enrollment flow, the financial aggregation and the user deletion. `utils.js` holds the entire configuration as literals plus two mutable module globals. `app.js` constructs the manager and starts listening, so the app cannot be instantiated without binding a port. There is no controller, no service, no model and no error middleware — the callback chain inside `POST /api/checkout` *is* the architecture. The target is `config/`, `db/`, `models/`, `services/`, `controllers/`, `routes/`, `middlewares/`, with `createApp()` separated from `listen()`.

## Findings

### [CRITICAL] Hardcoded Credentials and Payment Key — AP-01

**File:** `src/utils.js:1-7`

**Description:** The configuration object holds the database user, the database password, a live-prefixed payment gateway key (`pk_live_…`) and an SMTP user as string literals. It is exported and imported by `app.js` and `AppManager.js`.

**Impact:** A live payment key in source control is a financial exposure, not just a code smell: whoever reads the repository can charge cards through the merchant account. The database password is likewise reusable elsewhere.

**Recommendation:** T-01 — every value from `process.env`, validated at startup, with `.env.example` holding placeholders. The payment key must be rotated, not merely moved.

---

### [CRITICAL] God Class — AP-03

**File:** `src/AppManager.js:4-139`

**Description:** One class, 141 lines, six responsibilities: creates the SQLite connection (`:7`), defines five tables and seeds them (`10-23`), registers every route (`25-138`), implements the payment decision (`46`), performs the enrollment and audit writes (`50-63`), aggregates the financial report (`80-129`) and deletes users (`131-137`).

**Impact:** Nothing here can be tested without an in-memory database and an Express app. The class must be instantiated to reach any single behaviour, and every new route grows the same file.

**Recommendation:** T-03 — split into `db/connection.js`, `models/*.model.js`, `services/{checkout,report,user}.service.js` and `controllers/*.controller.js`.

---

### [CRITICAL] Broken Password Handling — AP-04

**File:** `src/utils.js:17-23`; `src/AppManager.js:68-69`

**Description:** `badCrypto` concatenates the base64 of the password 10 000 times and keeps 10 characters. It is deterministic, unsalted, and its output space is a 10-character prefix of a repeating 2-character substring — in practice, a handful of distinct values for the entire user base. When the caller sends no password, it falls back to the literal `"123456"`. The seeded user's password is `'123'` in clear text (`AppManager.js:18`).

**Impact:** Every stored password is either guessable from its hash or trivially recovered. Two users with passwords starting with the same bytes receive the same "hash", so one credential opens the other account.

**Recommendation:** T-07 — `bcrypt` with a per-password salt and cost 12, plus a legacy-upgrade path for the seeded row.

---

### [CRITICAL] Sensitive Data in Logs — AP-06

**File:** `src/AppManager.js:45`

**Description:** The checkout handler logs the full card number and the payment gateway key on every purchase attempt, before any decision is made.

**Impact:** A PCI-DSS violation and a direct fraud vector. Card numbers and a live merchant key accumulate in stdout, container logs and any log aggregator, where they outlive the request and are readable by anyone with log access.

**Recommendation:** T-14 — never log the card; log the last four digits or a payment id. Redact the key at the logger boundary.

---

### [CRITICAL] Authentication That Does Not Authenticate — AP-12

**File:** `src/AppManager.js:28-78`, `:80-129`, `:131-137`

**Description:** `POST /api/checkout` accepts `pwd` but never verifies it: when the email already exists, the flow proceeds straight to `processPaymentAndEnroll(user.id)` without comparing the password. `GET /api/admin/financial-report` and `DELETE /api/users/:id` have no guard at all — no token, no session, no role.

**Impact:** Anyone who knows a user's email can check out as that user, and anyone at all can read the company's revenue by course and delete any account. The `pwd` field creates a false impression of security.

**Recommendation:** T-12 — verify the password against the stored hash, issue a real credential, and put an admin guard in front of the report and the deletion.

---

### [CRITICAL] Multi-Step Write Without a Transaction or Cascade — AP-11

**File:** `src/AppManager.js:50-63` (enrollment → payment → audit); `:131-137` (delete)

**Description:** The enrollment insert, the payment insert and the audit insert run as three independent callbacks, each with its own error branch that returns early. If the payment insert fails, the enrollment already exists. The audit insert ignores its error entirely (`:57`). `DELETE /api/users/:id` removes only the user row and returns a success message that openly states the enrollments and payments were left orphaned.

**Impact:** The database accumulates enrollments without payments and payments without owners. Revenue aggregates silently drift, and the orphaned rows are never cleaned because nothing references them.

**Recommendation:** T-09 — a single `BEGIN`/`COMMIT`/`ROLLBACK` around the three writes, and a cascading delete (or an explicit child cleanup) inside the same transaction.

---

### [HIGH] Business Logic Inside the Route Handler — AP-07

**File:** `src/AppManager.js:28-78`

**Description:** A single 50-line handler performs request validation, course lookup, user lookup, user creation, the payment decision, enrollment, payment recording, audit logging and the response. The decision itself — `cc.startsWith("4") ? "PAID" : "DENIED"` — is inline at `:46`.

**Impact:** The checkout rule is reachable only through HTTP, cannot be reused by a job or a retry, and cannot be tested without an Express request object.

**Recommendation:** T-04 — `checkoutService.checkout(payload, deps)` returns a result or throws a typed error; the controller maps it to a status code.

---

### [HIGH] No Service or Model Layer — AP-08

**File:** `src/AppManager.js` (entire file)

**Description:** SQL, business rules and HTTP handling share one scope. There is no object that represents a course, an enrollment or a payment — only raw rows and inline queries.

**Impact:** There is no seam where a transaction (AP-11) or a dependency substitution (AP-10) could be introduced, so the other findings in this report cannot be fixed independently.

**Recommendation:** T-03 / T-04.

---

### [HIGH] Global Mutable State — AP-09

**File:** `src/utils.js:9-10, 25`

**Description:** `globalCache` (an object) and `totalRevenue` (a number) are module-level mutable bindings exported to every consumer. `logAndCache` writes into the cache on every checkout, keyed by user id, and nothing ever clears it.

**Impact:** Unbounded memory growth, shared state across requests, and two modules can disagree about the value. Tests cannot run in isolation because the state survives between them.

**Recommendation:** T-10 — a cache instance owned by the app, injected where needed, or removed if nothing reads it.

---

### [HIGH] No Dependency Injection — AP-10

**File:** `src/AppManager.js:7`; `src/app.js:8-10`

**Description:** `AppManager` constructs its own database in the constructor, and `app.js` constructs the manager at module scope and immediately calls `setupRoutes` and `listen`.

**Impact:** The app cannot be created without opening a connection, and cannot be started on an ephemeral port in a test. Every collaborator is hard-wired.

**Recommendation:** T-10 — `createApp(deps)` returns a configured Express app; `server.js` owns the connection and the `listen`.

---

### [MEDIUM] N+1 Query in the Financial Report — AP-13

**File:** `src/AppManager.js:80-129`

**Description:** For each course, a query fetches its enrollments; for each enrollment, a query fetches the user and another fetches the payment. Three levels of nesting inside `forEach`, with a manual pending counter to know when to respond.

**Impact:** With 20 courses and 50 enrollments each, the endpoint issues 1 + 20 + 2 000 queries. The manual counter is also a correctness hazard: the response order depends on callback completion order, so the report array is non-deterministic.

**Recommendation:** T-08 — one query joining courses, enrollments, users and payments, aggregated in memory; the response becomes deterministic and single-round-trip.

---

### [MEDIUM] Errors Ignored and No Error Middleware — AP-15

**File:** `src/AppManager.js:57-62` (audit error dropped), `:104` (user error shadowed), `:106` (payment error shadowed), `:133-136` (delete error dropped)

**Description:** Four callbacks accept an `err` argument and never read it. The delete handler returns a 200 regardless of the outcome. There is no `app.use(errorHandler)` and no `next(err)` anywhere.

**Impact:** A failed write reports success. A failing report returns a partial payload with no indication that part of it is missing.

**Recommendation:** T-06 — propagate every error through `next(err)` and map it once in a final error middleware.

---

### [MEDIUM] Missing Input Validation — AP-16

**File:** `src/AppManager.js:29-35`

**Description:** The only validation is a truthiness check on four fields. The email format is not checked, `c_id` is not checked to be numeric, and the card is not checked for length or format. The request fields are abbreviated (`usr`, `eml`, `pwd`, `c_id`) so the contract is undocumented and easy to misuse.

**Impact:** Malformed data reaches the database, and the checkout accepts any string as a card number, relying entirely on the first digit to decide payment.

**Recommendation:** T-05 — a validator per payload with format and length rules, and descriptive field names in the documented contract.

---

### [MEDIUM] `console.log` as Logging — AP-18

**File:** `src/AppManager.js:45`; `src/utils.js:13`

**Description:** Logging is two `console.log` calls, one of which is the card-number leak in AP-06. There are no levels, no request correlation and no way to disable output in tests.

**Impact:** The one log line that exists is the one that should never exist.

**Recommendation:** T-14 — `pino` with `redact`, structured fields, and a level from configuration.

---

### [LOW] Magic Strings and Magic Numbers — AP-19

**File:** `src/AppManager.js:46` (`"PAID"` / `"DENIED"`), `:50`, `:54`, `:57`; `src/utils.js:6` (`port: 3000`)

**Description:** Payment statuses are string literals repeated across four call sites, the card-prefix rule is an inline `startsWith("4")`, and the port is a literal.

**Impact:** A typo in one status literal silently breaks the revenue aggregation, which filters on `'PAID'`.

**Recommendation:** T-01 — a `PaymentStatus` constant object and a configured port.

---

### [LOW] Poor Naming — AP-20

**File:** `src/AppManager.js:29-33`, `:37-41`, `:89`, `:102`

**Description:** Single-letter request bindings (`u`, `e`, `p`, `cid`, `cc`), `c` for a course in the report loop, `enr` for an enrollment, and the abbreviated payload keys themselves.

**Impact:** The payment rule is unreadable without tracing each letter back to the request body.

**Recommendation:** Naming pass during T-03 — `userName`, `email`, `password`, `courseId`, `cardNumber`.

---

### [LOW] Unused Import — AP-21

**File:** `src/AppManager.js:2`

**Description:** `totalRevenue` is destructured from `utils` and never referenced.

**Impact:** Implies the class depends on revenue state that it does not use.

**Recommendation:** Remove with the rewrite of the import line.

---

### [LOW] Deprecated API Usage — AP-22

**File:** `src/AppManager.js:38, 48, 84, 135`

**Description:** `res.send(string)` is used for error and success responses where a JSON body is expected, and `res.send` with an object would be the deprecated form. Responses are inconsistent: some are plain strings, some JSON.

**Impact:** Clients cannot parse errors reliably; a string body with a 400 status is not a usable error contract.

**Recommendation:** T-11 — `res.status(code).json({...})` consistently, with one error envelope.

## Anti-patterns checked and not found

- AP-02 — the SQL in this project is already parameterized (`?` with an array); no concatenation
- AP-05 — no endpoint executes caller-supplied SQL or a shell command
- AP-17 — every collection is derived from `:memory:` tables with fixed size; pagination is not meaningful here, and adding it would change the contract for no benefit
- AP-23 — no CORS middleware is configured at all

## Deprecated APIs

| Deprecated | Location | Replacement |
|---|---|---|
| `res.send(object)` / mixed response types | `src/AppManager.js:38, 48, 84, 135` | `res.status().json()` |
| `new Buffer` (absent here, flagged for the future) | — | `Buffer.from()` |
| `require('sqlite3').verbose()` global mode | `src/AppManager.js:1` | per-connection configuration |

## Proposed Target Structure

```
src/
├── config/index.js
├── db/connection.js
├── models/
│   ├── user.model.js
│   ├── course.model.js
│   ├── enrollment.model.js
│   ├── payment.model.js
│   └── auditLog.model.js
├── services/
│   ├── checkout.service.js
│   ├── report.service.js
│   └── user.service.js
├── controllers/
│   ├── checkout.controller.js
│   ├── report.controller.js
│   └── user.controller.js
├── routes/index.js
├── middlewares/
│   ├── errorHandler.js
│   └── adminAuth.js
├── utils/logger.js
├── app.js
└── server.js
```

## Confirmation

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
