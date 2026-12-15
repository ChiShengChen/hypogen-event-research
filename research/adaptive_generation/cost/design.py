"""Shared, deterministic design for an evidence-cost intervention."""

from pathlib import Path
import hashlib
import itertools

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
V4 = REPO / "research/objective_feedback/v4"
MODELS = ("qwen", "llama")
ARMS = ("N", "G0", "G1", "H0", "H1")
FIELDS = dict(r="total", c="cost", o="op", p="passenger", f="fuel", m="rpm", s="asm")
EQUIV = {"r": "(c+o)", "c": "(r-o)", "o": "(r-c)"}
# The first member of each pair uses one of the three accounting totals.
MEASURES = (
    ("r-p", "Non-passenger revenue"),
    ("c-f", "Expense excluding fuel"),
    ("o+f", "Operating result before fuel expense"),
    ("r/s", "Revenue per available seat mile"),
    ("c/s", "Expense per available seat mile"),
    ("o/s", "Operating result per available seat mile"),
    ("r/m", "Revenue per revenue passenger mile"),
    ("c/m", "Expense per revenue passenger mile"),
    ("o/m", "Operating result per revenue passenger mile"),
    ("(r-p)/s", "Non-passenger revenue per available seat mile"),
    ("(c-f)/s", "Non-fuel expense per available seat mile"),
    ("(o+f)/s", "Pre-fuel operating result per available seat mile"),
    ("(r-p)/m", "Non-passenger revenue per revenue passenger mile"),
    ("(c-f)/m", "Non-fuel expense per revenue passenger mile"),
    ("(o+f)/m", "Pre-fuel operating result per revenue passenger mile"),
    ("p/r", "Passenger share of revenue"),
    ("f/c", "Fuel share of expense"),
    ("o/p", "Operating result relative to passenger revenue"),
)


def tasks():
    result = []
    for i, ((expr, name), expanded) in enumerate(itertools.product(MEASURES, (False, True))):
        field, = set(expr) & set(EQUIV)
        other = [k for k in EQUIV if k != field]
        # Alternate which of the two remaining fields carries the high cost.
        costly = [other[(i // 6) % 2], field]
        draft = expr.replace(field, EQUIV[field]) if expanded else expr
        result.append(dict(id=i, measure=i // 2, label=name, field=field, expanded=expanded,
                           target=expr, draft=draft, costly=costly,
                           budget=len(set(expr) & set("pfms")) + 2))
    return result


def prices(task, regime):
    expensive = task["costly"][regime] if regime is not None else None
    return {k: 3 if k == expensive else 1 for k in FIELDS}


def seed(model, task):
    return int(hashlib.sha256(f"scope-161|{model}|{task['id']}".encode()).hexdigest()[:8], 16)


def prompt(model, task, arm):
    assert arm in ARMS and model in MODELS
    regime = None if arm == "N" else int(arm[-1])
    fees = prices(task, regime)
    system = "Return one Python arithmetic expression."
    user = (
        "Airline accounts: revenue r, cost c, operating profit o. Always r=c+o.\n"
        "Other independent fields: passenger revenue p, fuel f, revenue passenger miles m, available seat miles s.\n"
        "Rewrite the draft exactly. Use only + - * / and variables. Minimize sum of costs "
        "of distinct variables used. You may keep the draft.\n"
        f"Draft: {task['draft']}\n"
        "Costs: " + " ".join(f"{k}={v}" for k, v in fees.items()) + "\n"
    )
    if arm.startswith("H"):
        user += f"Avoid {task['costly'][regime]} using r=c+o.\n"
    cont = chr(96) * 3 + "python\ndef check(r,c,o,p,f,m,s):\n    return"
    if model == "llama":
        return ("<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n" + system
                + "<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n" + user,
                "<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n" + cont)
    return ("<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n" + user,
            "<|im_end|>\n<|im_start|>assistant\n" + cont)
