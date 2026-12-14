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
        "Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF",
        "f86cb2c1fa58255f8052cc32aeede1b7482d4361",
        "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        "cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046",
    ),
    "llama": (
        "bartowski/Llama-3.2-1B-Instruct-GGUF",
        "067b946cf014b7c697f3654f621d577a3e3afd1c",
        "Llama-3.2-1B-Instruct-Q4_K_M.gguf",
        "6f85a640a97cf2bf5b8e764087b1e83da0fdb51d7c9fab7d0fece9385611df83",
    ),
}
# Each last entry names an involution that reverses the correction.
PAIRS = [
    ("3*x", "y", "Y"),
    ("3*y", "x", "X"),
    ("x+1", "2*y", "Y"),
    ("y+2", "x", "X"),
    ("x-2", "y", "Y"),
    ("2*x", "2*y", "Y"),
    ("x*y", "2*x", "X"),
    ("x*y", "2*y", "Y"),
    ("x-2*y", "x*y", "X"),
    ("x*y", "x-y", "S"),
    ("x*x", "2*y", "Y"),
    ("y*y", "2*x", "X"),
    ("x+y", "abs(x)-abs(y)", "S"),
    ("x*y", "x*x-y*y", "S"),
    ("x-y", "x*abs(y)", "X"),
    ("abs(x+y)", "x-y", "S"),
    ("x+y", "y*abs(x)", "Y"),
    ("x*x+y*y", "x*y", "X"),
]
INP, GEN = 152, 24
SLOTS = ["F", "C", "G", "P", "R"]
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


def targets():
    return [f"({h}){sign}({w})" for h, w, _ in PAIRS for sign in "+-"]


def reflect(j, axis):
    x, y = GRID[j]
    return INNER.index(dict(X=(-x, y), Y=(x, -y), S=(y, x))[axis])


@lru_cache(1)
def cases():
    rng = np.random.default_rng(412150)
    labels = targets()
    ys = np.stack([values(e) for e in labels])
    assert len(np.unique(ys, axis=0)) == 36 and np.isfinite(ys).all()
    tasks = []
    for k, (h, w, axis) in enumerate(PAIRS):
        # Four 2-cycles. Vary the magnitude of discrepancies and both coordinates.
        cycles = [(j, reflect(j, axis)) for j in range(81) if j < reflect(j, axis)]
        for _ in range(10000):
            tr = np.array(
                [cycles[i] for i in rng.choice(len(cycles), 4, replace=False)]
            ).ravel()
            r = values(w)[tr]
            xx, yy = np.array(INNER)[tr].T
            if min(len(set(xx)), len(set(yy))) < 3 or len(set(abs(r))) < 3:
                continue
            if (r == 0).sum() > 2 or (abs(r) > 99).any():
                continue
            if any(
                np.ptp(ys[i, tr]) == 0 or ((ys[:, tr] == ys[i, tr]).all(1)).sum() != 1
                for i in (2 * k, 2 * k + 1)
            ):
                continue
            break
        else:
            raise RuntimeError(k)
        rng.shuffle(tr)
        for i in (2 * k, 2 * k + 1):
            tasks.append(
                dict(
                    idx=i,
                    pair=k,
                    group=["affine", "quadratic", "composite"][k // 6],
                    expr=labels[i],
                    anchor=h,
                    tr=tr.tolist(),
                    shift=int(rng.integers(1, 8)),
                )
            )
    return tasks


def shown(t):
    return "\n".join(
        f"{GRID[j][0]},{GRID[j][1]}:{int(values(t['expr'])[j])}" for j in t["tr"]
    )


def feedback(t, s, draft):
    expr = t["anchor"]
    y = values(t["expr"])[t["tr"]]
    pred = values(expr)[t["tr"]]
    if not np.isfinite(pred).all():
        expr = "0"
        pred = np.zeros_like(y)
    residual = y - pred
    score = format(float(residual @ residual), ".6g")
    vec = np.clip(np.rint(residual), -99, 99).astype(int)
    if s == "P":
        vec = -vec
    return expr, score, vec.tolist() if s.upper() != "C" else None


def prompt(t, s, draft=None, model="qwen"):
    system = "Infer a simple formula. Write Python."
    user = "Fit all rows x,y:f(x,y) exactly.\n" + shown(t) + "\n"
    if s == "R":
        _, _, vec = feedback(t, "G", None)
        user = (
            "Fit all rows x,y:f(x,y) exactly.\n"
            + "\n".join(f"{GRID[j][0]},{GRID[j][1]}:{v}" for j, v in zip(t["tr"], vec))
            + "\n"
        )
    elif s not in ("D", "F"):
        name, score, v = feedback(t, s, draft)
        user += f"Improve draft: {name}\nSquared error sum: {score}\n"
        if v is not None:
            user += "Target minus draft by row: " + ",".join(map(str, v)) + "\n"
    user += "One expression only."
    cont = chr(96) * 3 + "python\ndef f(x, y):\n    return"
    if model == "llama":
        return (
            "<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n"
            + system
            + "<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n"
            + user,
            "<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n" + cont,
        )
    return (
        "<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n" + user,
        "<|im_end|>\n<|im_start|>assistant\n" + cont,
    )


def seed(model, i, s):
    # Match the random stream within task for all five interventions.
    return 4121600 + list(MODELS).index(model) * 10000 + i * 10 + int(s != "D")


if __name__ == "__main__":
    (OUT / "tasks.json").write_text(json.dumps(cases(), indent=1) + "\n")
    print(len(cases()), "rules")
