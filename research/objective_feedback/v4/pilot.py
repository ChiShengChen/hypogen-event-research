"""Six development problems separate from the 36 target functions."""

import generate
from generate import *
from tasks import values, GRID, OUT


def run_dev(folder, key):
    generate.INP = 200  # development budget before the protocol lock
    tasks = []
    rng = np.random.default_rng(402031)
    for i, (expr, h) in enumerate(
        [
            ("x+y", "x"),
            ("x*y", "y"),
            ("x-y", "x"),
            ("x*x+y*y", "x*x"),
            ("max(x,y)", "y"),
            ("abs(x-y)", "x-y"),
        ]
    ):
        tasks.append(
            dict(
                idx=100 + i,
                expr=expr,
                anchor=h,
                tr=rng.choice(81, 8, replace=False).tolist(),
                shift=i + 1,
            )
        )
    eng = Engine(get(folder, key))
    lib.llama_set_n_threads(eng.ctx.ctx, 4, 4)
    try:
        t0 = time.monotonic()
        rows = eng.complete(
            [eng.package(key, t, s, None) for t in tasks for s in ("D", "C", "G")]
        )
        print(key, "time", round(time.monotonic() - t0, 1))
        report = []
        for r in rows:
            t = tasks[r["task"] - 100]
            v = values(r["answer"])
            r["exact"] = bool(np.allclose(values(t["expr"]), v, rtol=0, atol=1e-9))
            report.append((r["task"], r["slot"], r["answer"], r["exact"]))
        print(report)
        (OUT / f"dev_{key}.json").write_text(
            json.dumps(dict(tasks=tasks, rows=rows), separators=(",", ":")) + "\n"
        )
    finally:
        eng.close()


if __name__ == "__main__":
    run_dev(sys.argv[1], sys.argv[2])
