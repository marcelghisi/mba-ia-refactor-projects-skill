# Architecture Audit Report

**Project:** task-manager-api
**Stack:** Python + Flask 3.0.0
**Files:** 15 analyzed | ~1 158 lines of code
**Date:** 2026-12-21
**Auditor:** refactor-arch (Phase 2)

## Summary

| Severity | Count |
|---|---|
| CRITICAL | 5 |
| HIGH | 4 |
| MEDIUM | 6 |
| LOW | 4 |
| **Total** | **19** |

**Architecture verdict:** The directory layout suggests layers — `models/`, `routes/`, `services/`, `utils/` all exist — but the code does not respect them. 734 of the 1 158 lines live in `routes/`, while `services/` holds 49 lines and a single file that is not called by any route. Business rules, validation, serialization and the overdue calculation are written inside the route functions, and `Task.to_dict()` / `Task.is_overdue()` exist but are bypassed. This is the most dangerous kind of legacy: the separation exists on paper, so a reviewer assumes it works. The target keeps the existing layout and moves responsibility down into it — routes become thin, services become real, and the model's own serializers are used.

## Findings

### [CRITICAL] Hardcoded Application Secret — AP-01

**File:** `app.py:13`

**Description:** The Flask signing key is a string literal in the app configuration.

**Impact:** Anyone with repository access can forge a session. Rotating the key requires a code change.

**Recommendation:** T-01 — read from the environment, fail fast when absent, ship `.env.example`.

---

### [CRITICAL] Hardcoded SMTP Credentials — AP-01

**File:** `services/notification_service.py:9-10`

**Description:** The notification service holds an SMTP user and password as instance attributes assigned from literals in `__init__`.

**Impact:** A real mailbox credential in source control. It grants sending rights from the project's address, which is directly usable for phishing from a trusted domain.

**Recommendation:** T-01 — credentials from configuration, injected into the service; rotate the existing password.

---

### [CRITICAL] MD5 Password Hashing Without Salt — AP-04

**File:** `models/user.py:29, 32`

**Description:** `set_password` and `check_password` use `hashlib.md5(pwd.encode()).hexdigest()` with no salt and no iteration count. The comparison is a plain `==` on the digest.

**Impact:** MD5 is broken for password storage: unsalted digests are reversible with precomputed tables for common passwords in milliseconds, and the seed uses four-character passwords (`1234`, `abcd`, `pass`), which fall immediately. The `==` comparison is also timing-variable.

**Recommendation:** T-07 — `werkzeug.security` PBKDF2-SHA256 (or `argon2`), plus a legacy rehash on next login.

---

### [CRITICAL] Password Hash Exposed in API Responses — AP-06

**File:** `models/user.py:21`

**Description:** `User.to_dict()` includes the `password` column. It is used by `GET /users`, `GET /users/<id>` and the login response, so every one of those endpoints publishes the stored hash of every user.

**Impact:** Combined with the MD5 finding, `GET /users` is a password dump over an unauthenticated GET. Any client can harvest hashes and crack the weak ones offline.

**Recommendation:** T-04 / T-14 — remove `password` from `to_dict()`; if a hash must be exposed for an internal caller, use a separate serializer that is never wired to a public route.

---

### [CRITICAL] Fake Authentication Token — AP-12

**File:** `routes/user_routes.py:207-211`

**Description:** `/login` verifies the password correctly and then returns `'token': 'fake-jwt-token-' + str(user.id)` — a predictable string containing the user id, with no signature and no expiry. No route reads an `Authorization` header; there is no decorator that checks identity.

**Impact:** The token is trivially forgeable and nothing consumes it anyway, so the entire authorization model is fiction. Every endpoint, including user deletion and the reports, is open to anyone who can reach the port.

**Recommendation:** T-12 — issue a real signed token (or a server session) with an expiry, and guard the routes that mutate or expose data.

---

### [HIGH] Business Logic Inside Routes — AP-07

**File:** `routes/task_routes.py:85-154` (create), `:156-223` (update), `:240-299` (search/stats); `routes/report_routes.py:12-101` (summary)

**Description:** Route functions perform field-by-field validation, existence checks against `User` and `Category`, date parsing, tag normalization, commit/rollback, and the overdue computation. `task_routes.py` is 299 lines; `report_routes.py` is 223. The status list, the priority range and the title bounds are re-declared in each handler.

**Impact:** The same rule is expressed three times with slightly different behaviour — `update_task` accepts a title of `None` through `if 'title' in data` without a null check, while `create_task` does not. None of it is reachable without an HTTP request.

**Recommendation:** T-04 — `TaskService` owns validation and the state transition; routes parse and delegate.

---

### [HIGH] Duplicated Serialization and Overdue Logic — AP-14

