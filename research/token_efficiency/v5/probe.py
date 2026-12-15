"""Probe previously unmeasured panels one paragraph beyond stance selection."""
import sys
from pathlib import Path
from unittest.mock import patch

from research.token_efficiency.v3 import probe
from research.token_efficiency.v4.probe import unions


def additions():
    prior = list(probe.panels())
    known = {(case, ids) for case, ids, _ in prior + list(unions())}
    sizes = {case: len(rows) for case, rows in probe.documents()}
    groups = {}
    for case, ids, sides in prior:
        for i in sorted(set(range(sizes[case])) - set(ids)):
            key = case, tuple(sorted((*ids, i)))
            if key not in known and len(key[1]) < sizes[case]:
                groups.setdefault(key, set()).update(sides)
    return [(case, ids, sorted(sides)) for (case, ids), sides in groups.items()]


if __name__ == "__main__":
    panels = additions()
    print(panels, flush=True)
    with patch.object(probe, "panels", return_value=panels):
        for model in probe.MODELS:
            probe.run(Path(sys.argv[1]), model, Path(__file__).with_name(model + ".jsonl"))
