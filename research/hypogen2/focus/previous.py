"""Post hoc audit of archived adaptive votes. No generation or changes to scoring."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "adaptive" / "results.json"

# One retrospective reading of fit=0 reasons, allowing multiple issues per case.
# Definitions and limits in PREVIOUS.md. No label is used by selection or grading.
ISSUES = {
    "分母或單位換算": (
        "02a 02b 03b 10b 11b 13a 14a 14b 18a 20b 22a 22b 23a 25a 26b "
        "27a 27b 29a 30a 30b 33a 35a 44a 44b 46a 46b 47a 47b"
    ),
    "母體或納入條件": (
        "11a 15a 15b 16b 20a 21a 22a 22b 23a 23b 24a 24b 26b 28b 32a 32b 44a 47a 47b"
    ),
    "時點或觀察窗": "02b 03b 06a 09a 09b 12b 13a 13b 17b 19a 20a 20b 24b 26b 31a 32a 45b",
    "對照或配對條件": "03b 08b 09a 09b 11a 12b 13a 23a 28b 32b 45b",
    "測量對象或計算方式": "01b 02a 03b 05b 13a 15b 16b 18b 19a 19b 21b 28b 30b 33a 34a 35a 44b",
}


CHECKS = {
    "分母或單位換算": "分母與加總範圍",
    "母體或納入條件": "適用母體",
    "時點或觀察窗": "影響期間",
    "對照或配對條件": "反事實基準",
}


def observations(cases, method):
    rows = {}
    for key, case in cases.items():
        arm = case["methods"][method]
        if arm is None:
            continue
        # Candidate numbers are assigned in retention order. A lone retry is C1.
        candidate = f"C{case['kept'].index(arm) + 1}"
        votes = case["votes"][arm]
        fit = sum(v["fit"] for v in votes.values())
        test = sum(v["test"] for v in votes.values())
        assert set(votes) == {"u", "v"}
        assert case["pass"][method] == (fit == test == 2)
        rows[key] = {
            "arm": arm,
            "gaps": case["structural_gaps"][candidate],
            "fit": fit,
            "test": test,
        }
    return rows


def summarize(rows):
    return {
        "n": len(rows),
        "both_fit": sum(r["fit"] == 2 for r in rows),
        "split_fit": sum(r["fit"] == 1 for r in rows),
        "neither_fit": sum(r["fit"] == 0 for r in rows),
        "both_test": sum(r["test"] == 2 for r in rows),
        "both_fit_and_test": sum(r["fit"] == r["test"] == 2 for r in rows),
    }


def by_checks(rows):
    return {
        name: summarize([r for r in rows.values() if bool(r["gaps"]) == has_gap])
        for name, has_gap in [("six_pass", False), ("with_gap", True)]
    }


def audit():
    cases = json.loads(SOURCE.read_text(encoding="utf-8"))["cases"]
    selected = observations(cases, "adaptive")
    direct = observations(cases, "direct")
    assert set(cases) == {f"{i:02}{side}" for i in range(1, 51) for side in "ab"}
    assert cases.keys() - selected.keys() == {"29b"}
    failed = {k for k, r in selected.items() if r["fit"] < 2}
    groups = {tag: ids.split() for tag, ids in ISSUES.items()}
    assert all(len(ids) == len(set(ids)) for ids in groups.values())
    assert set().union(*groups.values()) == failed and len(failed) == 56
    for key in sorted(failed):
        row = selected[key]
        row["issues"] = [tag for tag, ids in groups.items() if key in ids]
        row["votes"] = cases[key]["votes"][row["arm"]]
    paired = {"six_only": [], "gap_only": [], "both": [], "neither": []}
    for i in range(1, 51):
        pair = [selected.get(f"{i:02}{side}") for side in "ab"]
        if None in pair:
            continue
        full, gap = sorted(pair, key=lambda r: bool(r["gaps"]))
        if full["gaps"] or not gap["gaps"]:
            continue
        result = ("neither", "six_only", "gap_only", "both")[
            int(full["fit"] == 2) + 2 * int(gap["fit"] == 2)
        ]
        paired[result].append(f"{i:02}")
    return {
        "source": "../adaptive/results.json",
        "unselected": sorted(cases.keys() - selected.keys()),
        "selected": by_checks(selected),
        "valid_direct": by_checks(direct),
        "selected_pairs_one_six_pass": paired,
        "fit_rejected": summarize([selected[k] for k in failed]),
        "split_fit_ids": sorted(k for k in failed if selected[k]["fit"] == 1),
        "issue_counts": {
            tag: summarize([selected[k] for k in ids])
            | {"six_pass": sum(not selected[k]["gaps"] for k in ids)}
            for tag, ids in groups.items()
        },
        "corresponding_gap_ids": {
            check: [k for k in groups[tag] if check in selected[k]["gaps"]]
            for tag, check in CHECKS.items()
        },
        "multiple_issues": sum(len(selected[k]["issues"]) > 1 for k in failed),
        "cases": selected,
    }


if __name__ == "__main__":
    result = audit()
    HERE.joinpath("previous.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {k: v for k, v in result.items() if k != "cases"}, ensure_ascii=False
        )
    )