**File:** `routes/task_routes.py:16-59` and `:69-80`; `routes/user_routes.py:160-181`

**Description:** `get_tasks` hand-builds a task dict field by field and re-implements the overdue rule. `get_task` calls `task.to_dict()` and then re-implements the same overdue rule. `get_user_tasks` hand-builds a *third*, smaller dict with a *fourth* copy of the overdue rule. `Task.to_dict()` and `Task.is_overdue()` already exist and are bypassed by two of the three.

**Impact:** The three representations have already diverged: `get_tasks` includes `user_name` and `category_name`, `get_user_tasks` includes neither, and the overdue field is computed by three separate code paths. A client sees a different task shape depending on which endpoint it calls.

**Recommendation:** T-05 — one `Task.to_dict(include_relations=False)` plus an explicit `overdue` computed from `is_overdue()`; every route uses it.

---

### [HIGH] Services Layer Empty in Practice — AP-08

**File:** `services/` (49 lines total) vs `routes/` (734 lines)

**Description:** `services/` contains only `notification_service.py`, and no route imports it. The layer that should hold the rules is unused, while the routes hold them. `utils/helpers.py` contains a `process_task_data` validator that nothing calls.

**Impact:** The project looks layered to a reviewer and to a static structure check, but has no actual separation. Any change to a rule means editing a 299-line route file.

**Recommendation:** T-04 — move the rules into `task_service.py`, `user_service.py`, `report_service.py`, `category_service.py`, and wire the routes to them.

---

### [HIGH] Unused Validation Helper (Dead Code) — AP-21

**File:** `utils/helpers.py:57-108`

**Description:** `process_task_data` implements exactly the validation that `create_task` and `update_task` duplicate inline — title bounds, status allowlist, priority range, date parsing, tag normalization — and no module imports it.

**Impact:** Two implementations of the same rule, one of them dead. The next developer will fix the wrong one. This is the concrete evidence that the layering was abandoned halfway.

**Recommendation:** Revive it as the service validator (T-05) or delete it. Keeping both is the only wrong answer.

---

### [MEDIUM] N+1 Queries — AP-13

**File:** `routes/task_routes.py:41-57`; `routes/report_routes.py:53-68`, `:157-165`

**Description:** `get_tasks` calls `User.query.get()` and `Category.query.get()` per task. The summary report runs `Task.query.filter_by(user_id=u.id).all()` per user. `GET /categories` runs a `count()` per category.

**Impact:** `GET /tasks` issues 1 + 2N queries; the report issues 1 + N. With 500 tasks the endpoint performs a thousand round-trips for data a single join would return.

**Recommendation:** T-08 — `joinedload` for the relations, and `GROUP BY` for the aggregates.

---

### [MEDIUM] Bare `except` Everywhere — AP-15

**File:** `routes/task_routes.py:62, 137, 204, 236`; `routes/user_routes.py:130, 149`; `routes/report_routes.py:186, 207, 221`; `utils/helpers.py:46, 49, 88`

**Description:** Twelve bare `except:` clauses, several of which swallow a `db.session.commit()` failure and return a generic 500. There is no error handler and no typed exception.

**Impact:** A `KeyError`, an `AttributeError` and a database integrity error are indistinguishable to the caller and invisible to the operator. Debugging requires reproducing the request.

**Recommendation:** T-06 — typed `AppError` subclasses, one handler, traceback logged server-side.

---

### [MEDIUM] Missing Pagination — AP-17

**File:** `routes/task_routes.py:11-63` (`GET /tasks`), `:240-271` (`GET /tasks/search`); `routes/user_routes.py:10-25` (`GET /users`)

**Description:** Three collection endpoints return `Task.query.all()` / `User.query.all()` with no limit. `search_tasks` also builds `LIKE '%…%'` filters with no bound on the result set.

**Impact:** Response size and memory grow without limit; the N+1 above multiplies the cost.

**Recommendation:** T-13 — `limit`/`offset` with a default of 50 and a maximum of 200, plus a `paginacao` object.

---

### [MEDIUM] `print` as Logging — AP-18

**File:** `routes/task_routes.py:149, 153, 219, 234`; `routes/user_routes.py:83, 89, 147`; `utils/helpers.py:39, 41`

**Description:** Nine `print` calls stand in for logging, several carrying user ids and emails.

**Impact:** No levels, no correlation, no redaction; output goes to stdout and is lost in production.

**Recommendation:** T-14 — a configured logger with a redaction filter.

---

### [MEDIUM] Permissive CORS — AP-23

**File:** `app.py:15`

**Description:** `CORS(app)` with no origin restriction.

**Impact:** Any origin can call the API. Without authentication this is the only remaining barrier, and there is none.

