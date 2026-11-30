"""Diagnose archived linkage results and prepare anonymous analyst review."""

import csv
from collections import Counter
from hashlib import sha256
from hmac import new as hmac_digest
from math import ceil
from os.path import relpath
from pathlib import Path
import secrets
from statistics import median

from benchmarks.earnings_execution import atomic
from benchmarks.hypothesis_pilot import read
from benchmarks.v9_equal import digest
from benchmarks.v9_equal_review import USAGE, write_csv, write_text


ROOT = Path(__file__).resolve().parents[1]
STAGES = ("raw", "admitted", "selected")
QUALITY = ("evidence", "mechanism", "financial_effect", "falsifier")
TASK_FIELDS = ("target", "event_text", "as_of", "horizon", "research_goal", "evidence")
CANDIDATE_FIELDS = {
    "scope": "範圍", "linked_stance": "方向", "origin_business": "起點業務",
    "origin_evidence_ids": "起點引文", "affected_company": "受影響公司",
    "affected_business": "受影響業務", "affected_evidence_ids": "終點引文",
    "mechanism": "傳導", "baseline": "比較基準", "condition": "必要條件",
    "financial_effect": "財務影響", "alternative_explanation": "替代解釋",
    "metric": "公開指標", "observation_period": "觀察期間", "public_source": "查證來源",
    "deadline": "覆核期限", "prediction": "可查證預測", "invalidation": "反證",
}
ASSESSMENT = ("fact_grounded", "mechanism", "financial_endpoint", "public_test")
CANDIDATE_CHECKS = (*ASSESSMENT, "target_path", "unsupported_attribution", "major_error")
GAP_CHECKS = ("gap_correct",)
CANDIDATE_SHEET = ("case", "code", "reviewer_id", *CANDIDATE_CHECKS, "mechanism_family", "seconds", "reason")
GAP_SHEET = ("case", "code", "reviewer_id", *GAP_CHECKS, "seconds", "reason")
SHEETS = (("candidates", "candidate", CANDIDATE_SHEET, CANDIDATE_CHECKS),
          ("gaps", "gap", GAP_SHEET, GAP_CHECKS))
FINDINGS = {
    "execution_failure": "執行未完成",
    "archive_missing": "封存階段缺件",
    "mechanical_rejection": "機械規則擋下的候選",
    "admitted_not_selected": "已入池的候選未呈現",
    "legacy_valid_nonprincipal": "四項皆通過但未命中舊主要路徑",
    "legacy_evidence_flag": "舊評審指出前提或引文問題",
    "legacy_mechanism_flag": "舊評審指出傳導問題",
    "legacy_financial_scope_flag": "舊評審指出財務終點問題",
    "legacy_public_test_flag": "舊評審指出查證或反證問題",
    "legacy_gap_flag": "舊評審指出缺件交代不足",
}


def add_case(cases, event_id, context):
    visible = {name: context[name] for name in TASK_FIELDS if name in context}
    case_key = (event_id, digest(visible))
    return cases.setdefault(case_key, {"task": visible, "candidates": {}, "gaps": {}})


def add_card(cards, display, occurrence):
    card = cards.setdefault(digest(display), {"display": display, "records": []})
    card["records"].append(occurrence)


def add_candidate(cards, candidate, source):
    content = candidate["content"]
    identity = candidate["content_sha256"]
    if identity != digest(content):
        raise ValueError(f"候選內容雜湊不一致 {candidate['candidate_id']}")
    display = {name: content[name] for name in CANDIDATE_FIELDS if name in content}
    add_card(cards, display, source | {"candidate_id": candidate["candidate_id"], "content_sha256": identity})


