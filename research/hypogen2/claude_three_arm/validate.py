"""Format and length check that a generating or judging agent runs on its own answer.

It checks structure only: valid JSON, the response schema, and the common
character cap. It never screens content, so it reveals nothing about how an
answer will later be scored. Usage:

  validate.py card   RESPONSE.json
  validate.py batch  RESPONSE.json SCHEMA.json
  validate.py votes  RESPONSE.json ID[,ID...]
"""
import json
import sys
from pathlib import Path

CAP = 3200
CARD = ("question", "mechanism", "rival", "expected", "alternative", "check")


def problems(kind, text, extra):
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        return [f"not valid JSON: {exc}"]
    found = []
    if kind in ("card", "batch") and len(text.strip()) > CAP:
        found.append(f"too long: {len(text.strip())} characters, limit {CAP}")
    if kind == "card":
        if not isinstance(value, dict) or set(value) != set(CARD):
            found.append("must be an object with exactly these keys: " + ", ".join(CARD))
        elif not all(isinstance(v, str) and v.strip() for v in value.values()):
            found.append("every field must be a non-empty string")
    elif kind == "batch":
        import jsonschema

        schema = json.loads(Path(extra).read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        for err in sorted(validator.iter_errors(value), key=lambda e: list(e.path))[:8]:
            where = "/".join(str(p) for p in err.path) or "(root)"
            found.append(f"{where}: {err.message[:160]}")
        if isinstance(value, dict) and len(value.get("candidates", [])) > 3:
            found.append("at most 3 candidates")
    elif kind == "votes":
        ids = extra.split(",")
        if not isinstance(value, list) or len(value) != len(ids):
            found.append(f"must be an array with exactly {len(ids)} items")
        else:
            seen = [row.get("id") if isinstance(row, dict) else None for row in value]
            if sorted(map(str, seen)) != sorted(ids):
                found.append("ids must be exactly: " + ", ".join(ids))
            for row in value:
                if not isinstance(row, dict) or row.get("winner") not in ("A", "B", "tie"):
                    found.append('each item needs "winner" equal to "A", "B" or "tie"')
                    break
                if not isinstance(row.get("reason"), str) or not row["reason"].strip():
                    found.append('each item needs a non-empty "reason"')
                    break
    else:
        found.append("unknown kind")
    return found


if __name__ == "__main__":
    kind, path = sys.argv[1], sys.argv[2]
    issues = problems(kind, Path(path).read_text(encoding="utf-8"), sys.argv[3] if len(sys.argv) > 3 else "")
    print("OK" if not issues else "FIX:\n- " + "\n- ".join(issues))
    sys.exit(0 if not issues else 1)