**Recommendation:** T-01 — origin allowlist from configuration.

---

### [MEDIUM] Missing Validation on Category Update — AP-16

**File:** `routes/report_routes.py:190-209`

**Description:** `update_category` checks only `if 'name' in data`, with no non-empty check, no length bound and no colour format validation, while `create_category` requires a name and defaults the colour.

**Impact:** A category can be renamed to an empty string, which breaks every report that groups by name.

**Recommendation:** T-05 — one `validar_categoria(dados, parcial=True)` used by both.

---

### [LOW] Magic Numbers and Repeated Literals — AP-19

**File:** `routes/task_routes.py:96-100, 110, 113`; `routes/report_routes.py:24-28, 45`; `utils/helpers.py:110-116`

**Description:** The title bounds (3, 200), the priority range (1, 5), the seven-day window and the five priority buckets are literals repeated across files. `utils/helpers.py` already declares `MIN_TITLE_LENGTH`, `MAX_TITLE_LENGTH`, `VALID_STATUSES` — and nothing imports them.

**Impact:** The constants exist and are ignored, so the literals are the source of truth. Changing the minimum title length requires finding every copy.

**Recommendation:** T-01 — import the constants; delete the duplicates.

---

### [LOW] Poor Naming — AP-20

**File:** `routes/report_routes.py:24-28` (`p1`…`p5`), `:161` (`c`), `:54-68` (`u`, `t`); `routes/task_routes.py:268` (`t`)

**Description:** Priority buckets are `p1`–`p5`, loop variables are single letters, and `cat_data` shadows the meaning of `category`.

**Impact:** The report's priority section requires the reader to hold five unnamed variables in mind.

**Recommendation:** Naming pass during T-04 — `por_prioridade = {1: ..., 2: ...}` or a dict comprehension.

---

### [LOW] Deprecated APIs — AP-22

**File:** `datetime.utcnow()` — 22 occurrences across `models/task.py:15,16,52`, `routes/task_routes.py:31,72,215`, `routes/user_routes.py:172`, `routes/report_routes.py:35,42,45,71`, `utils/helpers.py:38`, `seed.py:66-74`; `Model.query.get()` — 16 occurrences

**Description:** `utcnow()` is deprecated since Python 3.12 and emits a `DeprecationWarning` at runtime (observed during seeding). `Model.query.get()` is the legacy SQLAlchemy 1.x accessor, removed in 2.0 style.

**Impact:** The project already prints deprecation warnings on `python seed.py`. `utcnow()` returns a naive datetime, so comparisons against aware datetimes will raise once the replacement is made — the migration has a schema consequence that must be handled deliberately.

**Recommendation:** T-11 — `datetime.now(timezone.utc)`, keeping the columns naive explicitly (`.replace(tzinfo=None)`) so comparisons keep working; `db.session.get(Model, id)` for lookups.

---

### [LOW] Unused Imports — AP-21

**File:** `routes/task_routes.py:7` (`json, os, sys, time`); `routes/user_routes.py:6` (`hashlib, json`); `routes/report_routes.py:7-8` (`format_date`, `calculate_percentage`, `json`); `app.py:7` (`os, sys, json`); `utils/helpers.py:3-7` (`os, json, sys, math, hashlib`)

**Description:** Five modules import names they never use, including two helper functions that were meant to be used by the report.

**Impact:** Implies dependencies that do not exist and hides which helpers are genuinely dead.

**Recommendation:** Remove during each file's transformation.

## Anti-patterns checked and not found

- AP-02 — no raw SQL; SQLAlchemy parameterizes by construction
- AP-05 — no endpoint executes caller-supplied SQL or a shell command
- AP-09 — no module-level mutable state; the ORM session is request-scoped
- AP-11 — every multi-write path in this project is a single `commit()`; no partial-write hazard found

## Deprecated APIs

| Deprecated | Count | Location | Replacement |
|---|---|---|---|
| `datetime.utcnow()` | 22 | see AP-22 above | `datetime.now(timezone.utc)` |
| `Model.query.get(id)` | 16 | routes and services | `db.session.get(Model, id)` |
| `app.run(debug=True)` | 1 | `app.py:34` | `FLASK_DEBUG` via config |

## Proposed Target Structure

```
config/settings.py
models/
├── task.py          # to_dict sem password, is_overdue usado, cascade
├── user.py
└── category.py
schemas/
└── validators.py
services/
├── task_service.py
├── user_service.py
├── report_service.py
├── category_service.py
└── notification_service.py
controllers/
├── task_controller.py
├── user_controller.py
├── report_controller.py
└── category_controller.py
views/routes.py
middlewares/error_handler.py
utils/
└── helpers.py        # podado
app.py                # create_app()
```

## Confirmation

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
