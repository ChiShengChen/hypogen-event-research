"""Import E2b model ballots separately from the original analyst forms."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from pydantic import ValidationError

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as common
from benchmarks import hypothesis_improvement_e2 as e2
from benchmarks import hypothesis_improvement_e2_eval as evaluation
from benchmarks import hypothesis_improvement_e2_report as report
from benchmarks import hypothesis_improvement_review as review
from benchmarks.v9_equal import digest, journal


def validate_ballot(response, cards):
    ballot = evaluation.Judgments.model_validate(response).model_dump()
    issues = []
    for kind, _, _, checks in review.SHEETS:
        expected = {(case, code) for case, row in cards.items() for code in row[kind]}
        observed = {(row["case"], row["code"]) for row in ballot[kind]}
        if expected != observed or len(ballot[kind]) != len(expected):
            raise ValueError(f"{kind} 覆核編號缺漏、重複或未知")
        for row in ballot[kind]:
            visible = {source["id"] for source in cards[row["case"]]["task"]["evidence"]}
            unknown = set(row["evidence_ids"]) - visible
            if unknown:
                issues.append({"case": row["case"], "code": row["code"], "unknown_evidence": sorted(unknown)})
                row.update(dict.fromkeys(checks))
            elif (kind == "candidates" and all(row[key] for key in review.ASSESSMENT)
                  and not (row["unsupported_attribution"] or row["major_error"]) and not row["mechanism_family"]):
                issues.append({"case": row["case"], "code": row["code"], "reason": "缺可用候選的機制家族"})
                row.update(dict.fromkeys(checks))
    return ballot, issues


def save_ballot(root, role, ballot):
    for kind, stem, fields, checks in review.SHEETS:
        with (root / f"{stem}-{role.lower()}.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fields)
            writer.writeheader()
            for row in sorted(ballot[kind], key=lambda item: (item["case"], item["code"])):
                result = {name: row[name] for name in ("case", "code", "reason")}
                if kind == "candidates":
                    result["mechanism_family"] = row["mechanism_family"]
                result.update({name: "" if row[name] is None else int(row[name]) for name in checks})
                writer.writerow(result | {"reviewer_id": f"model-{role}", "seconds": ""})


def single_reviewer(mapping, folder, role):
    candidates, gaps = {}, {}
    for kind, filename, fields, checks in review.SHEETS:
        vocabulary = {(case, code) for case, row in mapping.items() for code in row[kind]}
        for (case, code), row in review.read_sheet(folder / f"{filename}-{role.lower()}.csv", vocabulary, fields, checks).items():
            for source in mapping[case][kind][code]:
                if kind == "gaps":
                    gaps[source["trial_id"]] = row["gap_correct"] == "1"
                    continue
                valid = all(row[key] == "1" for key in review.ASSESSMENT) and (
                    row["unsupported_attribution"] == row["major_error"] == "0"
                )
                candidates[source["candidate_id"]] = {
                    "valid": valid, "principal": valid and row["target_path"] == "1",
                    "unsupported_attribution": row["unsupported_attribution"] == "1", "major_error": row["major_error"] == "1",
                    "family": " ".join(row["mechanism_family"].casefold().split()) or None,
                }
    return candidates, gaps


def scores(cases, candidates, gaps):
    return {ident: {arm: report.quality(trial, candidates, gaps) for arm, trial in entry["trials"].items()}
            for ident, entry in cases.items()}


def comparison(cases, quality):
    paired = {}
    for ident, record in cases.items():
        if not record["positive"] or any(trial["status"] != "completed" for trial in record["trials"].values()):
            continue
        g0, g1 = (quality[ident][name]["principal_hit_at_3"] for name in ("G0", "G1"))
        paired[ident] = "pending" if None in (g0, g1) else ("same" if g0 == g1 else ("G1_only" if g1 else "G0_only"))
    return paired


def render(root, cases, ratings, stats, ballots, model):
    lines = ["# E2b 匿名模型評分", "",
             f"兩輪使用 `{model}`，A 與 B 分別依正序與反序讀取同一套匿名卡。評分時只看封存證據與共通欄位。"
             "表中的一致分數採用兩輪均有判定且二元欄位相同的卡片。人工覆核另存。", "",
             "[逐卡理由](review-notes.md) · [逐案分數](scores.json) · [執行帳本](execution.json)", "",
             f"雙輪可配對的候選評分為 {stats['candidates']['paired']}/{stats['candidates']['cards']} 張，"
             f"缺件評分為 {stats['gaps']['paired']}/{stats['gaps']['cards']} 張。"
             f"候選分歧 {len(stats['candidates']['disagreements'])} 張，缺件分歧 {len(stats['gaps']['disagreements'])} 張。", "",
             "| 評分 | G0 正例命中 | G1 正例命中 | G0 負例成功 | G1 負例成功 | G0 單獨命中 | G1 單獨命中 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key, values in ratings.items():
        figures = []
        for positive, metric in ((True, "principal_hit_at_3"), (False, "negative_success")):
            for arm in ("G0", "G1"):
                figures.append(common.fraction([values[ident][arm][metric] for ident in cases
                                                if cases[ident]["positive"] == positive]))
        tally = Counter(comparison(cases, values).values())
        lines.append("| " + " | ".join([key, *figures, str(tally["G0_only"]), str(tally["G1_only"])]) + " |")
    lines.extend(("", "## 逐案命中", "",
                  "| 案例 | A G0／G1 | B G0／G1 | 一致 G0／G1 |", "| --- | --- | --- | --- |"))
    for ident, row in cases.items():
        metric = "principal_hit_at_3" if row["positive"] else "negative_success"
        symbols = {True: "是", False: "否", None: "待判"}
        values = ["／".join(symbols[role[ident][arm][metric]] for arm in ("G0", "G1")) for role in ratings.values()]
        lines.append("| " + " | ".join([row["issuer"], *values]) + " |")
    for kind, title in (("candidates", "候選評分分歧"), ("gaps", "缺件評分分歧")):
        disputed = stats[kind]["disagreements"]
        if disputed:
            lines.extend(("", f"## {title}", ""))
            for item in disputed:
                values = []
                for role in evaluation.ROLES:
                    row = next(row for row in ballots[role][kind]
                               if (row["case"], row["code"]) == (item["case"], item["code"]))
                    marks = "、".join(f"`{field}` {int(row[field])}" for field in item["fields"])
                    values.append(f"{role} {marks}")
                lines.append(f"- {item['case']} · {item['code']}　{'，'.join(values)}")
    lines.extend(("", "三個正例與一個負例是開發案例。兩輪使用同一評分模型。"))
    review.write_text(root / "report.md", lines)
    notes = ["# E2b 模型盲評逐卡理由", "", "以下保留模型的原始理由與封存引文編號。", ""]
    for role, packet in ballots.items():
        notes.extend((f"## 評分 {role}", ""))
        for kind, _, _, checks in review.SHEETS:
            for row in packet[kind]:
                fields = "、".join(f"`{key}` {int(row[key]) if row[key] is not None else '留待核對'}" for key in checks)
                notes.extend((f"### {row['case']} · {row['code']}", "", fields, "", row["reason"], "",
                              "引文　" + "、".join(row["evidence_ids"]), ""))
    review.write_text(root / "review-notes.md", notes)


def generate(root):
    e2b = e1.read(root / "e2b-results.json")
    packet_root = root / "review-package"
    cards = e1.read(packet_root / "e1-blind-review" / "cards.json")
    mapping = e1.read(packet_root / "e1-review-key.restricted.json")["cases"]
    out = root / "model-review"
    manifest = e1.read(out / "manifest.json")
    requests = e1.read(out / "requests.json")
    execution = e1.read(out / "execution.json")
    if (manifest["cards_sha256"] != digest(cards) or manifest["requests_sha256"] != digest(requests)
            or manifest["generation_execution_sha256"] != e2b["execution_sha256"]
            or execution["manifest_sha256"] != digest(manifest)):
        raise ValueError("E2b 模型覆核封存與帳本不一致")
    journal.atomic(out / "cards.json", cards)
    ballots, issues = {}, {}
    for role in evaluation.ROLES:
        path = out / "attempts" / "exports" / f"E2b-review-{role}.json"
        if not path.is_file():
            issues[role] = ["未派發"]
            continue
        receipt = e1.read(path)
        if receipt["role"] != role or receipt["request_sha256"] != requests[role]["request_sha256"]:
            raise ValueError(f"E2b {role} 模型覆核收據不符")
        if receipt["status"] != "completed":
            issues[role] = [receipt.get("reason") or receipt["status"]]
            continue
        try:
            ballots[role], issues[role] = validate_ballot(receipt["response"], cards)
        except (ValidationError, ValueError) as exc:
            issues[role] = [str(exc)]
            continue
        save_ballot(out, role, ballots[role])
    stats, _ = review.human_review(out)
    cases = e2b["cases"]
    ratings = {role: scores(cases, *single_reviewer(mapping, out, role)) for role in evaluation.ROLES}
    ratings["一致"] = scores(cases, *common.consensus_by_trial(packet_root, out))
    results = {"source": "model_only", "judge": manifest["judge"], "coverage": stats, "issues": issues, "scores": ratings,
               "paired": {name: comparison(cases, quality) for name, quality in ratings.items()}}
    journal.atomic(out / "scores.json", results)
    render(out, cases, ratings, stats, ballots, manifest["judge"])
    with ZipFile(out / "e2b-model-review.zip", "w", compression=ZIP_DEFLATED) as archive:
        for name in ("report.md", "review-notes.md", "scores.json", "execution.json",
                     "candidate-a.csv", "candidate-b.csv", "gap-a.csv", "gap-b.csv"):
            if (out / name).is_file():
                archive.write(out / name, name)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=e2.OUT)
    args = parser.parse_args()
    with journal.exclusive(args.out):
        generate(args.out)


if __name__ == "__main__":
    main()