def archive_cards(rows):
    cases = {}
    for row in rows:
        task = add_case(cases, row["event_id"], row["context"])
        source = {name: row[name] for name in ("archive", "case_id", "method")}
        source["receipt"] = row.get("provenance", {}).get("receipt")
        known, available = {}, {}
        for stage in STAGES:
            items = row[f"{stage}_candidates"]
            known[stage] = None if items is None else {item["candidate_id"] for item in items}
            for candidate in items or []:
                cid = candidate["candidate_id"]
                previous = available.setdefault(cid, candidate)
                if previous["content_sha256"] != candidate["content_sha256"]:
                    raise ValueError(f"候選識別碼的內容不一致 {cid}")
        for cid, candidate in available.items():
            stages = {stage: cid in ids if ids is not None else None for stage, ids in known.items()}
            add_candidate(task["candidates"], candidate, source | stages)
        if row["selected_candidates"] is not None:
            gap = row.get("selected_gap")
            add_card(task["gaps"], gap, source | {"gap_sha256": digest(gap)})
    return cases


def pool_cards(pools):
    cases = {}
    for case_id, entry in sorted(pools.items()):
        pool = entry["pool"]
        if pool is not None:
            task = add_case(cases, case_id, entry["context"])
            for candidate in pool["candidates"]:
                add_candidate(task["candidates"], candidate, {})
    return cases


def coded(salt, *parts):
    return hmac_digest(bytes.fromhex(salt), digest(parts).encode(), sha256).hexdigest()[:12].upper()


def package_data(cases, salt):
    public, private = {}, {}
    for case_key, entry in cases.items():
        case_code = "R-" + coded(salt, "case", case_key)
        if case_code in public:
            raise ValueError("匿名案例編號衝突")
        public[case_code] = {"task": entry["task"]}
        private[case_code] = {"event_id": case_key[0], "task_sha256": case_key[1]}
        for kind, prefix in (("candidates", "H"), ("gaps", "G")):
            code_items = {prefix + "-" + coded(salt, case_key, kind, identity): item
                          for identity, item in entry[kind].items()}
            if len(code_items) != len(entry[kind]):
                raise ValueError("匿名覆核編號衝突")
            public[case_code][kind] = {code: item["display"] for code, item in sorted(code_items.items())}
            private[case_code][kind] = {code: item["records"] for code, item in sorted(code_items.items())}
    return dict(sorted(public.items())), dict(sorted(private.items()))


def plain(value):
    if isinstance(value, list):
        value = "、".join(str(item) for item in value)
    return " ".join(str(value).split()).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def review_lines(cases, name):
    lines = [f"# {name} 匿名人工覆核卡片", "", "請依同目錄的覆核準則評分。", ""]
    for case, entry in cases.items():
        task = entry["task"]
        lines.extend((f"## {case}", "", f"研究標的　{plain(task['target'])}", "",
                      f"研究題目　{plain(task.get('research_goal') or task['event_text'])}", ""))
        if task.get("research_goal") and task["research_goal"] != task["event_text"]:
            lines.extend((f"事件　{plain(task['event_text'])}", ""))
        lines.extend((f"截止時點　{plain(task['as_of'])}　研究期間　{plain(task['horizon'])}", "",
                      "### 可見證據", ""))
        for row in task["evidence"]:
            dated = " · ".join(str(row[key]) for key in ("text_format", "published_at", "availability_basis") if row.get(key))
            lines.extend((f"- **{plain(row['id'])}**　{plain(row.get('quote', row.get('text', '')))}",
                          f"  - {plain(dated)}　{plain(row.get('source', ''))}"))
        lines.append("")
        for code, content in entry["candidates"].items():
            lines.extend((f"### {code}", ""))
            lines.extend(f"- {label}　{plain(content[field])}" for field, label in CANDIDATE_FIELDS.items() if field in content)
            lines.append("")
        if entry["gaps"]:
            lines.extend(("### 缺件說明", ""))
            lines.extend(f"- **{code}**　{plain(value) if value else '未提供缺件說明'}" for code, value in entry["gaps"].items())
            lines.append("")
    return lines


