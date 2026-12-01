"""Replay a three-card shortlist across the published fields of each frozen E6 first draft."""

import argparse
from datetime import datetime
from itertools import combinations
from pathlib import Path

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e4 as formula
from benchmarks import hypothesis_improvement_e5 as e5
from benchmarks import hypothesis_improvement_e5_report as paired
from benchmarks import hypothesis_improvement_e6 as e6
from benchmarks import hypothesis_improvement_e6_main as first_draft
from benchmarks import hypothesis_improvement_review as review
from benchmarks.hypothesis_improvement_selection import MAX_SELECTED
from benchmarks.v9_equal import digest, journal, make_request


OUT = Path("output/hypothesis-improvement-e7")
FIELD_ORDER = ("linkage", "main", "scenario")
LABELS = {
    "linkage_only": "Hypogen 跨業務欄",
    "expanded_order": "Hypogen 跨欄固定順位",
    "expanded_overlap": "Hypogen 跨欄重疊排序",
    "astra_order": "純 Astra 跨欄固定順位",
}
COMPARISONS = (("expanded_order", "linkage_only"), ("expanded_overlap", "expanded_order"),
               ("expanded_order", "astra_order"), ("expanded_overlap", "astra_order"))


def citation_scope(task):
    cutoff = datetime.fromisoformat(task["as_of"])
    visible = {row["id"]: row["document_id"] for row in task["evidence"]
               if row["kind"] == "disclosure" and not row["synthetic"]
               and max(datetime.fromisoformat(row[key]) for key in ("published_at", "obtained_at")) <= cutoff}
    claims = {row["id"]: row for row in task["claims"]}
    return visible, claims


def resolve_citations(cited, visible, claims):
    resolved, missing = set(), set()
    for ident in cited:
        claim = claims.get(ident)
        source = claim.get("evidence_id") if claim else ident
        if source in visible:
            resolved.add(source)
        elif not (claim and claim["kind"] == "assumption" and source is None):
            missing.add(ident)
    return sorted(resolved), sorted(missing)


def hypothesis_cards(inventory, codes, method, visible, claims):
    ranked, notes, rejected = [], [], []
    for field in (*FIELD_ORDER, "note"):
        for fingerprint, card in inventory.items():
            if not any(row["method"] == method and row["kind"] == field for row in card["records"]):
                continue
            code = codes[fingerprint]
            if field == "note":
                notes.append(code)
                continue
            refs, missing = resolve_citations(card["display"]["citations"], visible, claims)
            if missing or not refs:
                rejected.append({"id": code, "field": field, "unresolved_citations": missing,
                                 "has_visible_citation": bool(refs)})
            elif not any(candidate["id"] == code for candidate in ranked):
                ranked.append({"id": code, "field": field, "citations": refs, "condition": card["display"]["condition"]})
    return ranked, sorted(set(notes)), rejected


def select_overlap(rows):
    refs = [set(row["citations"]) for row in rows]
    conditions = [formula.bigrams(row["condition"]) for row in rows]
    similarities = {(i, j): max(formula.jaccard(refs[i], refs[j]), formula.jaccard(conditions[i], conditions[j]))
                    for i, j in combinations(range(len(rows)), 2)}
    best = (0.0, 0, ())
    for size in range(1, min(MAX_SELECTED, len(rows)) + 1):
        for subset in combinations(range(len(rows)), size):
            penalty = sum(similarities[pair] for pair in combinations(subset, 2))
            utility = sum(1 / (i + 1) for i in subset) - formula.LAMBDA * penalty
            best = max(best, (round(utility, 12), size, tuple(-i for i in subset)))
    return [rows[-i]["id"] for i in best[2]]


def withdrawal_losses(chosen, visible):
    # Removing a span loses every selected card that declares that span as a citation.
    paragraphs, documents = {}, {}
    for row in chosen:
        for citation in row["citations"]:
            paragraphs[citation] = paragraphs.get(citation, 0) + 1
        for document in {visible[ref] for ref in row["citations"]}:
            documents[document] = documents.get(document, 0) + 1
    return {"paragraphs": dict(sorted(paragraphs.items())), "documents": dict(sorted(documents.items())),
            "worst_paragraph": max(paragraphs.values(), default=0), "worst_document": max(documents.values(), default=0)}


