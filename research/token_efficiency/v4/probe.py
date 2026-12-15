"""Run only the new union packets, keeping V3 label positions."""
import sys
from pathlib import Path

from research.token_efficiency.v3 import probe


def unions():
    by_case = {}
    for case, labels, _ in original():
        by_case.setdefault(case, set()).update(labels)
    for case, labels in by_case.items():
        yield case, tuple(sorted(labels)), list(probe.STANCE_LABELS)


original = probe.panels
if __name__ == "__main__":
    probe.panels = unions
    for model in probe.MODELS:
        probe.run(Path(sys.argv[1]), model, Path(__file__).with_name(model + ".jsonl"))