def export_packet(out, name, cases):
    folder = out / ("blind-review" if name == "E0" else "e1-blind-review")
    folder.mkdir(parents=True, exist_ok=True)
    key_path = out / ("review-key.restricted.json" if name == "E0" else "e1-review-key.restricted.json")
    existing = read(key_path)
    inventory = digest([{"case_key": key, **cases[key]} for key in sorted(cases)])
    if existing and existing["inventory_sha256"] != inventory:
        raise ValueError(f"{name} 匿名覆核清冊已變動。請用新輸出目錄保留原表單與答案。")
    salt = existing["salt"] if existing else secrets.token_hex(32)
    cards, mapping = package_data(cases, salt)
    atomic(key_path, {"salt": salt, "inventory_sha256": inventory, "cases": mapping})
    key_path.chmod(0o600)
    atomic(folder / "cards.json", cards)
    write_text(folder / "cards.md", review_lines(cards, name))
    write_text(folder / "README.md", [
        f"# {name} 匿名人工覆核", "",
        "兩位研究員各自領取 [卡片](cards.md) 和一組表單。先獨立判定，再處理分歧。", "",
        "- fact_grounded　已披露事實有可定位來源，必要假設與未知條件以條件式表達。",
        "- mechanism　從事件、行動者、營運變數到受影響業務的傳導清楚。",
        "- financial_endpoint　財務變數、實體、期間及方向相符，未知規模可保留。",
        "- public_test　公開觀察能分辨主要解釋與替代解釋，未披露代表仍待查。",
        "- target_path　回答題目指定標的及財務終點。候選也可有用且屬補充路徑。",
        "- unsupported_attribution　將未支持的歸因寫成事實。major_error　足以改變結論的錯誤。",
        "- mechanism_family　可用候選填同案一致的機制名稱。共用來源仍可有不同機制。",
        "- gap_correct　點出真正缺件，並保留待證的歸因。", "",
        "判定填 1 或 0，不能判定時留空並在 reason 記原因。請填 reviewer_id 和理由，seconds 可記錄覆核秒數。", "",
        "[A 候選](candidate-a.csv) · [A 缺件](gap-a.csv) · [B 候選](candidate-b.csv) · [B 缺件](gap-b.csv)",
    ])
    for copy in ("a", "b"):
        for kind, filename, fields, _ in SHEETS:
            form = folder / f"{filename}-{copy}.csv"
            if not form.exists():
                write_csv(form, fields, ({"case": case, "code": code} for case, card in cards.items() for code in card[kind]))
    return {"cases": len(cards), "candidates": sum(len(card["candidates"]) for card in cards.values()),
            "gaps": sum(len(card["gaps"]) for card in cards.values()), "packet": str(folder)}


def export_review(out, rows, *, pools=None):
    result = {"e0": export_packet(out, "E0", archive_cards(rows))}
    if pools is not None and any(entry["pool"] is not None for entry in pools.values()):
        result["e1"] = export_packet(out, "E1", pool_cards(pools))
    return result


def read_sheet(path, vocabulary, fields, checks):
    if not path.is_file():
        return {}
    reviews, seen = {}, set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f"{path.name} 欄位不符")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path.name} 有列欄位不符")
            row = {name: value.strip() for name, value in row.items()}
            key = row["case"], row["code"]
            if key not in vocabulary or key in seen:
                raise ValueError(f"{path.name} 有未知或重複的覆核編號 {key}")
            seen.add(key)
            if any(row[field] not in {"", "0", "1"} for field in checks):
                raise ValueError(f"{path.name} 的判定欄須為 0、1 或空白 {key}")
            if row["seconds"] and not row["seconds"].isdecimal():
                raise ValueError(f"{path.name} 的覆核秒數須為非負整數 {key}")
            if not row["reviewer_id"] or not row["reason"] or any(not row[field] for field in checks):
                continue
            if (checks == CANDIDATE_CHECKS and all(row[field] == "1" for field in ASSESSMENT)
                    and row["unsupported_attribution"] == row["major_error"] == "0" and not row["mechanism_family"]):
                raise ValueError(f"{path.name} 的可用候選須填機制家族 {key}")
            reviews[key] = row
    return reviews