def select_cases(inventory, cards, mapping):
    result = {}
    for alias, record in mapping.items():
        ident = record["event_id"]
        deck = inventory[ident, record["task_sha256"]]
        codes = {digest(data): code for code, data in cards[alias]["candidates"].items()}
        visible, claims = citation_scope(deck["task"])
        hypogen, gaps, rejects = hypothesis_cards(deck["candidates"], codes, "hypogen", visible, claims)
        astra, astra_gaps, astra_rejects = hypothesis_cards(deck["candidates"], codes, "astra", visible, claims)
        arms = {
            "linkage_only": [row["id"] for row in hypogen if row["field"] == "linkage"][:MAX_SELECTED],
            "expanded_order": [row["id"] for row in hypogen[:MAX_SELECTED]],
            "expanded_overlap": select_overlap(hypogen),
            "astra_order": [row["id"] for row in astra[:MAX_SELECTED]],
        }
        methods = {}
        for method, ids in arms.items():
            pool, notes = (astra, astra_gaps) if method == "astra_order" else (hypogen, gaps)
            chosen = [row for row in pool if row["id"] in ids]
            methods[method] = {"selected_ids": ids, "note_ids": notes, "citation_withdrawal": withdrawal_losses(chosen, visible)}
        result[ident] = {"alias": alias, "issuer": deck["task"]["target"], "methods": methods,
                         "eligible": {"hypogen": hypogen, "astra": astra},
                         "rejected": {"hypogen": rejects, "astra": astra_rejects}}
    return result


def read_reviews(root, cards, policy):
    reviews, batches = {}, {}
    aliases = sorted(cards)
    for start in range(0, len(aliases), first_draft.BATCH_SIZE):
        group = aliases[start:start + first_draft.BATCH_SIZE]
        payload = [{"case": ident, "task": cards[ident]["task"],
                    "cards": [{"code": code, "hypothesis": value} for code, value in cards[ident]["candidates"].items()]}
                   for ident in group]
        label = f"E6-main-{start // first_draft.BATCH_SIZE + 1:02d}"
        body = make_request(first_draft.Assessment, first_draft.RUBRIC, {"cases": payload})
        request_sha = digest(body)
        batches[label] = {"cases": group, "request": body | {"request_sha256": request_sha}}
        receipt = e1.read(journal.receipt(root / "attempts", label, "review"))
        if receipt["status"] != "completed" or receipt["request_sha256"] != request_sha:
            raise ValueError(f"{label} 的匿名覆核收據不符")
        marked = first_draft.Assessment.model_validate(receipt["response"]).model_dump()["cards"]
        expected = {(alias, code) for alias in group for code in cards[alias]["candidates"]}
        if {(row["case"], row["code"]) for row in marked} != expected or len(marked) != len(expected):
            raise ValueError(f"{label} 的匿名覆核缺卡或重複")
        for row in marked:
            alias = row["case"]
            visible = {span["id"] for span in cards[alias]["task"]["evidence"]}
            if set(row["evidence_ids"]) - visible:
                raise ValueError(f"{label} 的裁定引用封存外證據")
            reviews[alias, row["code"]] = row
    if digest(batches) != policy["requests_sha256"] or len(batches) != policy["planned_calls"]:
        raise ValueError("覆核請求與 E6 封存不一致")
    return reviews


def usable(grade):
    return all(grade[field] for field in review.ASSESSMENT) and not (grade["unsupported_attribution"] or grade["major_error"])


def score(selection, cards, reviews):
    outcomes = {}
    for ident, row in selection.items():
        alias = row["alias"]
        positive = cards[alias]["task"]["positive"]
        methods = {}
        for method, delivery in row["methods"].items():
            selected = [reviews[alias, code] for code in delivery["selected_ids"]]
            all_delivered = selected + [reviews[alias, code] for code in delivery["note_ids"]]
            valid = [grade for grade in selected if usable(grade)]
            major = any(grade["major_error"] for grade in all_delivered)
            unsupported = any(grade["unsupported_attribution"] for grade in all_delivered)
            methods[method] = {"principal": any(grade["target_path"] for grade in valid),
                               "negative": not (major or unsupported) and any(grade["gap_correct"] for grade in all_delivered),
                               "major": major, "unsupported_attribution": unsupported, "usable": len(valid),
                               "selected_count": len(selected)}
        oracle = {method: any(usable(reviews[alias, item["id"]]) and reviews[alias, item["id"]]["target_path"]
                              for item in pool) for method, pool in row["eligible"].items()}
        outcomes[ident] = {"issuer": row["issuer"], "positive": positive, "eligible_principal": oracle, "methods": methods}
    return outcomes


