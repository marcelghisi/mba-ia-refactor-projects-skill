# 03 — Audit Report Template

The Phase 2 report uses this structure **exactly**. Do not add sections, do not reorder, do not rename fields. Consistency across the three projects is part of the deliverable.

## Rules

1. Findings are ordered **CRITICAL → HIGH → MEDIUM → LOW**. Never by file, never by discovery order.
2. Every finding has `File:` with `path:line` or `path:start-end`. A finding without a line number is not a finding.
3. `Description` states **what is in the code**. `Impact` states **what it costs**. `Recommendation` names the transformation (T-xx).
4. Severity counts in the summary must equal the number of headings below. Count before you publish.
5. Minimum 5 findings. If the project yields fewer, you have not read enough — go back, do not pad.
6. Do not reproduce a secret value. Cite its location and say what kind of secret it is.

## Template

```markdown
# Architecture Audit Report

**Project:** <project name>
**Stack:** <Language> + <Framework>
**Files:** <N> analyzed | ~<LOC> lines of code
**Date:** <YYYY-MM-DD>
**Auditor:** refactor-arch (Phase 2)

## Summary

| Severity | Count |
|---|---|
| CRITICAL | <n> |
| HIGH | <n> |
| MEDIUM | <n> |
| LOW | <n> |
| **Total** | **<n>** |

**Architecture verdict:** <one paragraph: what the current shape is, why it is a problem, and what the target shape is. 3-5 sentences.>

## Findings

### [CRITICAL] <Anti-pattern name> — AP-xx

**File:** `path/to/file.py:12-18`

**Description:** <What is in the code. Concrete: which construct, which values reach which sink.>

**Impact:** <What breaks, or what is exposed, and for whom.>

**Recommendation:** <The transformation (T-xx) and the resulting shape.>

---

### [HIGH] <Anti-pattern name> — AP-xx

**File:** `path/to/file.py:40`

**Description:** ...

**Impact:** ...

**Recommendation:** ...

---

<... remaining findings, severity descending ...>

## Anti-patterns checked and not found

<Short list of catalog entries you looked for and confirmed absent. This proves the audit was systematic rather than opportunistic.>

- AP-05 — no endpoint accepts raw SQL
- AP-13 — no query inside a loop

## Deprecated APIs

<Table of deprecated usages found, or "None found.">

| Deprecated | Location | Replacement |
|---|---|---|
| `datetime.utcnow()` | `models/task.py:15,16,52` | `datetime.now(timezone.utc)` |

## Proposed Target Structure

```
<tree of the intended layout after Phase 3>
```

## Confirmation

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
```

## Filled example (fragment)

```markdown
### [CRITICAL] SQL Injection by Concatenation — AP-02

**File:** `models.py:28,47-50,57-61`

**Description:** Every query in the file is built by concatenating user input
into the SQL string. `get_produto_por_id` does
`"SELECT * FROM produtos WHERE id = " + str(id)`; `criar_produto` interpolates
`nome`, `descricao`, `preco`, `estoque` and `categoria` directly into the
`INSERT`. 22 sites in total.

**Impact:** Any caller can read or destroy the whole database. A `nome` of
`x'); DROP TABLE produtos; --` is a working attack through the public
`POST /produtos` endpoint.

**Recommendation:** T-02 — parameterized queries (`?` placeholders with a
tuple) in every data-access function. No string reaches a query.
```

## Anti-patterns of the report itself

| Don't | Do |
|---|---|
| "The code is messy and hard to maintain" | "`models.py` holds persistence, validation and formatting for 4 domains in 314 lines" |
| "Uses SQL injection somewhere" | "`models.py:28` concatenates `id` into the query" |
| "Should use MVC" | "Split into `models/produto.py`, `services/pedido_service.py`, `controllers/`" |
| Reporting 40 LOW findings | Reporting the 3 LOW that a maintainer would actually fix |
| Inventing a line number | Opening the file and citing what is there |