def human_review(folder):
    cards = read(folder / "cards.json") or {}
    stats, rated = {}, {}
    for kind, filename, fields, checks in SHEETS:
        vocabulary = {(case, code) for case, card in cards.items() for code in card[kind]}
        a, b = (read_sheet(folder / f"{filename}-{copy}.csv", vocabulary, fields, checks) for copy in ("a", "b"))
        paired = sorted(a.keys() & b.keys())
        if any(a[key]["reviewer_id"] == b[key]["reviewer_id"] for key in paired):
            raise ValueError("兩份獨立覆核的研究員代號須不同")
        disagreements = [
            {"case": key[0], "code": key[1], "fields": [field for field in checks if a[key][field] != b[key][field]]}
            for key in paired if any(a[key][field] != b[key][field] for field in checks)
        ]
        times = [int(row["seconds"]) for sheet in (a, b) for row in sheet.values() if row["seconds"]]
        stats[kind] = {"cards": len(vocabulary), "reviewer_a": len(a), "reviewer_b": len(b), "paired": len(paired),
                       "disagreements": disagreements, "time_observed": len(times),
                       "median_review_seconds": median(times) if times else None}
        rated[kind] = a.keys() | b.keys()
    return stats, rated


def human_candidate_coverage(key_path, rated):
    if not rated:
        return {}
    mapping = read(key_path)["cases"]
    coverage = {}
    for case_id, code in rated:
        for source in mapping[case_id]["candidates"][code]:
            key = (source["archive"], source["case_id"], source["method"])
            coverage.setdefault(key, set()).add(source["candidate_id"])
    return coverage


def legacy_valid(grade):
    return not grade.get("major_error") and all(grade.get(field) is True for field in QUALITY)


def oracle(items, ratings):
    if items is None:
        return "unknown"
    assessed = [ratings.get(item["candidate_id"]) for item in items]
    if any(grade is not None and legacy_valid(grade) and grade.get("target_path") is True for grade in assessed):
        return "yes"
    return "unknown" if any(grade is None for grade in assessed) else "no"


def row_diagnosis(row, human_coverage):
    ratings = {entry["candidate_id"]: entry for entry in row["legacy_reviews"]}
    stages = {name: row[f"{name}_candidates"] for name in STAGES}
    selected = stages["selected"]
    selected_ids = {item["candidate_id"] for item in selected or []}
    findings = {}
    if row["status"] not in {"completed", "queued", "unplanned", "missing"}:
        findings["execution_failure"] = [row.get("failure_reason") or row["status"]]
    missing = [name for name, items in stages.items() if items is None and
               (name != "admitted" or row["admission_policy"] != "bypass")]
    rejected = [f"{item['candidate_id']} · {', '.join(item['rejection_reasons'])}"
                for item in stages["raw"] or [] if item["rejection_reasons"]]
    omitted = [item["candidate_id"] for item in stages["admitted"] or []
               if selected is not None and item["candidate_id"] not in selected_ids]
    for tag, values in (("archive_missing", missing), ("mechanical_rejection", rejected),
                        ("admitted_not_selected", omitted)):
        if values:
            findings[tag] = values
    quality_flags = dict(zip(QUALITY, ("legacy_evidence_flag", "legacy_mechanism_flag", "legacy_financial_scope_flag",
                                        "legacy_public_test_flag")))
    for cid, grade in ratings.items():
        detail = f"{cid}　{grade.get('note', '')}"
        if legacy_valid(grade) and grade.get("target_path") is False:
            findings.setdefault("legacy_valid_nonprincipal", []).append(detail)
        for dimension, label in quality_flags.items():
            if grade.get(dimension) is False:
                findings.setdefault(label, []).append(detail)
    if row.get("legacy_gap_ok") is False:
        findings["legacy_gap_flag"] = [row.get("legacy_note") or "封存缺件判定為 false"]
    return {
        **{name: row.get(name) for name in ("archive", "case_id", "event_id", "issuer", "legacy_split", "method",
                                            "status", "admission_policy", "legacy_exact", "legacy_major_error",
                                            "legacy_gap_ok", "elapsed_seconds", "usage", "failure_reason")},
        "positive": row["gold"]["positive"],
        "stage_counts": {name: len(items) if items is not None else None for name, items in stages.items()},
        "reviewed": len(ratings), "human_reviewed": len(human_coverage),
        "legacy_valid_selected": sum(item["candidate_id"] in ratings and legacy_valid(ratings[item["candidate_id"]])
                                     for item in selected or []),
        "oracle": {name: oracle(items, ratings) for name, items in stages.items()},
        "provenance": row.get("provenance", {}), "findings": findings,
    }


