"""Open expression tasks. Never eval or execute generated source."""

from functools import lru_cache
from itertools import product
from pathlib import Path
import ast, operator, math, json
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
LOGS = ROOT / "logs"
MODELS = {
    "qwen": (
        "Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF",
        "ebb2015119c907b064c512bf053e945850b5875f",
        "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf",
        "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32",
    ),
    "smol": (
        "bartowski/SmolLM2-360M-Instruct-GGUF",
        "7be6f65f1db715fe5dc5a4634c0d459b4eed42ec",
        "SmolLM2-360M-Instruct-Q4_K_M.gguf",
        "2fa3f013dcdd7b99f9b237717fa0b12d75bbb89984cc1274be1471a465bac9c2",
    ),
}
BOOK = {
    "affine": ["x+y", "x-y", "y-x", "2*x+y", "x+2*y", "x+y+1"],
    "product": ["x*y", "-x*y", "2*x*y", "x*y+1", "x*(y+1)", "(x-1)*y"],
    "order": [
        "max(x,y)",
        "min(x,y)",
        "abs(x-y)",
        "abs(x+y)",
        "max(x-y,0)",
        "min(abs(x),abs(y))",
    ],
    "integer": ["(x+y)//2", "(x+y)%2", "x%3+y", "x+y%3", "x^y", "x&y"],
    "quadratic": ["x*x+y", "x+y*y", "x*x+y*y", "x*x-y*y", "(x+y)**2", "(x-y)**2"],
    "composed": [
        "abs(x*y)",
        "abs(x)+abs(y)",
        "max(x,y)**2",
        "min(x,y)+1",
        "x*y+x+y",
        "(x-y)*(x+y+1)",
    ],
}
RULES = [(a, b) for a, exprs in BOOK.items() for b in exprs]
INP, GEN = 208, 24
SLOTS = ["D"] + [c + str(i) for c in "FCGPT" for i in (1, 2)]
INNER = list(product(range(-4, 5), repeat=2))
OUTER = [(x, y) for x, y in product(range(-8, 9), repeat=2) if max(abs(x), abs(y)) > 4]
GRID = INNER + OUTER
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.BitXor: operator.xor,
    ast.BitOr: operator.or_,
    ast.BitAnd: operator.and_,
    ast.Pow: pow,
}
CMP = {
    ast.Lt: operator.lt,
    ast.Gt: operator.gt,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.LtE: operator.le,
    ast.GtE: operator.ge,
}
FUN = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "int": int,
    "float": float,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
    "sin": math.sin,
    "cos": math.cos,
    "log": math.log,
    "exp": math.exp,
    "pow": pow,
}


def capped(x):
    if type(x) not in (int, float, bool) or abs(x) > 1e6 or not math.isfinite(x):
        raise ValueError
    return x


def make(n):
    if isinstance(n, ast.Name) and n.id in ("x", "y"):
        return (lambda x, y: x) if n.id == "x" else (lambda x, y: y)
    if isinstance(n, ast.Constant):
        z = capped(n.value)
        return lambda x, y: z
    if isinstance(n, ast.UnaryOp):
        op = {
            ast.USub: operator.neg,
            ast.UAdd: operator.pos,
            ast.Invert: operator.invert,
            ast.Not: operator.not_,
        }[type(n.op)]
        child = make(n.operand)
        return lambda x, y: capped(op(child(x, y)))
    if isinstance(n, ast.BinOp):
        op = OPS[type(n.op)]
        a, b = make(n.left), make(n.right)

        def apply(x, y):
            u, v = a(x, y), b(x, y)
            if op is pow and abs(v) > 6:
                raise ValueError
            return capped(op(u, v))

        return apply
    if isinstance(n, ast.Call) and not n.keywords and 1 <= len(n.args) <= 3:
        if isinstance(n.func, ast.Name):
            key = n.func.id
        elif (
            isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "math"
        ):
            key = n.func.attr
        else:
            raise ValueError
        f = FUN[key]
        args = [make(a) for a in n.args]

        def call(x, y):
            v = [a(x, y) for a in args]
            if key == "pow" and (len(v) != 2 or abs(v[1]) > 6):
                raise ValueError
            if key == "round" and len(v) > 1 and abs(v[1]) > 9:
                raise ValueError
            return capped(f(*v))

        return call
    if isinstance(n, ast.Compare) and len(n.ops) == 1:
        a, b = make(n.left), make(n.comparators[0])
        cmp = CMP[type(n.ops[0])]
        return lambda x, y: cmp(a(x, y), b(x, y))
    if isinstance(n, ast.IfExp):
        t, a, b = map(make, (n.test, n.body, n.orelse))
        return lambda x, y: (a if t(x, y) else b)(x, y)
    raise ValueError


