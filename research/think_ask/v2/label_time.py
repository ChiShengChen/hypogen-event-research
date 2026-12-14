"""Optional one-run CPU training label and feature timing, excluding disk writes."""

import time
import numpy as np
from study import SPLITS, generate, scan, features, joint, backup, read

dims, count, prices, noise = SPLITS[0]
start = time.process_time()
rows = []
for n in dims:
    for i in range(count):
        x, A, z = generate(0, n, i)
        for y in z:
            s = x[(abs(x @ A.T - y) <= 3).all(1)]
            for e, r in noise:
                o = scan(s, e)
                j = joint(o, e, r)
                for c in prices:
                    f = features(*o[:2], c, e, r)
                    v = backup(*o[:2], j, c)
                    rows.append([*f.values(), *v, max(v[3] - v[2], 0)])
elapsed = time.process_time() - start
a, k = read("train")
assert np.allclose(rows, a[:, 4:], rtol=0, atol=1e-12)
print("rows,process_seconds")
print(len(rows), elapsed, sep=",")