def group_metrics(rows):
    positives = [row for row in rows if row["positive"]]
    negatives = [row for row in rows if not row["positive"]]
    admitted_hits = [row for row in positives if row["oracle"]["admitted"] == "yes"]
    elapsed = sorted(row["elapsed_seconds"] for row in rows if row["elapsed_seconds"] is not None)
    usage = [row["usage"] for row in rows if row["usage"]]
    measured = {name: [item[name] for item in usage if item.get(name) is not None] for name in USAGE}
    return {
        "assigned": len(rows), "completed": sum(row["status"] == "completed" for row in rows),
        "positives": len(positives), "negatives": len(negatives),
        "legacy_exact_positive": sum(row["legacy_exact"] is True for row in positives),
        "legacy_positive_with_valid_selected": sum(row["legacy_valid_selected"] > 0 for row in positives),
        "legacy_exact_negative": sum(row["legacy_exact"] is True for row in negatives),
        "legacy_major_error_cases": sum(row["legacy_major_error"] is True for row in rows),
        "stage_oracle_positive": {stage: dict(Counter(row["oracle"][stage] for row in positives)) for stage in STAGES},
        "seen_admitted_oracle_hits": len(admitted_hits),
        "seen_admitted_oracle_selection_loss": sum(row["oracle"]["selected"] == "no" for row in admitted_hits),
        "admitted_oracle_selection_unknown": sum(row["oracle"]["selected"] == "unknown" for row in admitted_hits),
        "failure_reasons": dict(Counter(row["failure_reason"] or row["status"] for row in rows if row["status"] != "completed")),
        "observed_seconds_n": len(elapsed), "elapsed_p50_seconds": median(elapsed) if elapsed else None,
        "elapsed_p95_seconds": elapsed[ceil(len(elapsed) * .95) - 1] if elapsed else None,
        "observed_usage_n": len(usage),
        "usage": {name: {"observed": len(values), "total": sum(values) if values else None}
                  for name, values in measured.items()},
    }


def lineage_csv(out, records):
    rows = []
    columns = ("archive", "case_id", "event_id", "issuer", "legacy_split", "method", "status", "positive",
               "admission_policy", "legacy_exact", "legacy_major_error", "legacy_gap_ok")
    for item in records:
        row = {key: item[key] for key in columns}
        row.update(item["stage_counts"])
        row.update({f"{stage}_principal_proxy": value for stage, value in item["oracle"].items()})
        row.update(legacy_reviewed=item["reviewed"], human_reviewed=item["human_reviewed"],
                   receipt=item["provenance"].get("receipt"), judge_receipt=item["provenance"].get("judge_receipt"),
                   reused=item["provenance"].get("reused"), finding_tags=";".join(item["findings"]),
                   elapsed_seconds=item["elapsed_seconds"], **{name: (item["usage"] or {}).get(name) for name in USAGE})
        rows.append(row)
    if rows:
        write_csv(out / "e0-lineage.csv", tuple(rows[0]), rows)


