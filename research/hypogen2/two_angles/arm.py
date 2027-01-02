"""One arm, run with the product's own code and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json ANSWERS.json OUT.json [same]

The work is done by ../turning_point/arm.py. ``same`` asks the second three questions from the first
side again, so it makes exactly as many calls as asking from the other side.
"""
from pathlib import Path
import importlib.util, json, sys

same = sys.argv[-1] == "same"
if same:
    sys.argv.pop()
spec = importlib.util.spec_from_file_location("turning_arm", Path(__file__).resolve().parents[1] / "turning_point" / "arm.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
if same:
    first = base.brief_refine.PLAN_PROMPT
    base.brief_refine.SIDES = {"size": first, "again": first + "\nasked 是已經要查的問題，不要重複。"}

if __name__ == "__main__":
    events, collected, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:3])
    out = {e["id"]: base.run(e, collected[e["id"]], answers) for e in events}
    json.dump(out, open(base.paths[3], "w", encoding="utf-8"), ensure_ascii=False)
