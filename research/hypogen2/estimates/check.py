"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import importlib.util, json, sys
ROOT = "/home/claude/hypogen-event-research"
sys.path.insert(0, ROOT)
_spec = importlib.util.spec_from_file_location("split_check", ROOT + "/research/hypogen2/deep_brief_split/check.py")
_split = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_split)


def problems(kind, v, spec):
    if kind != "votes":
        return _split.problems(kind, v, spec)
    issues = _split.problems("votes", v, spec)
    if not issues and any(r.get("clearer") not in ("A", "B", "tie") for r in v):
        issues.append("each row needs clearer: A, B or tie")
    return issues


if __name__ == "__main__":
    try:
        issues = problems(sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8")), json.load(open(sys.argv[3], encoding="utf-8")))
    except Exception as exc:
        issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
    print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