def show_oracle(counts, planned):
    return f"{counts.get('yes', 0)}/{planned}（{counts.get('unknown', 0)} 未知）"


def examples(out, records):
    lines = ["## 逐層診斷例子", ""]
    for label, title in FINDINGS.items():
        relevant = [row for row in records if label in row["findings"]]
        unique = {}
        for row in relevant:
            unique.setdefault(row["event_id"], row)
        lines.extend((f"### {title}", "", f"{len(relevant)} 筆事件 × 方法紀錄，涵蓋 {len(unique)} 個事件。", ""))
        for row in list(unique.values())[:3]:
            counts = "／".join("缺" if n is None else str(n) for n in row["stage_counts"].values())
            detail = plain(row["findings"][label][0])
            source = row["provenance"].get("receipt")
            source_link = f" [原始紀錄]({relpath(ROOT / source, out)})" if source else ""
            lines.append(f"- **{row['issuer']} · {row['archive']}/{row['case_id']} · {row['method']}**　"
                         f"原始／放行／呈現 {counts}，{detail}{source_link}")
        if relevant:
            lines.append("")
    return lines


def selection_lines(selection):
    if selection is None:
        return []
    counts = Counter((method, result["status"]) for case in selection["cases"].values()
                     for method, result in case["methods"].items())
    return ["## 固定候選池離線執行情況", "",
            f"共 {len(selection['cases'])} 個案例。各方法使用凍結池，離線輸出保留預定與已完成狀態。", "",
            "| 方法 | 狀態 | 案例 |", "| --- | --- | ---: |",
            *(f"| {method} | {status} | {n} |" for (method, status), n in sorted(counts.items())), ""]


