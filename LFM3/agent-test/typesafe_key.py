#!/usr/bin/env python3
# typesafe_key.py — keep the TypeSafe (Jev) API key in the macOS Keychain, never on screen, in files, logs or argv. 2026-11-15.
#
#   python3 -I typesafe_key.py set      # hidden input, shape check (length/spaces/brackets), then stored; replaces an existing one
#   python3 -I typesafe_key.py status   # says only whether a key is stored (never the value)
#   python3 -I typesafe_key.py delete   # removes it from the Keychain
#   python3 -I typesafe_key.py selftest # checks the store/load path with a dummy item, then removes it
#
# From code:  from typesafe_key import load_key;  key = load_key()   # TYPESAFE_API_KEY env first, then the Keychain; None if neither
# Rules kept here: the key is passed to `security` only through its own hidden prompt (set) or read from its stdout (load);
# nothing in this file prints, logs, or writes the value. Send it only in the Authorization header of a request to the TypeSafe API.
import os, subprocess, sys

SERVICE = "typesafe-api"            # Keychain item name
ACCOUNT = os.environ.get("USER", "user")

def _security(*args, stdin=None):
    return subprocess.run(["/usr/bin/security", *args], capture_output=True, text=True, stdin=stdin)

def load_key(service=SERVICE):
    env = os.environ.get("TYPESAFE_API_KEY")
    if env: return env.strip()
    r = _security("find-generic-password", "-a", ACCOUNT, "-s", service, "-w")
    return r.stdout.strip() or None if r.returncode == 0 else None

def stored(service=SERVICE):
    return _security("find-generic-password", "-a", ACCOUNT, "-s", service).returncode == 0

def _store(value, service):
    # `security -i` reads commands from stdin, so the value travels through a pipe, never through argv (not visible in ps).
    q = '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    cmd = f'add-generic-password -U -a "{ACCOUNT}" -s "{service}" -l "TypeSafe API key" -w {q}\n'
    return subprocess.run(["/usr/bin/security", "-i"], input=cmd, capture_output=True, text=True).returncode == 0

def check_shape(value):
    # Only the shape is checked; the value is never shown. Returns a reason string, or "" when it looks like an API key.
    if len(value) < 20: return f"too short ({len(value)} characters): the paste probably did not go in"
    if any(c.isspace() for c in value): return "contains spaces or line breaks"
    if value[0] in "{[\"'" or value[-1] in "}]\"'": return "starts or ends with a bracket or a quote: paste the key itself, not JSON around it"
    return ""

def set_key(service=SERVICE):
    # Changed 2026-11-15 22:2x: the first version used security's own prompt, and a pasted key arrived as 1 character. Now:
    # hidden input with getpass -> shape check (length, spaces, brackets) -> stored through security's stdin.
    import getpass
    if not sys.stdin.isatty():
        sys.exit("run this in a terminal (typing is hidden)")
    value = getpass.getpass("TypeSafe API key (hidden; paste, then Enter): ").strip()
    why = check_shape(value)
    if why: sys.exit("not stored: " + why)
    ok = _store(value, service) and load_key_from_keychain(service) == value
    del value
    print("stored in the Keychain (length and shape checked; value not shown)" if ok else "not stored")

def load_key_from_keychain(service=SERVICE):
    r = _security("find-generic-password", "-a", ACCOUNT, "-s", service, "-w")
    return r.stdout.strip() if r.returncode == 0 else None

def delete_key(service=SERVICE):
    print("deleted" if _security("delete-generic-password", "-a", ACCOUNT, "-s", service).returncode == 0 else "nothing to delete")

def selftest():
    svc = SERVICE + "-selftest"; dummy = "dummy-not-a-secret-123"
    _security("delete-generic-password", "-a", ACCOUNT, "-s", svc)
    dummy = "dummy_not_a_secret_0123456789abcdef"
    shape_ok = check_shape(dummy) == "" and check_shape("{") != "" and check_shape("ab cd" * 5) != ""
    _store(dummy, svc)   # same path as set_key (stdin of security -i)
    saved = os.environ.pop("TYPESAFE_API_KEY", None)
    ok = load_key(svc) == dummy and stored(svc) and shape_ok
    _security("delete-generic-password", "-a", ACCOUNT, "-s", svc)
    gone = not stored(svc)
    if saved is not None: os.environ["TYPESAFE_API_KEY"] = saved
    print("selftest", "ok" if ok and gone else "FAILED", f"(stored-and-loaded={ok}, removed={gone})")
    return ok and gone

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "set": set_key()
    elif cmd == "delete": delete_key()
    elif cmd == "selftest": sys.exit(0 if selftest() else 1)
    else: print("key stored in the Keychain" if stored() else "no key in the Keychain",
                "| TYPESAFE_API_KEY env is set" if os.environ.get("TYPESAFE_API_KEY") else "| TYPESAFE_API_KEY env is not set")
