# 06 — Validation Protocol

How to prove the refactor did not break the application. Phase 3 is not done until every check here passes, with output you can point at.

## The four checks

| # | Check | How | Fails when |
|---|---|---|---|
| V1 | Boots without error | start the app, wait for a response, read the log | traceback, `Address already in use`, missing module |
| V2 | Contract preserved | `replay_contract.py` against `baseline.json` | a `preserved` route changes status or shape |
| V3 | Protected routes behave | request without the token → 401; with it → 200 | returns 200 unauthenticated |
| V4 | Critical findings closed | grep the original signals | any CRITICAL signal still matches |

## V1 — Boot

Never assume. Start it and read the output.

```bash
# Python
.venv/bin/python -c "import app as m; m.app.run(port=5050, debug=False, use_reloader=False)" &
sleep 2 && curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5050/health

# Node
PORT=3050 node src/server.js &
sleep 2 && curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3050/health
```

A boot that prints "servidor iniciado" and then dies on bind is a **failed** boot. Check the listener, not the banner.

If the port is occupied, that is not a validation failure — pick another port. It *is* a finding if the port is hardcoded.

## V2 — Contract replay

```bash
python3 .claude/skills/refactor-arch/scripts/replay_contract.py \
  --baseline .refactor-arch/baseline.json \
  --base-url http://127.0.0.1:5050 \
  --out reports/validation-<project>.json
```

What is compared:

- **status code** — must match exactly for `preserved`
- **response shape** — keys and types, recursively, for objects and for the first element of arrays
- **values** — *not* compared. Ids, timestamps and totals legitimately change.

What is reported:

```
preserved   14/14 ok
protected    2/2  (401 without token, 200 with)
removed      2    (with reason)
failed       0
```

Exit code is non-zero when `failed > 0`. Treat that as a hard stop.

### When a shape legitimately changes

Some changes are approved and must be recorded, not hidden:

- a password field removed from a user payload (AP-06 fix);
- a `paginacao` key added (T-13);
- an error body standardized by the error handler.

Record these in the baseline under `approved_changes` with the reason, **before** replaying, so the diff is explained rather than suppressed. Never edit the baseline to make a real regression disappear.

## V3 — Protected routes

```bash
curl -s -o /dev/null -w 'sem token: %{http_code}\n' \
  http://127.0.0.1:5050/admin/resumo
curl -s -o /dev/null -w 'com token: %{http_code}\n' \
  -H "X-Admin-Token: $ADMIN_TOKEN" http://127.0.0.1:5050/admin/resumo
```

Expected `401` then `200`. A `200` on the first line means T-12 was not applied.

## V4 — Critical signals closed

Re-run the catalog signals for every CRITICAL finding in the report:

```bash
# AP-01
grep -rnE '(SECRET_KEY|password|apiKey|secret)\s*[:=]\s*["'"'"'][^"'"'"']{4,}["'"'"']' --include='*.py' --include='*.js' .
# AP-02
grep -rnE 'execute\([^)]*\+' --include='*.py' .
# AP-04
grep -rnE 'hashlib\.(md5|sha1)|senha\s+TEXT' --include='*.py' .
# AP-06
grep -rnE '["'"'"'](senha|password|secret_key)["'"'"']\s*:' --include='*.py' --include='*.js' .
```

Expected: no matches, or matches only in `.env.example`, tests and documentation that say "example".

## Definition of done

All of these, with evidence:

- [ ] V1 passes; the boot log is captured
- [ ] V2 `failed == 0`; every `removed` has a reason; every `approved_changes` has a justification
- [ ] V3 returns 401/200 as expected for each protected route
- [ ] V4 clean
- [ ] `reports/audit-<project>.md` exists with ≥ 5 findings and ≥ 1 CRITICAL/HIGH
- [ ] `reports/validation-<project>.json` exists and matches what you printed
- [ ] the new tree is printed in the Phase 3 block
- [ ] the old run command still works (`python app.py` / `npm start`)
- [ ] no `.env`, `*.db`, `.venv/` or `node_modules/` is staged for commit

## When something fails

| Failure | Cause | Action |
|---|---|---|
| import error after a move | stale import path | fix imports, re-run V1; do not revert the whole refactor |
| `preserved` route returns 500 | a service raised and no handler caught it | add the handler, re-run V2 |
| shape mismatch on one key | serialization moved but a key was renamed | restore the original key name; renaming is a contract change |
| 401 where 200 was expected | the route got the auth decorator but the baseline does not know | add to `protected` in the baseline with a reason |
| boot hangs | the app waits on the DB or a network call | check the seed/DB path; a missing table can block startup |

Never fix a validation failure by deleting the check, loosening the comparison, or marking the route `removed`. Those are the three ways an audit lies to itself.