@lru_cache(4000)
def values(expr):
    empty = np.full(len(GRID), np.nan)
    try:
        if not expr or len(expr) > 160:
            raise ValueError
        tree = ast.parse(expr, mode="eval")
        if len(list(ast.walk(tree))) > 70:
            raise ValueError
        f = make(tree.body)
    except (
        SyntaxError,
        KeyError,
        ValueError,
        TypeError,
        OverflowError,
        RecursionError,
    ):
        return empty
    for i, (x, y) in enumerate(GRID):
        try:
            empty[i] = float(f(x, y))
        except (ArithmeticError, ValueError, TypeError, OverflowError):
            pass
    return empty


@lru_cache(1)
def cases():
    rng = np.random.default_rng(26121581)
    shifts = np.random.default_rng(26121582)
    ys = np.stack([values(e) for _, e in RULES])
    assert np.isfinite(ys).all() and len(np.unique(ys, axis=0)) == 36
    tasks = []
    for k, (group, expr) in enumerate(RULES):
        y = ys[k]
        for panel in range(2):
            while True:
                tr = rng.choice(81, 8, replace=False)
                if np.ptp(y[tr]) > 0 and ((ys[:, tr] == y[tr]).all(1)).sum() == 1:
                    break
            tasks.append(
                dict(
                    idx=len(tasks),
                    rule=k,
                    group=group,
                    expr=expr,
                    panel=panel,
                    tr=tr.tolist(),
                    shift=int(shifts.integers(1, 8)),
                )
            )
    return tasks


def shown(task):
    return "\n".join(
        f"{GRID[j][0]},{GRID[j][1]}:{int(values(task['expr'])[j])}" for j in task["tr"]
    )


def first(text):
    return text.split("\n")[0].split("\r")[0].strip()


def info(task, expression):
    tr = task["tr"]
    y = values(task["expr"])[tr]
    pred = values(expression)[tr]
    ok = np.isfinite(pred).all()
    residual = y - pred if ok else y
    score = float(residual @ residual)
    G = np.clip(np.rint(residual), -99, 99).astype(int)
    T = np.clip(y, -99, 99).astype(int)
    return (
        expression if ok else "invalid (use 0)",
        format(score, ".6g"),
        {"G": G, "P": np.roll(G, task["shift"]), "T": T},
    )


def prompt(task, slot, draft=None):
    prefix = (
        "<|im_start|>system\nInfer a simple formula. Write Python.<|im_end|>\n<|im_start|>user\nFit all rows x,y:f(x,y) exactly.\n"
        + shown(task)
        + "\n"
    )
    if slot[0] not in "FD":
        name, score, v = info(task, draft)
        prefix += f"Improve draft: {name}\nSquared error sum: {score}\n"
        if slot[0] in v:
            label = "Targets" if slot[0] == "T" else "Target minus draft"
            prefix += label + " by row: " + ",".join(map(str, v[slot[0]])) + "\n"
    return (
        prefix + "One expression only.",
        "<|im_end|>\n<|im_start|>assistant\n"
        + chr(96) * 3
        + "python\ndef f(x, y):\n    return",
    )


def seed(model, i, slot):
    return 26121600 + list(MODELS).index(model) * 10000 + i * 100 + SLOTS.index(slot)


if __name__ == "__main__":
    (OUT / "tasks.json").write_text(json.dumps(cases(), indent=1) + "\n")
    print(len(cases()), "panels")
