"""Format check that agents run on their own answer. check.py KIND RESPONSE.json SPEC.json"""
import importlib.util, json, sys
ROOT = "/home/claude/hypogen-event-research"
sys.path.insert(0, ROOT)
_spec = importlib.util.spec_from_file_location("split_check", ROOT + "/research/hypogen2/deep_brief_split/check.py")
_split = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_split)
earlier = _split.problems
from research_app.brief_refine import GapPlan
from research_app.discovery import SearchPass


def problems(kind, v, spec):
    if kind == "plan":
        GapPlan.model_validate(v)
        return []
    if kind == "searches":
        if not isinstance(v, dict) or set(v) != set(spec):
            return ["top-level keys must be exactly " + ", ".join(spec)]
        for name, row in v.items():
            if not isinstance(row.get("seen_urls"), list):
                return [f"{name}: needs seen_urls, a list"]
            SearchPass.model_validate({k: x for k, x in row.items() if k != "seen_urls"})
        return []
    return earlier(kind, v, spec)


if __name__ == "__main__":
    try:
        issues = problems(sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8")), json.load(open(sys.argv[3], encoding="utf-8")))
    except Exception as exc:
        issues = [f"{type(exc).__name__}: {str(exc)[:900]}"]
    print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
