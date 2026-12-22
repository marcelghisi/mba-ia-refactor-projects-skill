#!/usr/bin/env python3
"""Detect language, framework, database, domain, architecture and routes.

Deterministic by design: reads manifests and source, never guesses from prose.
Stdlib only, so it runs on any machine without installing anything.

    python3 detect_stack.py <project-dir> [--out report.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

IGNORE_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    "target", "vendor", ".lagune", ".refactor-arch", ".idea", ".vscode",
    "coverage", ".pytest_cache", ".mypy_cache", "instance",
}

LANG_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".rb": "Ruby", ".go": "Go", ".java": "Java",
    ".php": "PHP", ".rs": "Rust", ".cs": "C#",
}

FRAMEWORKS = {
    "flask": ("Flask", "Python"), "django": ("Django", "Python"),
    "fastapi": ("FastAPI", "Python"), "litestar": ("Litestar", "Python"),
    "express": ("Express", "JavaScript"), "fastify": ("Fastify", "JavaScript"),
    "koa": ("Koa", "JavaScript"), "@nestjs/core": ("NestJS", "TypeScript"),
    "rails": ("Rails", "Ruby"), "sinatra": ("Sinatra", "Ruby"),
    "gin": ("Gin", "Go"), "laravel/framework": ("Laravel", "PHP"),
    "spring-boot": ("Spring Boot", "Java"),
}

DB_SIGNALS = {
    "sqlite3": "SQLite", "sqlite": "SQLite", "psycopg2": "PostgreSQL",
    "asyncpg": "PostgreSQL", "pg": "PostgreSQL", "pymysql": "MySQL",
    "mysql2": "MySQL", "mysqlclient": "MySQL", "pymongo": "MongoDB",
    "mongoose": "MongoDB",
}

ORM_SIGNALS = {
    "sqlalchemy": "SQLAlchemy", "flask_sqlalchemy": "Flask-SQLAlchemy",
    "sequelize": "Sequelize", "prisma": "Prisma", "typeorm": "TypeORM",
    "mongoose": "Mongoose", "django.db": "Django ORM",
}


def iter_sources(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".")]
        for name in filenames:
            ext = Path(name).suffix
            if ext in LANG_BY_EXT:
                yield Path(dirpath) / name


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def detect_languages(root: Path):
    counts: dict[str, int] = {}
    loc: dict[str, int] = {}
    for f in iter_sources(root):
        lang = LANG_BY_EXT[f.suffix]
        counts[lang] = counts.get(lang, 0) + 1
        loc[lang] = loc.get(lang, 0) + sum(1 for _ in read(f).splitlines())
    if not counts:
        return None, {}, {}
    primary = max(counts, key=lambda k: counts[k])
    return primary, counts, loc


def read_manifests(root: Path):
    deps: list[str] = []
    pins: dict[str, str] = {}

    req = root / "requirements.txt"
    if req.exists():
        for line in read(req).splitlines():
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            name = re.split(r"[=<>!~\[]", line)[0].strip().lower()
            if name:
                deps.append(name)
                if "==" in line:
                    pins[name] = line.split("==", 1)[1].strip()

    pkg = root / "package.json"
    if pkg.exists():
        try:
            data = json.loads(read(pkg))
        except json.JSONDecodeError:
            data = {}
        for section in ("dependencies", "devDependencies"):
            for name, ver in (data.get(section) or {}).items():
                deps.append(name.lower())
                pins[name.lower()] = str(ver)

    return sorted(set(deps)), pins


def detect_framework(root: Path, deps: list[str], sources: list[Path]):
    found = []
    for key, (label, lang) in FRAMEWORKS.items():
        if any(key == d or key in d for d in deps):
            found.append((label, lang))
    if not found:
        # fall back to import evidence
        for f in sources[:80]:
            text = read(f)
            if re.search(r"\bFlask\s*\(", text):
                found.append(("Flask", "Python")); break
            if re.search(r"require\(['\"]express['\"]\)", text):
                found.append(("Express", "JavaScript")); break
            if re.search(r"\bFastAPI\s*\(", text):
                found.append(("FastAPI", "Python")); break
    return found[0] if found else (None, None)


def detect_database(root: Path, deps: list[str], sources: list[Path]):
    dbs, orms = [], []
    for key, label in DB_SIGNALS.items():
        if any(key == d or key in d for d in deps):
            if label not in dbs:
                dbs.append(label)
    for f in sources:
        text = read(f)
        if "sqlite3" in text and "SQLite" not in dbs:
            dbs.append("SQLite")
        for key, label in ORM_SIGNALS.items():
            if key in text and label not in orms:
                orms.append(label)
    for key, label in ORM_SIGNALS.items():
        if any(key in d for d in deps) and label not in orms:
            orms.append(label)

    # ORM projects declare the engine in a URI, not an import
    uri_schemes = {
        "sqlite": "SQLite", "postgresql": "PostgreSQL", "postgres": "PostgreSQL",
        "mysql": "MySQL", "mongodb": "MongoDB",
    }
    for f in sources:
        for scheme in re.findall(r"[\"'](\w+)://", read(f)):
            label = uri_schemes.get(scheme.lower())
            if label and label not in dbs:
                dbs.append(label)

    return dbs, orms


def detect_tables(sources: list[Path]):
    tables = set()
    ddl = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"'\[]?(\w+)", re.I)
    tablename = re.compile(r"__tablename__\s*=\s*[\"'](\w+)[\"']")
    model_name = re.compile(r"model\s+(\w+)\s*\{")          # prisma
    for f in sources:
        text = read(f)
        tables.update(ddl.findall(text))
        tables.update(tablename.findall(text))
        tables.update(m.group(1).lower() for m in model_name.finditer(text))
    return sorted(tables)


ROUTE_DECORATOR = re.compile(
    r"@(\w+)\.(route|get|post|put|patch|delete)\(\s*[\"']([^\"']+)[\"']"
    r"(?:[^)]*methods\s*=\s*\[([^\]]+)\])?"
)
ROUTE_ADD_URL_RULE = re.compile(
    r"add_url_rule\(\s*[\"']([^\"']+)[\"'][^)]*methods\s*=\s*\[([^\]]+)\]"
)
ROUTE_EXPRESS = re.compile(
    r"\b(\w+)\.(get|post|put|patch|delete|all)\(\s*[\"']([^\"']+)[\"']"
)
ROUTER_DEF = re.compile(r"(\w+)\s*=\s*(?:express\s*\.\s*)?Router\s*\(")
USE_MOUNT = re.compile(r"\.use\(\s*[\"']([^\"']+)[\"']\s*,\s*([\w.]+)")
BLUEPRINT_DEF = re.compile(r"(\w+)\s*=\s*Blueprint\s*\(")
BLUEPRINT_MOUNT = re.compile(
    r"register_blueprint\(\s*(\w+)[^)]*?url_prefix\s*=\s*[\"']([^\"']+)[\"']"
)


def _join(prefix: str, path: str) -> str:
    """Concatena prefixo de mount e caminho sem duplicar ou perder a barra."""
    if not prefix:
        return path
    if path in ("", "/"):
        return prefix or "/"
    return prefix.rstrip("/") + "/" + path.lstrip("/")


def _collect_mounts(sources: list[Path]) -> tuple[dict[str, str], list[str], set[str]]:
    """Mapeia variável de router/blueprint → prefixo de mount.

    Cobre `app.use('/api', router)` e `register_blueprint(bp, url_prefix='/x')`.
    Um mount cujo alvo é uma chamada de função (`app.use('/api', build(deps))`)
    não é resolvível estaticamente; nesse caso a lista de prefixos soltos é
    devolvida para o chamador aplicar a heurística de prefixo único.
    """
    named: dict[str, str] = {}
    loose: list[str] = []
    router_vars: set[str] = set()
    blueprint_vars: set[str] = set()

    for f in sources:
        text = read(f)
        router_vars.update(ROUTER_DEF.findall(text))
        blueprint_vars.update(BLUEPRINT_DEF.findall(text))

    for f in sources:
        text = read(f)
        for prefix, target in USE_MOUNT.findall(text):
            if target in router_vars or target in blueprint_vars:
                named[target] = prefix
            else:
                loose.append(prefix)
        for name, prefix in BLUEPRINT_MOUNT.findall(text):
            named[name] = prefix

    return named, sorted(set(loose)), router_vars | blueprint_vars


def detect_routes(sources: list[Path]):
    named_mounts, loose_mounts, container_vars = _collect_mounts(sources)
    # Heurística: um único prefixo solto no projeto é o mount do router que não
    # conseguimos nomear (ex.: `app.use('/api', buildRoutes(deps))`).
    fallback = loose_mounts[0] if len(loose_mounts) == 1 else ""

    routes = []
    for f in sources:
        text = read(f)

        for receiver, verb, path, methods in ROUTE_DECORATOR.findall(text):
            prefix = named_mounts.get(receiver, "")
            if not prefix and receiver not in ("app", "api", "bp"):
                prefix = fallback
            full = _join(prefix, path)
            if methods:
                for meth in re.findall(r"[\"'](\w+)[\"']", methods):
                    routes.append({"method": meth.upper(), "path": full, "file": str(f)})
            else:
                routes.append({"method": verb.upper(), "path": full, "file": str(f)})

        for path, methods in ROUTE_ADD_URL_RULE.findall(text):
            for meth in re.findall(r"[\"'](\w+)[\"']", methods):
                routes.append({"method": meth.upper(), "path": path, "file": str(f)})

        for receiver, verb, path in ROUTE_EXPRESS.findall(text):
            # Só `app`, `server` e routers declarados são registradores de rota.
            # Sem este filtro, `db.get("SELECT ...")` e `req.get('X-...')` viram rotas.
            if receiver not in ("app", "server") and receiver not in container_vars:
                continue
            prefix = "" if receiver in ("app", "server") else named_mounts.get(receiver, fallback)
            routes.append({
                "method": "GET" if verb.upper() == "ALL" else verb.upper(),
                "path": _join(prefix, path),
                "file": str(f),
            })

    seen, unique = set(), []
    for r in routes:
        key = (r["method"], r["path"])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return sorted(unique, key=lambda r: (r["path"], r["method"]))


def detect_architecture(root: Path, sources: list[Path], loc_by_lang: dict):
    top = {p.name for p in root.iterdir() if p.is_dir() and p.name not in IGNORE_DIRS}
    sub = set()
    for p in root.iterdir():
        if p.is_dir() and p.name not in IGNORE_DIRS:
            sub |= {c.name for c in p.iterdir() if c.is_dir()}
    layers = top | sub

    model_dirs = {"models", "model", "entities", "repositories", "repos"}
    service_dirs = {"services", "service", "domain", "usecases", "use_cases"}
    ctrl_dirs = {"controllers", "controller", "handlers"}
    view_dirs = {"views", "routes", "routers", "api", "endpoints"}

    present = {
        "models": bool(layers & model_dirs),
        "services": bool(layers & service_dirs),
        "controllers": bool(layers & ctrl_dirs),
        "views": bool(layers & view_dirs),
    }
    n_layers = sum(present.values())
    total_loc = sum(loc_by_lang.values()) if loc_by_lang else 0

    # Where does the code actually live? A project can have a services/ directory
    # and still keep every rule in routes/.
    layer_of = {}
    for name, group in (("models", model_dirs), ("services", service_dirs),
                        ("controllers", ctrl_dirs), ("views", view_dirs)):
        layer_of.update({d: name for d in group})
    loc_by_layer = {"models": 0, "services": 0, "controllers": 0, "views": 0, "other": 0}
    for f in sources:
        rel = f.relative_to(root).parts
        layer = next((layer_of[p] for p in rel[:-1] if p in layer_of), "other")
        loc_by_layer[layer] += len(read(f).splitlines())

    if len(sources) <= 5 or n_layers <= 1:
        shape = "monolithic"
    elif present["services"] and present["views"]:
        shape = "layered"
        # services exist but are empty relative to the transport layer
        if loc_by_layer["services"] and loc_by_layer["views"] > 2 * loc_by_layer["services"]:
            shape = "partial (layers exist, logic concentrated in routes)"
    else:
        shape = "partial"

    # largest file, and its responsibility breadth
    biggest, biggest_loc = None, 0
    for f in sources:
        n = len(read(f).splitlines())
        if n > biggest_loc:
            biggest, biggest_loc = f, n

    return {
        "shape": shape,
        "layers_present": present,
        "layer_count": n_layers,
        "loc_by_layer": loc_by_layer,
        "total_loc": total_loc,
        "largest_file": {"path": str(biggest.relative_to(root)) if biggest else None,
                         "loc": biggest_loc},
    }


DOMAIN_HINTS = [
    ({"produto", "pedido", "carrinho", "pagamento"}, "E-commerce"),
    ({"course", "courses", "enrollment", "enrollments", "payment"}, "LMS / education"),
    ({"task", "tasks", "todo"}, "Task manager"),
    ({"user", "users", "role"}, "user management"),
]


def detect_domain(tables, routes):
    nouns = set()
    for t in tables:
        nouns.add(t.rstrip("s"))
    for r in routes:
        for seg in r["path"].split("/"):
            seg = seg.strip()
            if seg and not seg.startswith("<") and not seg.startswith(":") and not seg.startswith("{"):
                nouns.add(seg.rstrip("s"))

    kind = None
    for keys, label in DOMAIN_HINTS:
        if nouns & keys:
            kind = label
            break

    # main resources: tables win, routes fill in
    main = [t for t in tables if t not in {"audit_logs", "migrations"}][:4]
    if not main:
        main = sorted(nouns)[:4]
    return kind or "unknown", main


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out")
    args = ap.parse_args()

    root = Path(args.project).resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {root}")

    sources = list(iter_sources(root))
    lang, counts, loc = detect_languages(root)
    deps, pins = read_manifests(root)
    framework, fw_lang = detect_framework(root, deps, sources)
    dbs, orms = detect_database(root, deps, sources)
    tables = detect_tables(sources)
    routes = detect_routes(sources)
    arch = detect_architecture(root, sources, loc)
    domain_kind, domain_resources = detect_domain(tables, routes)

    # O rótulo do framework não é a chave do manifest (@nestjs/core → NestJS).
    fw_key = next(
        (k for k, (label, _lang) in FRAMEWORKS.items() if label == framework), None
    )
    fw_version = pins.get(fw_key) if fw_key else None

    report = {
        "project": root.name,
        "language": lang,
        "language_counts": counts,
        "framework": framework,
        "framework_version": fw_version,
        "dependencies": deps,
        "database": dbs,
        "orm": orms,
        "tables": tables,
        "domain": {"kind": domain_kind, "resources": domain_resources},
        "architecture": arch,
        "source_files": len(sources),
        "routes": routes,
        "route_count": len(routes),
    }

    fw_display = framework or "no framework detected"
    if fw_version:
        if fw_version[:1] in "^~>":
            fw_display += f" {fw_version} (range)"
        else:
            fw_display += f" {fw_version}"
    db_display = ", ".join(dbs) if dbs else "none detected"
    if orms:
        db_display += f" ({', '.join(orms)})"

    tabelas_display = ", ".join(tables) if tables else "none detected"
    if dbs:
        tabelas_display += f" ({', '.join(dbs)})"

    print("================================")
    print("PHASE 1: PROJECT ANALYSIS")
    print("================================")
    print(f"Language:      {lang or 'unknown'}")
    print(f"Framework:     {fw_display}")
    print(f"Dependencies:  {', '.join(deps) if deps else 'none detected'}")
    print(f"Domain:        {domain_kind} ({', '.join(domain_resources) or 'n/a'})")
    print(f"Architecture:  {arch['shape']} — {arch['layer_count']} layer(s), "
          f"largest file {arch['largest_file']['loc']} LOC")
    print(f"Source files:  {len(sources)} files analyzed ({arch['total_loc']} lines)")
    print(f"DB tables:     {tabelas_display}")
    print("================================")

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
