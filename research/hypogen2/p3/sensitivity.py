"""Post hoc input ablation for local drafts. No ratings or actuals are needed."""

import json
from collections import Counter

from research.hypogen2.p3.pairs import HERE, digest, inputs, read, require
from research_app.contrast import Pair
from research_app.contrast_local import propose


def run():
    rows = inputs()
    require(
        digest(rows) == read(HERE / "pair_lock.json")["plans_sha256"], "plans changed"
    )
    same_metric = Counter()
    label_sufficient = Counter()
    unique = set()
    differences = []
    for case_id, row in rows.items():
        unit = row["plan"]["unit"]
        reference = {name: row["plan"][name] for name in Pair.model_fields}
        unique.add(digest(reference))
        label = propose({"question": row["field"], "unit": unit})
        if label == reference:
            label_sufficient[case_id[0]] += 1
        free = propose({"question": row["p2"], "mechanism": row["event"], "unit": unit})
        if free and free["metric"] == reference["metric"]:
            same_metric[case_id[0]] += 1
        else:
            differences.append(
                {
                    "id": case_id,
                    "field": row["field"],
                    "without_label": free["metric"] if free else None,
                    "original_test": row["p2"],
                }
            )
    return {
        "n": len(rows),
        "distinct_pairs": len(unique),
        "same_pair_from_label_and_unit_only": dict(label_sufficient),
        "same_metric_from_test_and_event_without_label": dict(same_metric),
        "differences": differences,
    }


if __name__ == "__main__":
    report = run()
    require(report == read(HERE / "sensitivity.json"), "ablation changed")
    print(json.dumps(report, ensure_ascii=False, indent=2))
