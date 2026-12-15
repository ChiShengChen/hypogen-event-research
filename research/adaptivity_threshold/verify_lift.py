"""Independent signed-grid proof verifier. Only the Python standard library."""

from collections import Counter
from functools import lru_cache
import lzma
from pathlib import Path
from struct import Struct

ROW = Struct("6b")


def verify(path=Path("results/k42.xz"), K=42, depth=7):
    raw = lzma.decompress(path.read_bytes())
    expected = ROW.size * (12 ** (depth - 1) - 1) // 11
    if len(raw) != expected:
        raise ValueError("wrong proof length")
    feature = [{} for _ in range(6)]
    labels = [0, 0, 0]
    n = 0
    for x in range(-K, K + 1):
        for y in range(-K, K + 1):
            for r in (-1, 0, 1):
                z = r - x - y
                mag = abs(x), abs(y), abs(z)
                if max(mag) > K or mag.count(max(mag)) > 1:
                    continue
                bit = 1 << n
                n += 1
                labels[mag.index(max(mag))] |= bit
                for f, v in zip(feature, mag + (x, y, z)):
                    f[v] = f.get(v, 0) | bit
    full = (1 << n) - 1
    cuts = []
    for f in feature:
        lo = min(f)
        pref = [0]
        for v in range(lo, max(f) + 1):
            pref.append(pref[-1] | f.get(v, 0))
        cuts.append((lo, pref))

    # Only a speed optimization. Repeated terminals must match exactly.
    @lru_cache(maxsize=24000)
    def terminal(mask):
        active = [m & mask for m in labels if m & mask]
        if len(active) == 3:
            return
        if len(active) < 2:
            raise ValueError("terminal with at most one class")
        a, b = active
        for _, pred in cuts:
            # First prefix including elements of both labels. If the
            # previous prefix has a whole class, this feature separates.
            left, right = 0, len(pred) - 1
            while right - left > 1:
                m = (left + right) // 2
                if pred[m] & a and pred[m] & b:
                    right = m
                else:
                    left = m
            if pred[left] & mask in active:
                raise ValueError("one separating cut remains")

    stats = Counter()
    offset = 0

    def walk(mask, d):
        nonlocal offset
        stats[d] += 1
        if d == 1:
            terminal(mask)
            return
        vs = ROW.unpack_from(raw, offset)
        offset += ROW.size
        for v, (lo, pref) in zip(vs, cuts):
            j = v - lo
            if not 0 <= j < len(pref) - 1:
                raise ValueError("pivot outside grid")
            walk(mask & (full ^ pref[j]), d - 1)
            walk(mask & pref[j + 1], d - 1)

    walk(full, depth)
    if offset != len(raw):
        raise ValueError("unused bytes")
    terminal.cache_clear()
    return n, dict(sorted(stats.items()))


if __name__ == "__main__":
    print("Verified grid size and nodes by depth", verify())
