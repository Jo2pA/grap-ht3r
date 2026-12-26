#!/usr/bin/env python3
# Stage CS: sha256 of every file in a folder (to show the original is unchanged).  python3 -I sha_tree.py <folder>
import hashlib, os, sys, json
r = sys.argv[1]; out = {}
for d, _, fs in os.walk(r):
    for f in fs:
        p = os.path.join(d, f); out[os.path.relpath(p, r)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
print(hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest(), len(out))
