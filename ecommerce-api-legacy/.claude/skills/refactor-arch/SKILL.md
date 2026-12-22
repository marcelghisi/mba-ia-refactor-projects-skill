---
name: refactor-arch
description: Audits a legacy codebase for MVC/SOLID violations, security defects, code smells and deprecated APIs, then refactors it into a layered MVC architecture and proves the API contract still works. Use when asked to refactor a legacy project, audit architecture, fix code smells, migrate to MVC, or when the user runs /refactor-arch. Works with any language or framework (Python, Node, Ruby, Go, Java, PHP).
---

# refactor-arch

Audit a codebase and refactor it to MVC, in three sequential phases. The phases are strict: **you may not modify a single source file until Phase 2 ends and the human confirms.**

## Non-negotiables

1. **No application change until confirmed.** Phases 1 and 2 may write only under `.refactor-arch/` and `reports/`, plus the artifacts any boot requires: a virtualenv, `node_modules`, a local database file. Installing dependencies and starting the app is environment setup, not an application change — but you may not edit a source file, a manifest, or a config file until Phase 2 ends and the human confirms.
2. **Evidence over memory.** Every finding cites `path:line` that you have actually read in this session. Never cite a line you did not open.
3. **Never invent a finding.** If the signal is not in the code, it is not a finding.
4. **The contract is the spec.** You may not change request/response shapes of existing endpoints unless the endpoint itself is the vulnerability.
5. **Measure, don't guess.** Stack detection and contract validation come from `scripts/`, not from your impression of the code.

## Phase 1 — PROJECT ANALYSIS

Run the detector; do not eyeball the stack.

```bash
python3 .claude/skills/refactor-arch/scripts/detect_stack.py . --out reports/analysis-project.json
```

Then read `references/01-project-analysis.md` and confirm or correct what the detector reported by reading the manifests and entry points yourself. The detector is a starting point; the architecture verdict is yours.

Print exactly this block (fill from the detector, correct from your reading):

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      <language + version if detectable>
Framework:     <framework + version>
Dependencies:  <runtime deps, comma separated>
Domain:        <what the app does, from routes and entities>
Architecture:  <one line: monolithic / partial layers / layered — with file count>
Source files:  <N> files analyzed (<LOC> lines)
DB tables:     <tables, or "none detected">
================================
```

Then **capture the contract before touching anything**:

```bash
# boot the app yourself (see references/01-project-analysis.md for per-stack commands)
python3 .claude/skills/refactor-arch/scripts/capture_contract.py \
  --base-url http://127.0.0.1:5050 \
  --spec .refactor-arch/spec.txt \
  --out .refactor-arch/baseline.json
```

`spec.txt` is one request per line: `METHOD /path [json-body]`. Build it by enumerating every route you found. Include the happy path of every endpoint, not only the reads.

If the app cannot boot, **stop and report it**. A broken baseline makes Phase 3 unverifiable.

## Phase 2 — ARCHITECTURE AUDIT

1. Read `references/02-antipattern-catalog.md`.
2. Walk the source in this order: entry point → routing → controllers → models/data access → config → utils.
3. For each catalog entry, search for its detection signal across the whole project. Use the exact signals in the catalog; they are grep-able on purpose.
4. Open every file you intend to cite and confirm the line number.
5. Classify severity with the catalog's scale. When in doubt, go lower, not higher — an inflated severity discredits the report.
6. Write the report using `references/03-audit-report-template.md` **verbatim** in structure. Save to `reports/audit-<project>.md`.

Print the report to the terminal, then **stop**.

```
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
```

Ask and wait for the human's answer. Do not treat a previous "go ahead" as approval for this report. Do not start Phase 3 on the same turn you printed the report.

If the answer is `n`, stop and report what remains. Never refactor unapproved.

## Phase 3 — REFACTORING

Only after an explicit `y`.

1. Read `references/04-mvc-architecture-guidelines.md` and `references/05-refactoring-playbook.md`.
2. Decide the target layout from the guidelines, adapted to the project's existing conventions. If the project already has partial layers, **improve in place** — do not rewrite from scratch and do not move files that are already correctly placed.
3. Apply the playbook transformation for each finding, in severity order: CRITICAL first. One transformation at a time, verifying imports after each.
4. Extract configuration to a config module reading environment variables with safe defaults. No literal secret survives.
5. Centralize error handling. Every handler stops leaking `str(e)` to the client.
6. Keep the entry point obvious and keep the old run command working.
7. Validate with `references/06-validation-protocol.md`:

```bash
python3 .claude/skills/refactor-arch/scripts/replay_contract.py \
  --baseline .refactor-arch/baseline.json \
  --base-url http://127.0.0.1:5050 \
  --out reports/validation-<project>.json
```

8. Print the result block:

```
================================
PHASE 3: REFACTORING COMPLETE
================================
## New Project Structure
<tree of the new layout>

## Validation
  <ok|FAIL> Application boots without errors
  <ok|FAIL> <n>/<total> endpoints preserved
  <ok|FAIL> <n> endpoints protected (now require auth)
  <n> endpoints removed by security decision
  <ok|FAIL> Zero CRITICAL findings remaining
================================
```

Every line must come from the replay output. If anything failed, say so plainly and list what broke. **Never report a passing validation you did not observe.**

## Removing an endpoint

An endpoint may be removed only when the endpoint itself is the vulnerability — arbitrary SQL execution, unauthenticated database reset. Never to "simplify". When you remove one:

- record it in `.refactor-arch/baseline.json` under `removed` with a `reason`;
- keep a replacement (a CLI script, or a protected admin route) so the capability is not silently lost;
- list it in the Phase 3 block and in the audit report.

## Reference files

| File | When |
|---|---|
| `references/01-project-analysis.md` | Phase 1 — stack detection heuristics, boot commands per stack |
| `references/02-antipattern-catalog.md` | Phase 2 — 23 anti-patterns with signals and severity |
| `references/03-audit-report-template.md` | Phase 2 — exact report format |
| `references/04-mvc-architecture-guidelines.md` | Phase 3 — layer responsibilities and dependency rules |
| `references/05-refactoring-playbook.md` | Phase 3 — 14 transformations with before/after |
| `references/06-validation-protocol.md` | Phase 3 — boot, contract replay, definition of done |

## When something does not fit

The catalog and playbook cover the common cases, not every case. When you meet a defect that no entry describes:

- if it has a deterministic signal and you can state its concrete impact, report it as an unclassified finding with the severity you judge, and say it is not in the catalog. A defect that occurs **once** is still a defect — a missing `PRAGMA foreign_keys`, an unqueued transaction, a non-constant-time token check. Do not suppress a real finding because it is not repeated;
- if it is a one-off stylistic preference, leave it out. The "appears twice" idea is a filter for taste, not for defects: use it to drop preferences, never to drop a correctness or security issue.

Never stretch a catalog entry to fit a finding it was not written for. A wrong label is worse than an honest "unclassified".

## Severity

The catalog groups entries under a severity heading for orientation. That is a default, not a verdict: an entry may be reported one level lower when the code makes it materially less severe (a seed fixture instead of a live credential, a legacy path that self-heals). When you downgrade, say why in the finding. Never upgrade above the catalog's level without stating what makes it worse.

Never downgrade a CRITICAL below HIGH. If you are tempted to, the finding is probably two findings.
