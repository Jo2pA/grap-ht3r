# Reports names that are used but never defined/imported, for every .py under the current directory (stage S, 2026-11-15).
# Small stand-in for a linter (pyflakes is not installed). Prints "path:line: undefined name 'x'" and exits 1 if any.
# Run: python3 -I -B guard/undefined_names.py   (cwd = workspace)
import ast, builtins, os, sys

def defined_in(node):
    out = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: out.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)): out.add(n.id)
        elif isinstance(n, ast.arg): out.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name: out.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)): out.update(n.names)
    return out

def check(path):
    tree = ast.parse(open(path, encoding="utf-8").read(), path)
    known = defined_in(tree) | set(dir(builtins)) | {"__file__", "__name__", "__doc__"}
    return [(n.lineno, n.id) for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in known]

bad = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
    for f in sorted(files):
        if f.endswith(".py"):
            p = os.path.relpath(os.path.join(root, f))
            try: bad += [f"{p}:{ln}: undefined name '{x}'" for ln, x in check(p)]
            except SyntaxError as e: bad.append(f"{p}:{e.lineno}: syntax error")
print("\n".join(bad) if bad else "no undefined names")
sys.exit(1 if bad else 0)