def summarize(selection, outcomes):
    positive = [row for row in outcomes.values() if row["positive"]]
    negative = [row for row in outcomes.values() if not row["positive"]]
    totals = {}
    for method in LABELS:
        measures = [row["methods"][method] for row in outcomes.values()]
        totals[method] = {"principal_hits": sum(row["methods"][method]["principal"] for row in positive),
                          "negative_successes": sum(row["methods"][method]["negative"] for row in negative),
                          "major_error_cases": sum(row["major"] for row in measures),
                          "negative_attribution_cases": sum(row["methods"][method]["unsupported_attribution"] for row in negative),
                          "selected": sum(row["selected_count"] for row in measures),
                          "usable": sum(row["usable"] for row in measures),
                          "multiple_cards_lost_with_one_span": sum(
                              row["methods"][method]["citation_withdrawal"]["worst_paragraph"] > 1
                              for row in selection.values())}
    return {
        "positive_cases": len(positive), "negative_cases": len(negative), "methods": totals,
        "eligible_principals": {method: sum(row["eligible_principal"][method] for row in positive) for method in first_draft.METHODS},
        "comparisons": {f"{left}/{right}": {"principal": paired.compare(positive, (left, right), "principal"),
                                          "negative": paired.compare(negative, (left, right), "negative")}
                        for left, right in COMPARISONS},
    }


def render(out, summary, cases):
    lines = ["# E7 跨欄候選恢復與逐段引文介入", "",
             "沿用 E6 兩組首稿與匿名模型覆核。每組至多選三條，附原有缺件說明。新增模型呼叫為零。", "",
             "[逐案選擇與引文介入](selection.json) · [逐案評分與配對差值](e7-results.json)", "",
             "| 方法 | 正例命中 | 負例成功 | 負例錯誤歸因 | 重大錯誤案 | 選入／可用候選 | 單段遮蔽影響多條的案數 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for method, row in summary["methods"].items():
        lines.append(f"| {LABELS[method]} | {row['principal_hits']}/{summary['positive_cases']} | "
                     f"{row['negative_successes']}/{summary['negative_cases']} | {row['negative_attribution_cases']} | "
                     f"{row['major_error_cases']} | {row['selected']}/{row['usable']} | "
                     f"{row['multiple_cards_lost_with_one_span']} |")
    lines.extend(("", "## 同案選擇", "",
                  "全候選池已有主要路徑而交付沒有命中時，可從逐案選擇追查失分。",
                  "○ 表示命中或負例成功，× 表示未達。", "",
                  "| 案例 | 發行人 | 正／負例 | Hypogen 池含主要路徑 | 跨業務欄 | 跨欄固定 | 跨欄重疊 | 純 Astra |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"))
    for ident, row in sorted(cases.items()):
        field = "principal" if row["positive"] else "negative"
        scores = ["○" if row["methods"][method][field] else "×" for method in LABELS]
        principal = ("○" if row["eligible_principal"]["hypogen"] else "×") if row["positive"] else "—"
        lines.append("| " + " | ".join((ident, row["issuer"], "正" if row["positive"] else "負", principal, *scores)) + " |")
    lines.extend(("", "選擇和評分使用同一批已知首稿與 E6 單輪模型評分，屬探索性回放。引文介入量測的是引用完整性。"))
    review.write_text(out / "e7-report.md", lines)


def replay(out, e5_root, e6_root):
    if out.resolve() in (e5_root.resolve(), e6_root.resolve()):
        raise ValueError("E7 使用獨立的重播目錄")
    manifest, data, requests = e6.load(e6_root, e5_root)
    states, _ = e6.read_direct(e6_root, manifest, requests)
    review_root = e6_root / "main-hypotheses"
    policy = e1.read(review_root / "manifest.json")
    inventory = first_draft.inventory(e5_root, data, requests, states)
    cards, mapping = review.package_data(inventory, policy["salt"])
    if (policy["e6_manifest_sha256"] != digest(manifest) or policy["cards_sha256"] != digest(cards)
            or policy["code_sha256"] != e1.file_hash(Path(first_draft.__file__))):
        raise ValueError("E6 首稿匿名卡與封存不符")
    selection = select_cases(inventory, cards, mapping)
    configuration = {"scope": "exploratory_frozen_first_drafts", "e6_review_sha256": digest(policy),
                     "selector_code_sha256": e1.file_hash(Path(__file__)), "maximum_selected": MAX_SELECTED,
                     "overlap_lambda": formula.LAMBDA, "field_priority": list(FIELD_ORDER), "model_calls_started": 0}
    journal.atomic(out / "selection.json", configuration | {"cases": selection})
    # Receipt grades and reference labels enter here, after writing the shortlist.
    votes = read_reviews(review_root, cards, policy)
    marked = score(selection, cards, votes)
    counts = summarize(selection, marked)
    journal.atomic(out / "e7-results.json", configuration | {"graded_cards": len(votes), "summary": counts, "cases": marked})
    render(out, counts, marked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--e5-root", type=Path, default=e5.OUT)
    parser.add_argument("--e6-root", type=Path, default=e6.OUT)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    with journal.exclusive(args.out):
        replay(args.out, args.e5_root, args.e6_root)
    print(f"E7 離線重播完成。新增模型呼叫 0 次。{args.out / 'e7-report.md'}")


if __name__ == "__main__":
    main()
