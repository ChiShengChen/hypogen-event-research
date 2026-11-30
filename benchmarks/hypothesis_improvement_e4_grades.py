"""Bind the published E1 model ballots to frozen candidate content for E4 scoring."""

from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from benchmarks import hypothesis_improvement_e1_report as report
from benchmarks import hypothesis_improvement_review as review
from benchmarks.v9_equal import digest


def bind_cards(cards, pools):
    inventory = report.review_inventory(pools)
    by_task = {digest(row["task"]): row for row in inventory.values()}
    if len(by_task) != len(inventory) or {digest(row["task"]) for row in cards.values()} != by_task.keys():
        raise ValueError("匿名卡片的研究任務與封存候選不符")
    mapping = {}
    for alias, visible in cards.items():
        task = by_task[digest(visible["task"])]
        mapping[alias] = {}
        for kind, _, _, _ in review.SHEETS:
            shown = {code: digest(content) for code, content in visible[kind].items()}
            if set(shown.values()) != task[kind].keys() or len(shown) != len(task[kind]):
                raise ValueError(f"{alias} 的匿名卡內容與封存不符")
            mapping[alias][kind] = {code: task[kind][fingerprint]["records"] for code, fingerprint in shown.items()}
    return mapping


def read_ballots(archive, mapping):
    ballots = {}
    with TemporaryDirectory(prefix="hypogen-e4-grades-") as folder:
        for kind, stem, columns, checks in review.SHEETS:
            expected = {(alias, code) for alias, row in mapping.items() for code in row[kind]}
            sides = []
            for role in ("a", "b"):
                name = f"{stem}-{role}.csv"
                file = Path(folder) / name
                file.write_bytes(archive.read(f"original-ab/{name}"))
                assessed = review.read_sheet(file, expected, columns, checks)
                if assessed.keys() != expected:
                    raise ValueError(f"{name} 缺封存盲評判定")
                sides.append(assessed)
            if any(sides[0][item]["reviewer_id"] == sides[1][item]["reviewer_id"] for item in expected):
                raise ValueError("兩輪模型評分的審核者代號相同")
            ballots[kind] = sides
    return ballots


def candidate_labels(mapping, sides, disputed):
    left, right = sides
    keys = set()
    labels, families = {}, {}
    for key, a in left.items():
        b = right[key]
        differing = {field for field in review.CANDIDATE_CHECKS if a[field] != b[field]}
        rulings = disputed.get(key, {})
        if differing != rulings.keys() or any(type(mark) is not int or mark not in (0, 1) for mark in rulings.values()):
            raise ValueError(f"原分歧與裁定欄位不符 {key}")
        if differing:
            keys.add(key)
        merged = a | {field: str(mark) for field, mark in rulings.items()}
        valid = all(merged[field] == "1" for field in review.ASSESSMENT) and (
            merged["unsupported_attribution"] == merged["major_error"] == "0"
        )
        labels[key] = {"valid": valid, "principal": valid and merged["target_path"] == "1",
                       "unsupported_attribution": merged["unsupported_attribution"] == "1",
                       "major_error": merged["major_error"] == "1", "family": None}
        if valid:
            pair = tuple(" ".join(side["mechanism_family"].casefold().split()) for side in (a, b))
            families.setdefault(key[0], {})[key] = pair
    if keys != disputed.keys():
        raise ValueError("裁定引用了未知卡片")

    # Compare how each reviewer grouped candidates within a case, regardless of the group names chosen.
    for group in families.values():
        if all(all(pair) for pair in group.values()) and all(
            (a[0] == b[0]) == (a[1] == b[1]) for a, b in combinations(group.values(), 2)
        ):
            for key, pair in group.items():
                labels[key]["family"] = pair[0]
    return {record["candidate_id"]: labels[key] for key in labels for record in mapping[key[0]]["candidates"][key[1]]}


def load(manifest, pools, cards_path, review_path):
    with ZipFile(cards_path) as archive:
        cards = json.loads(archive.read("cards.json"))
    mapping = bind_cards(cards, pools)
    with ZipFile(review_path) as archive:
        metadata = json.loads(archive.read("e1-adjudicated-results.json"))
        if (metadata["seal_id"] != manifest["seal_id"] or metadata["blind_packet_sha256"] != digest(cards)
                or metadata["review_mode"] != "simulated_experts_subagents_adjudicated"):
            raise ValueError("盲裁資料與 E1 封存或匿名卡不符")
        rulings = json.loads(archive.read("adjudication.json"))["candidates"]
        disputed = {(item["case"], item["code"]): item["decisions"] for item in rulings}
        if len(disputed) != len(rulings) or sum(map(len, disputed.values())) != metadata["adjudicated_fields"]:
            raise ValueError("盲裁欄位不完整")
        ballots = read_ballots(archive, mapping)
    candidates = candidate_labels(mapping, ballots["candidates"], disputed)
    left, right = ballots["gaps"]
    gaps = {record["trial_id"]: row["gap_correct"] == "1" for (alias, code), row in left.items()
            if row["gap_correct"] == right[alias, code]["gap_correct"] for record in mapping[alias]["gaps"][code]}
    return candidates, gaps, {"source": metadata["review_mode"], "blind_packet_sha256": digest(cards),
                              "adjudication_sha256": digest(rulings), "candidate_labels": len(candidates),
                              "agreement_gap_labels": len(gaps), "families": "within-case reviewer partition agreement"}
