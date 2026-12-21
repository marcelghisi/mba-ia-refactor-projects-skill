#!/usr/bin/env python3
"""Capture the API contract before refactoring.

Sends every request in the spec and records the *shape* of each response
(status, content type, keys and types — never the values). The resulting
baseline is what replay_contract.py compares against after the refactor.

Stdlib only.

    python3 capture_contract.py --base-url http://127.0.0.1:5050 \
        --spec .refactor-arch/spec.txt --out .refactor-arch/baseline.json
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SCALARS = (bool, int, float, str)


def shape(value):
    """Structural signature of a value: keys and types, not content."""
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


def parse_spec(path: Path):
    requests = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(" ", 2)
        if len(parts) < 2:
            sys.exit(f"{path}:{lineno}: expected 'METHOD /path [json-body]'")
        method, target = parts[0].upper(), parts[1]
        body = parts[2] if len(parts) > 2 else None
        if body is not None:
            try:
                json.loads(body)
            except json.JSONDecodeError as exc:
                sys.exit(f"{path}:{lineno}: body is not valid JSON ({exc})")
        requests.append({"method": method, "path": target, "body": body})
    return requests


def send(base_url: str, req: dict, headers: dict, timeout: float = 10.0):
    url = base_url.rstrip("/") + req["path"]
    data = req["body"].encode("utf-8") if req["body"] else None
    hdrs = {"Accept": "application/json", **headers}
    if data:
        hdrs["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=hdrs, method=req["method"])
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            raw = resp.read()
            status, ctype = resp.status, resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status, ctype = exc.code, exc.headers.get("Content-Type", "")
    except urllib.error.URLError as exc:
        return {"status": None, "error": str(exc.reason), "shape": None, "content_type": ""}

    payload, parsed = None, None
    try:
        payload = json.loads(raw.decode("utf-8"))
        parsed = shape(payload)
    except (json.JSONDecodeError, UnicodeDecodeError):
        parsed = "text" if raw else "empty"
    return {"status": status, "content_type": ctype, "shape": parsed}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--header", action="append", default=[],
                    help="extra header as 'Name: value', repeatable")
    args = ap.parse_args()

    headers = {}
    for h in args.header:
        name, _, value = h.partition(":")
        headers[name.strip()] = value.strip()

    spec_path = Path(args.spec)
    if not spec_path.exists():
        sys.exit(f"spec not found: {spec_path}")

    entries = []
    for req in parse_spec(spec_path):
        result = send(args.base_url, req, headers)
        entry = {
            "method": req["method"],
            "path": req["path"],
            "body": req["body"],
            "status": result["status"],
            "content_type": result["content_type"],
            "shape": result["shape"],
            # the auditor may change this to "protected" or "removed" after Phase 2
            "classification": "preserved",
        }
        if result.get("error"):
            entry["error"] = result["error"]
        entries.append(entry)
        mark = result["status"] if result["status"] is not None else "ERR"
        print(f"  {req['method']:<6} {req['path']:<42} {mark}")

    baseline = {
        "base_url": args.base_url,
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_count": len(entries),
        "requests": entries,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(baseline, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\ncaptured {len(entries)} requests -> {out}")

    failed = [e for e in entries if e["status"] is None]
    if failed:
        print(f"WARNING: {len(failed)} request(s) did not connect. The baseline is incomplete.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
