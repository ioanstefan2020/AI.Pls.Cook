#!/usr/bin/env python3
"""wiring_audit.py - code that exists and passes its tests but is never started.

Typical failure: an ingestion worker, a message subscriber or an alert scheduler is written and
unit-tested, but the application's entry point never imports or starts it, so the running system does
nothing. Tests alone cannot see this.

Python: builds the import graph from the entry points (main.py, app.py, __main__.py, wsgi/asgi, cli.py,
scripts/, any file with a __main__ block, plus kit.json wiring.entrypoints) and reports
  UNWIRED   non-test modules that no entry point reaches (imported only by tests)
  NEVER-STARTED  service-like classes (Worker, Subscriber, Consumer, Scheduler, ...) that no reachable
                 non-test code instantiates
JS/TS: import graph from the entry points (package.json main/bin/scripts, index.html scripts, main/index/server/app/cli
       files, framework route folders, kit.json wiring.entrypoints). Reports
  UNWIRED   non-test modules no entry point reaches (written, maybe tested, never started)
  UNREFERENCED  exports (components, pages, hooks) that no non-test file references. An export that exists only for
                tests is allowed when the line above it (or the line itself) carries  kit:test-only
Ignore with kit.json  "wiring": {"ignore": ["path/glob", "ClassName"], "entrypoints": ["glob"]}.
Usage: python3 tools/wiring_audit.py        exit 0 = nothing found, 1 = findings
"""
import ast
import fnmatch
import json
import re
import sys
from pathlib import Path

ROOT = Path.cwd()
SKIP = {"node_modules", ".venv", "venv", "dist", "build", ".git", "__pycache__", ".kit", ".agents", ".opencode", "docs",
        "TAILOR", "tools", ".mypy_cache", ".pytest_cache", ".ruff_cache", "coverage", ".next", "alembic", "migrations", "versions"}
TEST_DIRS = {"tests", "test", "__tests__", "e2e", "spec"}
ENTRY_NAMES = {"main.py", "app.py", "__main__.py", "manage.py", "wsgi.py", "asgi.py", "cli.py", "run.py", "runner.py", "server.py"}
SERVICE_NAME = re.compile(r"(Worker|Service|Subscriber|Consumer|Scheduler|Engine|Job|Poller|Listener|Server|Runner|Handler|Manager)$")
SERVICE_METHODS = {"start", "run", "serve", "stop", "loop", "consume", "listen", "schedule", "run_forever"}


MARKER = re.compile(r"(#|//)\s*(wiring:\s*ignore|kit:test-only)")


def has_marker(rel):
    """A module whose first 8 lines carry '# wiring: ignore' (or kit:test-only) is a deliberate exception."""
    try:
        head = "\n".join((ROOT / rel).read_text(errors="ignore").splitlines()[:8])
    except Exception:
        return False
    return bool(MARKER.search(head))


def cfg():
    p = ROOT / "kit.json"
    return json.loads(p.read_text()).get("wiring", {}) if p.exists() else {}


def is_test(rel):
    n = rel.name
    return (any(x in TEST_DIRS for x in rel.parts[:-1]) or n.startswith("test_") or n.endswith("_test.py")
            or n == "conftest.py" or ".test." in n or ".spec." in n)


def files(ext):
    out = []
    for f in ROOT.rglob("*"):
        if f.is_file() and f.suffix in ext:
            rel = f.relative_to(ROOT)
            if not any(p in SKIP for p in rel.parts[:-1]):
                out.append(rel)
    return out


