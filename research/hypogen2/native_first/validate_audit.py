"""Format check an auditor runs on its own answer. Usage: validate_audit.py RESPONSE.json PROMPT.txt"""
import json, sys
text = open(sys.argv[2], encoding="utf-8").read()
ids = sorted(r["id"] for r in json.loads(text[text.index("\n") + 1:]))
try:
    got = json.load(open(sys.argv[1], encoding="utf-8"))
    ok = sorted(x["id"] for x in got) == ids and all(
        isinstance(x["errors"], list) and all(set(e) == {"field", "quote", "why"} for e in x["errors"]) for x in got)
except Exception as exc:
    ok, got = False, exc
print("OK" if ok else "FIX: need a JSON array with exactly these ids, each with errors[{field,quote,why}]: " + ",".join(ids))