def report(out, rows, manifest, *, selection=None):
    out.mkdir(parents=True, exist_ok=True)
    human, rated = human_review(out / "blind-review")
    human_coverage = human_candidate_coverage(out / "review-key.restricted.json", rated["candidates"])
    e1_folder = out / "e1-blind-review"
    e1_human = human_review(e1_folder)[0] if (e1_folder / "cards.json").is_file() else None
    records = [row_diagnosis(row, human_coverage.get((row["archive"], row["case_id"], row["method"]), ())) for row in rows]
    groups = {}
    for row in records:
        groups.setdefault((row["archive"], row["legacy_split"], row["method"]), []).append(row)
    aggregates = [{"archive": archive, "legacy_split": split, "method": method, **group_metrics(group)}
                  for (archive, split, method), group in sorted(groups.items())]
    comparable = [row for row in records if all(row["stage_counts"][stage] is not None for stage in STAGES)]
    transitions = {
        "complete_lineages": len(comparable),
        **{stage: sum(row["stage_counts"][stage] for row in comparable) for stage in STAGES},
        "admission_rejections": sum(len(row["findings"].get("mechanical_rejection", [])) for row in comparable),
        "admitted_omissions": sum(len(row["findings"].get("admitted_not_selected", [])) for row in comparable),
    }
    result = {"experiment_id": manifest.get("experiment_id"), "git_sha": manifest.get("git_sha"),
              "artifact_sha256": manifest.get("artifacts", {}), "planned_calls": manifest.get("planned_calls"),
              "event_families": len({row["event_id"] for row in rows}), "event_method_records": len(rows),
              "distinct_generation_receipts": len({row["provenance"]["receipt"] for row in rows
                                                  if row["provenance"].get("receipt")}),
              "reused_generation_records": sum(bool(row["provenance"].get("reused")) for row in rows),
              "schema_version": 1, "stages": aggregates, "transitions": transitions,
              "human_review": human, "e1_human_review": e1_human,
              "row_diagnostics": records, "new_e0_model_calls": 0}
    atomic(out / "e0-summary.json", result)
    lineage_csv(out, records)
    lines = [
        "# E0 封存候選失分診斷", "",
        f"重建 {result['event_families']} 個事件、{len(rows)} 筆事件 × 方法紀錄，使用 0 次新模型呼叫。"
        f"共有 {result['distinct_generation_receipts']} 筆不同生成收據和 {result['reused_generation_records']} 筆回歸沿用。"
        "舊先導、保留和回歸標籤在表內僅作來源說明，全部用於本輪開發。", "",
        f"實際 checkout　{manifest.get('git_sha') or '未記錄'}", "",
        f"{len(comparable)} 份原稿可對齊三個候選階段。原始 {transitions['raw']} 條，"
        f"驗證後 {transitions['admitted']} 條，呈現 {transitions['selected']} 條。"
        f"觀察到 {transitions['admission_rejections']} 條機械拒絕及 {transitions['admitted_omissions']} 條入池後未呈現。", "",
        "[逐案四層與用量](e0-lineage.csv) · [診斷 JSON](e0-summary.json)", "",
        "## 舊模型評語可支持的階段指標", "",
        "舊評審評的是當時呈現的候選。某階段有至少一條通過四項品質條件、無重大錯誤且命中指定路徑，"
        "才算已知命中。缺少候選階段或仍有未評候選且無已知命中時，該階段列未知。"
        "另列舊評審的正式正負例結果，以及正例中有任一條通過四項品質的案例數。", "",
        "| 封存／來源分組 | 方法 | 完成／分派 | 原始命中 | 驗證後命中 | 入選命中 | 正例有可用候選 | 舊正例成功 | 舊負例成功 | 重大錯誤 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in aggregates:
        stages = [show_oracle(row["stage_oracle_positive"][stage], row["positives"]) for stage in STAGES]
        lines.append(f"| {row['archive']}／{row['legacy_split']} | {row['method']} | {row['completed']}/{row['assigned']} | "
                     f"{' | '.join(stages)} | {row['legacy_positive_with_valid_selected']}/{row['positives']} | "
                     f"{row['legacy_exact_positive']}/{row['positives']} | {row['legacy_exact_negative']}/{row['negatives']} | "
                     f"{row['legacy_major_error_cases']} |")
    lines.extend(("", "純模型對照直接展示候選，驗證階段列未知。"
                  "逐案 CSV 和 JSON 保留已觀測的詞元、延遲與來源。延遲 P95 採最近秩，費用帳單未收錄。", "",
                  "## 人工盲評", ""))
    if (out / "blind-review" / "cards.md").is_file():
        lines.append("由兩位研究員分別判讀 [匿名覆核卡片與表單](blind-review/README.md)。")
    lines.extend((
        f"候選 A／B 完成 {human['candidates']['reviewer_a']}／{human['candidates']['reviewer_b']}，"
        f"雙評 {human['candidates']['paired']}，判定分歧 {len(human['candidates']['disagreements'])}。"
        f"缺件說明雙評 {human['gaps']['paired']}。", "",
        "人工覆核可進一步區分可用補充路徑、財務終點偏離、參考路徑過窄和有效候選遭拒。"
        "原文與摘要的可用差異需逐案比對。", "",
    ))
    v11 = next((row for row in aggregates if (row["archive"], row["legacy_split"], row["method"]) ==
                ("linkage-rank", "holdout", "ranked")), None)
    if v11:
        lines.extend((
            "## 下一筆評測預算", "",
            f"V11 舊保留集有 {v11['legacy_positive_with_valid_selected']}/{v11['positives']} 個正例含四項品質皆通過的候選，"
            f"舊正例成功為 {v11['legacy_exact_positive']}/{v11['positives']}。"
            "先用相同候選做盲評，確認有效候選能否回答研究標的的財務問題，再執行固定池選擇比較。"
            "目前重建的產品原稿均直接呈現驗證後的候選，因此本批沒有觀察到可歸因於機械拒絕或選擇漏放的流失。",
            "",
        ))
    lines.extend(examples(out, records))
    lines.extend(selection_lines(selection))
    write_text(out / "e0-report.md", lines)
    return result
