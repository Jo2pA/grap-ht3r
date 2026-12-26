#!/usr/bin/env python3
# Edit Verifier v2 (PLAN.md stage BQ). Rules are code, polished against Claude (Opus) labels; the held-out cases are
# judged by the user. v1 = exactly one file changed. v2 adds, from round 2's miss (H03: a dropped comma left config.json
# unreadable, v1 said ok): every changed .json must load and every changed .py must parse.
#   verdict(ledger_row, packet) -> "ok" | "escalate";  reasons(...) -> list of why not ok
import ast, json, os

def reasons(rec, packet=None):
    changed = rec.get("changed") or []
    out = []
    if len(changed) != 1: out.append("no file changed" if not changed else f"{len(changed)} files changed")
    ws = os.path.join(rec.get("run_dir") or "", "ws")
    for c in changed:
        if c.get("change") == "deleted": continue
        p = os.path.join(ws, c["file"])
        try: text = open(p, encoding="utf-8").read()
        except OSError as e: out.append(f"cannot read {c['file']}: {e}"); continue
        if c["file"].endswith(".json"):
            try: json.loads(text)
            except ValueError as e: out.append(f"{c['file']} is not valid JSON: {e}")
        elif c["file"].endswith(".py"):
            try: ast.parse(text)
            except SyntaxError as e: out.append(f"{c['file']} does not parse: {e.msg} (line {e.lineno})")
    return out

def verdict(rec, packet=None):
    return "ok" if not reasons(rec, packet) else "escalate"
