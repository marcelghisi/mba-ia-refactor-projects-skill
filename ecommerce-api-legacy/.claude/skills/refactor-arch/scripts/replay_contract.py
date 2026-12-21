#!/usr/bin/env python3
"""Replay the captured contract against the refactored app and report divergence.

Compares status and *shape* (keys and types), never values — ids, timestamps
and totals are expected to differ.

Classifications in the baseline:
  preserved  must return the same status and a compatible shape
  protected  must return 401 without the admin token, then the original
             status and shape with it
  removed    must return 404, and carries a reason

Stdlib only.

    python3 replay_contract.py --baseline .refactor-arch/baseline.json \
        --base-url http://127.0.0.1:5050 --out reports/validation.json
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

NUMBER_TYPES = {"int", "float"}


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(value[0])] if value else []
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "str"
    return type(value).__name__


def compare(expected, actual, path="$", allow_missing_keys=frozenset()):
    """Subset comparison: additions are fine, removals and type changes are not.

    Keys named in allow_missing_keys are permitted to disappear — that is how an
    approved security fix (removing a password field) is declared instead of
    hidden.
    """
    problems = []
    if expected == "null":
        return problems                      # null in the baseline matches anything
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"{path}: expected object, got {type(actual).__name__}"]
        for key, sub in expected.items():
            if key not in actual:
                if key not in allow_missing_keys:
                    problems.append(f"{path}.{key}: missing")
            else:
                problems += compare(sub, actual[key], f"{path}.{key}", allow_missing_keys)
        return problems
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"{path}: expected array, got {type(actual).__name__}"]
        if expected and actual:
            problems += compare(expected[0], actual[0], f"{path}[0]", allow_missing_keys)
        return problems
    if expected in NUMBER_TYPES and actual in NUMBER_TYPES:
        return problems
    if expected != actual:
        problems.append(f"{path}: expected {expected}, got {actual}")
    return problems


def send(base_url, entry, headers, timeout=10.0):
    url = base_url.rstrip("/") + entry["path"]
    data = entry["body"].encode("utf-8") if entry.get("body") else None
    hdrs = {"Accept": "application/json", **headers}
    if data:
        hdrs["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=hdrs, method=entry["method"])
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            raw, status = resp.read(), resp.status
    except urllib.error.HTTPError as exc:
        raw, status = exc.read(), exc.code
    except urllib.error.URLError as exc:
        return None, None, str(exc.reason)

    try:
        return status, shape(json.loads(raw.decode("utf-8"))), None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return status, ("text" if raw else "empty"), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--admin-token", default=None,
                    help="token sent as X-Admin-Token for 'protected' routes")
    ap.add_argument("--admin-header", default="X-Admin-Token")
    ap.add_argument("--allow-missing-keys", default="",
                    help="comma-separated response keys whose removal is an approved "
                         "security change (e.g. 'password,secret_key')")
    args = ap.parse_args()

    allow_missing = frozenset(
        k.strip() for k in args.allow_missing_keys.split(",") if k.strip()
    )

    baseline_path = Path(args.baseline)
    if not baseline_path.exists():
        sys.exit(f"baseline not found: {baseline_path}")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    results = {"preserved": [], "protected": [], "removed": [], "failed": []}

    for entry in baseline["requests"]:
        classification = entry.get("classification", "preserved")
        label = f"{entry['method']} {entry['path']}"

        if classification == "removed":
            status, _, err = send(args.base_url, entry, {})
            ok = status == 404
            record = {"request": label, "reason": entry.get("reason"),
                      "status": status, "ok": ok}
            if not ok:
                results["failed"].append({**record, "problem": f"expected 404, got {status}"})
            results["removed"].append(record)
            print(f"  removed    {label:<44} {'404 ok' if ok else f'GOT {status}'}")
            continue

        if classification == "protected":
            no_auth_status, _, _ = send(args.base_url, entry, {})
            headers = {args.admin_header: args.admin_token} if args.admin_token else {}
            status, actual_shape, err = send(args.base_url, entry, headers)
            ok = no_auth_status == 401 and status == entry["status"] and not err
            problems = (compare(entry["shape"], actual_shape,
                                allow_missing_keys=allow_missing) if not err else [err])
            record = {"request": label, "status_without_token": no_auth_status,
                      "status": status, "ok": ok and not problems}
            if problems:
                record["problems"] = problems
            if not record["ok"]:
                results["failed"].append(record)
            results["protected"].append(record)
            print(f"  protected  {label:<44} {no_auth_status} -> {status}"
                  f"{' ok' if record['ok'] else ' FAIL'}")
            continue

        status, actual_shape, err = send(args.base_url, entry, {})
        problems = [err] if err else []
        # DELETE is idempotent by HTTP semantics: the second call legitimately
        # returns 404 because the first one removed the resource, and a fresh
        # database may return 200 where the baseline saw 404.
        delete_ok = entry["method"] == "DELETE" and status in (200, 204, 404)
        # An operation that is not repeatable (creating a unique resource) may
        # declare the extra statuses it is allowed to return on replay.
        accept_status = entry.get("accept_status") or []
        status_ok = status == entry["status"] or delete_ok or status in accept_status
        if not status_ok:
            problems.append(f"status {entry['status']} -> {status}")
        # A different accepted status means a different body shape; comparing
        # shapes across them would report a false regression.
        same_status = status == entry["status"]
        if not err and status != 404 and same_status:
            problems += compare(entry["shape"], actual_shape, allow_missing_keys=allow_missing)
        ok = not problems
        record = {"request": label, "status_expected": entry["status"],
                  "status": status, "ok": ok}
        if problems:
            record["problems"] = problems
            results["failed"].append(record)
        results["preserved"].append(record)
        print(f"  preserved  {label:<44} {status}{' ok' if ok else ' FAIL'}")

    summary = {
        "total": len(baseline["requests"]),
        "preserved_ok": sum(1 for r in results["preserved"] if r["ok"]),
        "preserved_total": len(results["preserved"]),
        "protected_ok": sum(1 for r in results["protected"] if r["ok"]),
        "protected_total": len(results["protected"]),
        "removed": len(results["removed"]),
        "failed": len(results["failed"]),
    }

    report = {
        "replayed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base_url": args.base_url,
        "summary": summary,
        "results": results,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print()
    print(f"  preserved {summary['preserved_ok']}/{summary['preserved_total']}")
    print(f"  protected {summary['protected_ok']}/{summary['protected_total']}")
    print(f"  removed   {summary['removed']}")
    print(f"  failed    {summary['failed']}")
    print(f"\nwrote {out}")

    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
