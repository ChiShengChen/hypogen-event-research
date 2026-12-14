"""Optional prefix-sharing sentinel. Requires both original GGUF files."""

import json, sys
import numpy as np
from generate import Engine, lib
from receipts import replay
from tasks import OUT, MODELS
from fetch import get


def run(folder):
    all_data = replay()
    out = {}
    for key in MODELS:
        eng = Engine(get(folder, key))
        lib.llama_set_n_threads(eng.ctx.ctx, 4, 4)
        try:
            a = all_data[key, 0, "G1"]["input"]
            b = all_data[key, 0, "T1"]["input"]
            c = b.copy()
            split = next(j for j in range(len(a)) if a[j] != b[j])
            # Preserve the prefix tree and batch dimensions. Change only the sibling.
            c[split + 1 : split + 6] = eng.tok("7") * 5
            assert len(c) == len(a) and c != b
            x = eng.prefill([a, b])
            y = eng.prefill([a, c])
            main = float(np.max(abs(x[0] - y[0])))
            other = float(np.max(abs(x[1] - y[1])))
            out[key] = dict(
                unchanged_row_max_abs=main,
                changed_row_max_abs=other,
                common_prefix=split,
            )
            assert main < 1e-4 and other > 1e-3
        finally:
            eng.close()
    (OUT / "isolation.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    run(sys.argv[1])