def audit_python(ignore, extra_entries):
    py = files({".py"})
    if not py:
        return []
    index = {}
    for rel in py:
        parts = list(rel.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        for i in range(len(parts)):
            key = ".".join(parts[i:])
            if key:
                index.setdefault(key, []).append(rel)
    trees, calls, imports = {}, {}, {}
    for rel in py:
        try:
            t = ast.parse((ROOT / rel).read_text(errors="ignore"))
        except SyntaxError:
            continue
        trees[rel] = t
        c, imps = set(), set()
        for node in ast.walk(t):
            if isinstance(node, ast.Call):
                f = node.func
                c.add(f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else "")
            elif isinstance(node, ast.Import):
                for a in node.names:
                    imps.add((a.name, 0, ()))
            elif isinstance(node, ast.ImportFrom):
                imps.add((node.module or "", node.level, tuple(a.name for a in node.names)))
        calls[rel], imports[rel] = c, imps

    def resolve(mod, level, names, cur):
        found = set()
        cands = []
        if level:
            base = cur.parent
            for _ in range(level - 1):
                base = base.parent
            stem = base.joinpath(*mod.split(".")) if mod else base
            cands += [stem.with_suffix(".py"), stem / "__init__.py"]
            for n in names:
                cands += [(stem / n).with_suffix(".py"), stem / n / "__init__.py"]
            found |= {c for c in cands if c in trees}
        else:
            keys = [mod] + [f"{mod}.{n}" for n in names]
            for k in keys:
                for rel in index.get(k, []):
                    found.add(rel)
        return found

    graph = {rel: set() for rel in trees}
    for rel, imps in imports.items():
        for mod, level, names in imps:
            graph[rel] |= resolve(mod, level, names, rel)

    entries = set()
    for rel, t in trees.items():
        if is_test(rel):
            continue
        has_main = any(isinstance(n, ast.If) and "__name__" in ast.dump(n.test) for n in t.body)
        if rel.name in ENTRY_NAMES or has_main or "scripts" in rel.parts or any(fnmatch.fnmatch(rel.as_posix(), g) for g in extra_entries):
            entries.add(rel)
    reach, stack = set(entries), list(entries)
    while stack:
        cur = stack.pop()
        for nxt in graph.get(cur, ()):
            if nxt not in reach and not is_test(nxt):
                reach.add(nxt)
                stack.append(nxt)

    findings = []
    if not entries:
        return ["no Python entry point found (main.py, app.py, __main__ block...): set kit.json wiring.entrypoints"]
    for rel in sorted(trees):
        if is_test(rel) or rel in reach or rel.name == "__init__.py" or rel.as_posix() in ignore or any(fnmatch.fnmatch(rel.as_posix(), g) for g in ignore) or has_marker(rel):
            continue
        importers = [r for r, g in graph.items() if rel in g]
        tests_only = importers and all(is_test(r) for r in importers)
        why = "imported only by tests" if tests_only else "imported by nothing"
        findings.append(f"UNWIRED module {rel.as_posix()}: {why}; no entry point reaches it")
    for rel in sorted(reach):
        for node in trees[rel].body:
            if not isinstance(node, ast.ClassDef) or node.name in ignore:
                continue
            methods = {m.name for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
            if not (SERVICE_NAME.search(node.name) or methods & SERVICE_METHODS):
                continue
            made = any(node.name in calls[r] for r in reach if r != rel)
            if not made and not any(isinstance(b, ast.Name) and b.id in ("Exception", "BaseModel", "Enum") for b in node.bases):
                findings.append(f"NEVER-STARTED {node.name} ({rel.as_posix()}:{node.lineno}): service-like class that no non-test code outside its own module instantiates")
    return findings


EXPORT = re.compile(r"export\s+(?:default\s+)?(?:async\s+)?(?:function|class|const)\s+([A-Za-z_][A-Za-z0-9_]*)")
JS_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
IMPORT = re.compile(r"""(?:import|export)\s+(?:[^'"`;]*?\s+from\s+)?['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)|import\(\s*['"]([^'"]+)['"]\s*\)""")
JS_ENTRY_NAMES = {"main", "index", "server", "app", "cli", "bootstrap"}
FRAMEWORK_ROUTES = {"next": ("pages", "app", "src/pages", "src/app"), "nuxt": ("pages",), "astro": ("src/pages",),
                    "@sveltejs/kit": ("src/routes",), "@remix-run/node": ("app/routes",), "@remix-run/react": ("app/routes",)}
SCRIPT_REF = re.compile(r"[\w./@-]+\.(?:tsx?|jsx?|mjs|cjs)")
TEST_ONLY = re.compile(r"kit:test-only|wiring:\s*ignore")


def js_resolve(spec, cur, known):
    """Resolve a relative or @/ ~/ import to a project file, or None (packages are not in the graph)."""
    if spec.startswith("."):
        base = (cur.parent / spec)
    elif spec.startswith(("@/", "~/")):
        base = Path("src") / spec[2:]
    else:
        return None
    base = Path(*[p for p in base.parts if p != "."]) if base.parts else base
    norm = []
    for part in base.parts:
        if part == ".." and norm and norm[-1] != "..":
            norm.pop()
        else:
            norm.append(part)
    base = Path(*norm) if norm else Path(".")
    stem = base.with_suffix("") if base.suffix in JS_EXT else base
    cands = [base] + [Path(str(stem) + e) for e in sorted(JS_EXT)] + [stem / f"index{e}" for e in sorted(JS_EXT)]
    for c in cands:
        if c in known:
            return c
    return None


def js_entries(known, extra):
    ent = set()
    pj = ROOT / "package.json"
    refs, route_roots = [], ()
    if pj.exists():
        try:
            d = json.loads(pj.read_text())
        except ValueError:
            d = {}
        deps = {**(d.get("dependencies") or {}), **(d.get("devDependencies") or {})}
        route_roots = tuple(r for fw, rs in FRAMEWORK_ROUTES.items() if fw in deps for r in rs)
        for k in ("main", "module"):
            if isinstance(d.get(k), str):
                refs.append(d[k])
        b = d.get("bin")
        refs += [b] if isinstance(b, str) else list((b or {}).values())
        for v in (d.get("scripts") or {}).values():
            refs += SCRIPT_REF.findall(v)
    for h in ROOT.glob("**/index.html"):
        if not any(p in SKIP for p in h.relative_to(ROOT).parts[:-1]):
            refs += re.findall(r"""<script[^>]+src=["']([^"']+)["']""", h.read_text(errors="ignore"))
    for r in refs:
        r = r.lstrip("/")
        stem = Path(r).with_suffix("") if Path(r).suffix in JS_EXT else Path(r)
        for k in known:
            if k == Path(r) or k.with_suffix("") == stem or (Path("dist") in k.parents):
                ent.add(k)
        # compiled output (dist/x.js) points at source (src/x.ts)
        parts = list(Path(r).with_suffix("").parts)
        if parts and parts[0] in ("dist", "build", "lib", "out"):
            tail = parts[1:]
            for k in known:
                if list(k.with_suffix("").parts[-len(tail):]) == tail and len(tail):
                    ent.add(k)
    for k in known:
        n = k.stem.split(".")[0]
        top = k.parent in (Path("."), Path("src"))
        if (n in JS_ENTRY_NAMES and top) or n.endswith(".config") or ".config." in k.name or "scripts" in k.parts or "bin" in k.parts:
            ent.add(k)
        if any(k.as_posix().startswith(r.rstrip("/") + "/") for r in route_roots):  # framework file-system routes
            ent.add(k)
        if any(fnmatch.fnmatch(k.as_posix(), g) for g in extra):
            ent.add(k)
    return ent


def audit_js(ignore, extra_entries):
    all_js = [f for f in files(JS_EXT) if not f.name.endswith(".d.ts")]
    js = [f for f in all_js if not is_test(f)]
    if not js:
        return []
    texts = {f: (ROOT / f).read_text(errors="ignore") for f in all_js}
    known = set(all_js)
    graph = {f: set() for f in all_js}
    for f, tx in texts.items():
        for m in IMPORT.finditer(tx):
            spec = next(g for g in m.groups() if g)
            r = js_resolve(spec, f, known)
            if r:
                graph[f].add(r)
    entries = {e for e in js_entries(known, extra_entries) if not is_test(e)}
    out = []
    if entries:
        reach, stack = set(entries), list(entries)
        while stack:
            for nxt in graph.get(stack.pop(), ()):
                if nxt not in reach and not is_test(nxt):
                    reach.add(nxt)
                    stack.append(nxt)
        for f in sorted(js):
            if f in reach or f.as_posix() in ignore or any(fnmatch.fnmatch(f.as_posix(), g) for g in ignore):
                continue
            importers = [r for r, g in graph.items() if f in g]
            why = "imported only by tests" if importers and all(is_test(r) for r in importers) else "imported by nothing"
            out.append(f"UNWIRED module {f.as_posix()}: {why}; no entry point reaches it")
    else:
        out.append("no JS/TS entry point found (package.json main/bin/scripts, src/main|index|server): set kit.json wiring.entrypoints")
    jtexts = {f: texts[f] for f in js}
    for f, tx in jtexts.items():
        if f.name in ("main.tsx", "main.ts", "index.tsx", "index.ts", "vite-env.d.ts", "App.tsx") or f.name.endswith(".d.ts"):
            continue
        lines = tx.splitlines()
        for i, line in enumerate(lines):
            m = EXPORT.search(line)
            if not m:
                continue
            name = m.group(1)
            if name in ignore or TEST_ONLY.search(line) or (i and TEST_ONLY.search(lines[i - 1])):
                continue
            pat = re.compile(r"\b" + re.escape(name) + r"\b")
            if not any(pat.search(t2) for f2, t2 in jtexts.items() if f2 != f):
                out.append(f"UNREFERENCED export {name} in {f.as_posix()}: nothing outside tests uses it (page not routed? component never rendered? "
                           f"if it exists for tests only, mark it with a kit:test-only comment)")
    return out


def main():
    c = cfg()
    ignore = set(c.get("ignore", []))
    findings = audit_python(ignore, c.get("entrypoints", [])) + audit_js(ignore, c.get("entrypoints", []))
    for f in findings:
        print(f)
    print(f"wiring audit: {len(findings)} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
