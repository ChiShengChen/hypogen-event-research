"""Portable review of financial hypotheses, recorded forecasts and observed outcomes."""

from decimal import Decimal
from io import BytesIO
import json
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment

from .earnings_baseline import panel_text
from .forecast_translation import LABELS, view
from .memo_export import finish, text_cells


def workbook(report, forecasts, active_records=(), causal_records=(), historical_records=()):
    book = Workbook()
    cases = book.active
    cases.title = "原始假說"
    estimates = book.create_sheet("財報預估")
    outcomes = book.create_sheet("實績核對")
    evidence = book.create_sheet("來源")

    def append(sheet, values):
        # Keep arbitrary source text literal, including leading '=' and XML control characters.
        text_cells(
            sheet,
            [re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", v) if isinstance(v, str) else v for v in values],
        )

    append(
        cases,
        [
            "編號",
            "狀態",
            "問題",
            "機制",
            "另一解釋",
            "查核",
            "改判條件",
            "公式",
            "缺口",
            "引文",
            "原稿截止",
            "報告版本",
            "原比較基準",
        ],
    )
    append(
        estimates,
        [
            "編號",
            "公司或研究對象",
            "觀察期",
            "口徑",
            "幣別",
            "項目",
            "基準",
            "修正",
            "差額",
            "基準來源",
            "假設",
            "登記編號",
            "範圍",
            "期間",
            "計算方式",
            "分析師模型輸入",
            "EPS 共識下限",
            "EPS 共識上限",
            "EPS 減共識中點",
            "共識提供者",
        ],
    )
    append(
        outcomes,
        [
            "編號",
            "公司",
            "期末",
            "指標",
            "基準下限",
            "基準上限",
            "修正下限",
            "修正上限",
            "實績",
            "判定",
            "核對說明",
            "機制反證",
            "用途",
            "截止",
            "查核資料",
            "登記編號",
            "引用段落",
            "登記時間",
        ],
    )
    append(evidence, ["登記編號", "段落", "來源", "公開時間", "取得時間", "內容", "種類"])

    def comparison(item, metric):
        g = item.get("eps_gap") if metric == "eps" else None
        if not g:
            return [None] * 4
        return [
            Decimal(g["consensus"]["low"]),
            Decimal(g["consensus"]["high"]),
            Decimal(g["vs_mid"]),
            g["consensus"]["provider"],
        ]

    def numbers(item, key, forecast_id=None):
        for metric, row in item.get("rows", {}).items():
            append(
                estimates,
                [
                    item.get("card_id") or item["id"],
                    key.get("issuer", report["target"]),
                    key.get("period_end") or key.get("period_end_label"),
                    key.get("basis", "待核"),
                    key["currency"],
                    LABELS[metric],
                    *[Decimal(row[k]) for k in ("baseline", "revised", "delta")],
                    item.get("baseline_source") or item.get("baseline_method") or item.get("source_excerpt"),
                    item["assumption"],
                    forecast_id,
                    key.get("scope"),
                    key.get("duration"),
                    item["formula"],
                    (
                        json.dumps(item["inputs"]["case"]["model"], ensure_ascii=False)
                        if item.get("inputs", {}).get("case")
                        else None
                    ),
                    *comparison(item, metric),
                ],
            )

    def reverse(item, code, cutoff):
        for group in item.get("reverse_checks", []):
            for c in group["checks"]:
                append(
                    cases,
                    [
                        code,
                        "優先查核" if c["priority"] else "共識反推",
                        c.get("question", c["label"]),
                        group["notice"],
                        c["reason"],
                        c["public_check"],
                        c.get("falsifier"),
                        "目標營業利益 = (EPS × 稀釋股數 − 稅後其他) ÷ (1 − 稅率)",
                        group.get("input_source"),
                        group["source"],
                        cutoff,
                        f"{report['report_id']} / {report['revision']}",
                    ],
                )
        if src := item.get("product_source"):
            append(
                evidence,
                [
                    None,
                    code,
                    src["source"],
                    src["published_at"],
                    src["obtained_at"],
                    json.dumps(src["product"], ensure_ascii=False),
                    "product",
                ],
            )

    data = view(report)
    if record := report.get("v21"):
        from .enrichment import LABELS as supplement_labels
        extra = book.create_sheet("V21 補強")
        append(extra, ["編號", "原稿", "狀態", *supplement_labels.values(), "快照"])
        for item in record["items"]:
            append(extra, [item["card_id"], item["prediction"], item["reason"] or "採用",
                           *[(item["supplement"] or {}).get(k) for k in supplement_labels], record["fingerprint"]])
    for c in data["cards"]:
        append(
            cases,
            [
                c["id"],
                c["origin"] + " / " + c["status"],
                c["question"],
                c["mechanism"],
                c.get("rival"),
                c["public_check"],
                c["falsifier"],
                c["formula"],
                "、".join(c["missing"]),
                "、".join(c["evidence_ids"]),
                report["as_of"],
                f"{report['report_id']} / {report['revision']}",
                c.get("baseline"),
            ],
        )
        numbers(c, c)
    for i, b in enumerate(data.get("baselines", []), 1):
        code = f"B{i}"
        key = b["key"]
        update = b.get("event_update", {})
        reverse(b, code, b["cutoff"])
        if q := b.get("remaining_quarter"):
            src = q["source"]
            append(
                cases,
                [
                    code,
                    "第四季門檻",
                    q["question"],
                    "全年沿用九個月稀釋加權平均股數",
                    None,
                    "年報稀釋 EPS 與分子、加權股數",
                    "假設改變須重算",
                    "全年目標 EPS × 假設股數 − 前三季稀釋分子",
                    "、".join(b["gaps"]),
                    code,
                    b["cutoff"],
                    f"{report['report_id']} / {report['revision']}",
                ],
            )
            append(
                evidence,
                [
                    None,
                    code,
                    src["source"],
                    src["published_at"],
                    src["obtained_at"],
                    json.dumps(src["nine_months"], ensure_ascii=False),
                    "nine_months",
                ],
            )
        if change := b.get("consensus_change"):
            prior = change["previous"]
            append(
                evidence,
                [
                    None,
                    code,
                    prior["source"],
                    prior["published_at"],
                    prior["obtained_at"],
                    panel_text("eps", prior) + "，至本次變動 " + change["delta"],
                    "prior_consensus",
                ],
            )
        if b.get("question"):
            append(
                cases,
                [
                    code,
                    "財報門檻",
                    b["question"],
                    "固定費用、稅率、股數及其他稅後損益",
                    None,
                    "同口徑財報與共識快照",
                    None,
                    "目標營業利益 = (共識 EPS × 稀釋股數 − 稅後其他) ÷ (1 − 稅率)",
                    "、".join(b["gaps"]),
                    code,
                    b["cutoff"],
                    f"{report['report_id']} / {report['revision']}",
                ],
            )
        if direct := b.get("issuer_eps_gap"):
            append(
                estimates,
                [
                    code,
                    key["issuer"],
                    key["period_end"],
                    key["basis"],
                    key["currency"],
                    "稀釋 EPS",
                    Decimal(direct["consensus"]["mid"]),
                    Decimal(direct["guidance"]["mid"]),
                    Decimal(direct["vs_mid"]),
                    "EPS 共識中點",
                    "公司 EPS 指引中點",
                    None,
                    key["scope"],
                    key["duration"],
                    "公司指引中點減共識中點",
                    None,
                    *comparison({"eps_gap": direct}, "eps"),
                ],
            )
        for metric in dict.fromkeys([*b["values"], *update.get("values", {})]):
            old = b["values"].get(metric)
            new = update.get("values", {}).get(metric)
            source = b.get("source") or {}
            note = (
                "貼文敏感度，來源與口徑待核"
                if b.get("unverified") or update.get("source", {}).get("unverified_excerpt")
                else b["timing"]
            )
            append(
                estimates,
                [
                    code,
                    key["issuer"],
                    key["period_end"] or key.get("period_label"),
                    key["basis"] or "待核",
                    key["currency"],
                    LABELS[metric],
                    Decimal(old) if old else None,
                    Decimal(new) if new else None,
                    Decimal(new) - Decimal(old) if new and old else None,
                    source.get("method"),
                    note,
                    None,
                    key["scope"],
                    key["duration"],
                    json.dumps(b["drivers"], ensure_ascii=False),
                    json.dumps(b["inputs"], ensure_ascii=False),
                    *comparison(update if new else b, metric),
                ],
            )
        if b["source"] and b["source"].get("source"):
            h = b["source"]
            append(
                evidence,
                [
                    None,
                    code,
                    h["source"],
                    h["published_at"],
                    h["obtained_at"],
                    json.dumps(h.get("history"), ensure_ascii=False),
                    h["kind"],
                ],
            )
        if excerpt := update.get("source", {}).get("unverified_excerpt") or (b["source"] or {}).get(
            "excerpt"
        ):
            append(evidence, [None, code, "原文", None, None, excerpt, "excerpt"])
        for kind, fields in b["references"].items():
            for metric, ref in fields.items():
                append(
                    evidence,
                    [
                        None,
                        code,
                        ref["source"],
                        ref["published_at"],
                        ref["obtained_at"],
                        f"{ref['provider']} {panel_text(metric,ref)}",
                        kind,
                    ],
                )
    for row in report["evidence"]:
        append(
            evidence,
            [
                None,
                row["id"],
                row["source"],
                row["published_at"],
                row["obtained_at"],
                row["quote"],
                "synthetic" if row["synthetic"] else row["kind"],
            ],
        )
    for f in forecasts:
        if not (t := f.get("translation")):
            continue
        key = f["key"]
        numbers(t, key, f["id"])
        reverse(t, f["id"], report["as_of"])
        resolution = f["resolution"] or {}
        observation = resolution.get("observation", {})
        comparison = resolution.get("comparison", {})
        append(
            outcomes,
            [
                t["card_id"],
                key["issuer"],
                key["period_end"],
                LABELS[key["metric"]],
                *[Decimal(t[k][end]) for k in ("baseline_band", "revised_band") for end in ("low", "high")],
                Decimal(observation["value"]) if observation.get("value") is not None else None,
                comparison.get("verdict", f["status"]) + " / " + f["status"],
                observation.get("note"),
                t["falsifier"],
                f["purpose"],
                f["deadline"],
                f["resolution_source"],
                f["id"],
                "、".join(t["evidence_ids"]),
                f["recorded_at"],
            ],
        )
        for doc in ((t["inputs"]["case"] or {}).get("disclosure"), observation.get("document")):
            if doc:
                for k, quote in doc["paragraphs"].items():
                    append(
                        evidence,
                        [
                            f["id"],
                            doc["id"] + ":" + k,
                            doc["source"],
                            doc["published_at"],
                            doc["obtained_at"],
                            quote,
                            doc["kind"],
                        ],
                    )
    if active_records:
        def number(value):
            return Decimal(value) if value is not None else None

        versions = {entry["forecast"]["version"] for entry in active_records}
        active = book.create_sheet(f"V{min(versions)} 查證" if len(versions) == 1 else "財報查證")
        for version in sorted(versions & {23, 24, 27}):
            steps = book.create_sheet(f"V{version} 步驟")
            append(steps, [
                "標的", "財季", "登記號碼", "順序", "指標", "觀察年變化", "查前 EPS", "查後 EPS",
                "淨改善估計", "每項成本", "比較基準", "目標 EPS", "判斷幅度", "本步判斷", "未採用原因",
                "停止原因", "實績判斷", "年變化核對", "查證方式",
            ])
            for entry in active_records:
                f, actual = entry["forecast"], entry.get("actual", {})
                if f["version"] != version:
                    continue
                for step in f["steps"] or [{}]:
                    value = step.get("value", {})
                    append(steps, [
                        f["issuer"], f["period_end"] or f["quarter"], entry["id"], step.get("number", 0),
                        step.get("label", "未查"), Decimal(value["change"]) if "change" in value else None,
                        Decimal(step.get("before", f["rows"]["eps"]["baseline"])),
                        Decimal(step.get("after", f["rows"]["eps"]["revised"])),
                        Decimal(step["ranking"][0]["net_eps"]) if step else None, Decimal(f["cost_eps"]),
                        "共識中點" if f["target_kind"] == "consensus" else "去年同期模型",
                        Decimal(f["target_eps"]), Decimal(f["band_eps"]), step.get("verdict", f["verdict"]),
                        value.get("failure"), f["stop"] if step.get("number", 0) == f["queries"] else None,
                        actual.get("actual_verdict"), actual.get("driver_directions", {}).get(step.get("driver")),
                        step.get("question"),
                    ])
                    if step.get("driver") != "opex":
                        steps.cell(steps.max_row, 6).number_format = "0.0000%"
            finish(steps, [14, 16, 36, 10, 18, 20, 16, 16, 18, 14, 18, 16, 14, 14, 28, 42, 16, 16, 48])
            steps.auto_filter.ref = steps.dimensions
            for row in steps.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
        for version in sorted(versions & {24, 27}):
            economic = book.create_sheet(f"V{version} 費用與區間")
            append(economic, [
                "標的", "登記號碼", "費用彈性", "費用來源", "其他樣本", "同業樣本", "自身樣本", "EPS 下緣",
                "EPS 上緣", "方向", "暫不判斷原因", "實績在區間", "股數相對基期", "同淨利換用當季股數",
                "EPS 減共識中點", "達標費用", "估值狀態", "說明",
            ])
            prices = book.create_sheet(f"V{version} 估值敏感度")
            append(prices, [
                "標的", "登記號碼", "年度期末", "年度基準 EPS", "年稀釋股數", "情境", "單季 EPS",
                "年度 EPS 差", "修正年度 EPS", "假設本益比", "情境價值", "價值變動", "狀態", "假設依據",
            ])
            for entry in active_records:
                f = entry["forecast"]
                if f["version"] != version:
                    continue
                fit, bounds = f["elasticity"], f["interval"] or {}
                share, val = f.get("share_basis", {}), f["sensitivity"]
                append(economic, [
                    f["issuer"], entry["id"], number(fit["beta"]), fit["expense_source"],
                    *(fit["levels"][tier]["n"] for tier in ("other", "industry", "issuer")),
                    number(bounds.get("low")), number(bounds.get("high")), f["verdict"], f["deferred_reason"],
                    entry.get("actual", {}).get("inside_interval"), number(share.get("ratio")),
                    number(share.get("at_event_shares")), number((f.get("eps_gap") or {}).get("vs_mid")),
                    number(f.get("flip", {}).get("opex")), val["status"], val["notice"],
                ])
                if val["status"] != "conditional":
                    continue
                assumptions = val["inputs"]
                for scenario, item in val["scenarios"].items():
                    for price in item["values"] or [{}]:
                        append(prices, [
                            f["issuer"], entry["id"], assumptions["fiscal_year_end"],
                            number(assumptions["annual_eps"]), number(assumptions["annual_shares"]), scenario,
                            number(item["quarter_eps"]), number(item["annual_change"]), number(item["annual_eps"]),
                            number(price.get("pe")), number(price.get("value")), number(price.get("delta")),
                            item["status"], assumptions["assumption"],
                        ])
            for sheet, widths in [
                (economic, [14, 36, 16, 18, 14, 14, 14, 16, 16, 14, 40, 18, 18, 24, 20, 20, 24, 48]),
                (prices, [14, 36, 16, 18, 22, 14, 16, 18, 18, 16, 18, 18, 22, 46]),
            ]:
                finish(sheet, widths)
                sheet.auto_filter.ref = sheet.dimensions
                for row in sheet.iter_rows(min_row=2):
                    for cell in row:
                        cell.alignment = Alignment(vertical="top", wrap_text=True)
        if 27 in versions:
            routes = book.create_sheet("V27 模型權重")
            append(routes, [
                "標的", "登記號碼", "步驟", "指標", "配對數", "費用彈性權重", "直接延續權重", "歷史幅度權重",
                "彈性 EPS", "延續 EPS", "歷史 EPS", "合併 EPS", "延續機率", "同向樣本數", "幅度倍率",
                "異常訊號", "待查原因", "延續核對", "Brier", "追加查證條件",
                "採信方式", "全額 EPS", "採信比例", "有效歷史配對", "調整上限（美元／股）",
                "原始延續機率", "本步延續機率", "採信依據",
            ])
            for entry in active_records:
                f = entry["forecast"]
                if f["version"] != 27:
                    continue
                for step in f["steps"]:
                    route = step["routing"]
                    if not step["applied"] or not route:
                        continue
                    driver = step["driver"]
                    node = route["nodes"][driver]
                    final = f["routing"]["nodes"][driver]
                    update = step.get("update", {})
                    actual = entry.get("actual", {}).get("continuation", {}).get(driver, {})
                    names = ("elasticity", "carry", "history")
                    append(routes, [
                        f["issuer"], entry["id"], step["number"], step["label"], route["support"],
                        *(number(route["weights"][k]) for k in names),
                        *(number(route["eps"][k]) for k in names), number(step["after"]),
                        number(final.get("probability")), node.get("k"), number(node.get("multiplier")),
                        "、".join(node["flags"]), node["check"],
                        actual.get("continued") if actual.get("eligible") else None, number(actual.get("brier")),
                        "穩健" if f.get("followup") == "stable" else "預期淨改善",
                        f.get("adoption", "full"), number(update.get("full_eps", step["after"])),
                        number(update.get("alpha", "1")), update.get("n"), number(update.get("cap_eps")),
                        number(node.get("static_probability")), number(node.get("probability")), update.get("reason"),
                    ])
            finish(routes, [14, 36, 10, 18, 14, 16, 16, 16, 16, 16, 16, 16, 16, 14, 14, 28, 48, 16, 16, 18, 14, 16, 14, 16, 20, 18, 18, 16])
            routes.auto_filter.ref = routes.dimensions
            for row in routes.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
                    if cell.column in (6, 7, 8, 13, 23, 26, 27):
                        cell.number_format = "0.00%"
        append(active, ["標的", "財季", "用途", "原題", "優先查證", "損益翻轉", "科目", "基準", "試算",
                        "實績", "實績減試算", "來源", "實績來源", "登記號碼", "登記時間"])
        for entry in active_records:
            f, actual = entry["forecast"], entry.get("actual", {})
            for metric, row in f["rows"].items():
                result = actual.get("residuals", {}).get(metric)
                append(active, [
                    f["issuer"], f["period_end"] or f["quarter"], f["purpose"], f.get("original", {}).get("question"),
                    f.get("question") or f["stop"], (f.get("countercheck") or {}).get("question"), LABELS[metric],
                    Decimal(row["baseline"]), Decimal(row["revised"]), Decimal(result["actual"]) if result else None,
                    Decimal(result["vs_revised"]) if result else None, f["sources"]["event"]["source"],
                    actual.get("source", {}).get("source"), entry["id"], entry["recorded_at"],
                ])
        finish(active, [14, 16, 22, 42, 48, 48, 16, 22, 22, 22, 22, 44, 44, 44, 28])
        active.auto_filter.ref = active.dimensions
        for row in active.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if 8 <= cell.column <= 11:
                    cell.number_format = "0.0000%" if row[6].value == "毛利率" else "#,##0.00######"
    for sheet, widths, cols in [
        (cases, [10, 24, 48, 42, 36, 36, 36, 36, 36, 32, 26, 40], ()),
        (
            estimates,
            [10, 28, 18, 15, 10, 15, 22, 22, 22, 40, 48, 30, 22, 12, 50, 62, 20, 20, 20, 30],
            (7, 8, 9, 17, 18, 19),
        ),
        (outcomes, [10, 24, 18, 15, 22, 22, 22, 22, 22, 24, 30, 36, 20, 26, 36, 30, 32, 28], (5, 6, 7, 8, 9)),
        (evidence, [30, 26, 42, 26, 26, 72, 16], ()),
    ]:
        finish(sheet, widths)
        sheet.auto_filter.ref = sheet.dimensions
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if cell.column in cols:
                    cell.number_format = (
                        "0.0000%"
                        if row[5 if sheet is estimates else 3].value == "毛利率"
                        else "#,##0.00######"
                    )
    if causal_records:
        _causal_sheets(book, causal_records, append)
    histories = [r["history"] | {"id": r["id"], "forecast": r["frozen"]} for r in causal_records if r.get("history")]
    if historical_records or histories:
        _history_sheets(book, [*historical_records, *histories], append)
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


def _causal_sheets(book, records, append):
    plans = book.create_sheet("因果假說")
    nodes = book.create_sheet("中間查核")
    events = book.create_sheet("查證紀錄")
    append(plans, ["登記號碼", "原題", "登記時間", "用途", "公司", "季末", "幣別", "準則", "基準來源",
                   "基準 EPS", "原情境 EPS", "原期望 EPS", "更新期望 EPS", "容差", "實績", "原情境命中",
                   "實績當時機制", "目前機制", "最弱前提", "建議查證", "全鏈機率", "原始基準"])
    append(nodes, ["登記號碼", "節點", "必要前提", "角色", "主張", "機制", "指標", "單位", "查法", "反證",
                   "其他解釋", "引文索引", "條件先驗", "可靠度", "可取得率", "查核成本 EPS", "門檻", "增量假設",
                   "估算依據", "直接證據", "後驗機率", "成立時 EPS", "不成立時 EPS", "淨查證價值"])
    append(events, ["登記號碼", "加入時間", "節點", "判讀", "數值", "單位", "來源", "原文", "公開時間",
                    "取得時間", "判讀理由", "更新前 EPS", "更新後 EPS", "採信比例", "有效可靠度",
                    "更新前機率", "更新後機率"])
    for r in records:
        p, cur, frozen = r["plan"], r["current"], r["frozen"]
        key = p["baseline"]["key"]
        eps = frozen["scenarios"]["thesis"]["eps"]
        score = r["score"]
        append(plans, [r["id"], r["question"], r["recorded_at"], p["purpose"], key["issuer"], key["period_end"],
                       key["currency"], key["basis"], p["baseline"]["source"], Decimal(eps["baseline"]),
                       Decimal(eps["revised"]), Decimal(frozen["expected_eps"]), Decimal(cur["expected_eps"]),
                       Decimal(p["tolerance"]), Decimal(score["actual"]) if score else None,
                       score["thesis"]["hit"] if score else None, (r["score_at_resolution"] or {}).get("mechanism"),
                       cur["mechanism"], cur["weakest"], cur["next_check"] or cur["stop"], cur["chain_probability"],
                       json.dumps(p["baseline"], ensure_ascii=False)])
        by_id = {n["id"]: n for n in cur["nodes"]}
        for n in p["graph"]["nodes"]:
            a, stat = p["assumptions"][n["id"]], by_id[n["id"]]
            threshold = a["test"] + " " + a["threshold"] if a["threshold"] is not None else None
            append(nodes, [r["id"], n["id"], ", ".join(n["parents"]), n["role"], n["claim"], n["mechanism"],
                           n["metric"], n["unit"], n["check"], n["falsifier"], n["rival"], ", ".join(n["evidence_ids"]),
                           a["prior"], a["reliability"], a["availability"], Decimal(a["cost_eps"]), threshold,
                           json.dumps(a["effects"]), a["rationale"], stat["status"], stat["probability"],
                           Decimal(stat["eps_if_true"]), Decimal(stat["eps_if_false"]), Decimal(stat["net_eps"])])
        steps = iter(cur["steps"])
        for event in r["events"]:
            item = event.get("finding") or event["actual"]
            step = next(steps) if "finding" in event else {}
            append(events, [r["id"], event["recorded_at"], item.get("node_id", "EPS"), step.get("judgment"),
                            item.get("value", item.get("eps")), item.get("unit"), item["source"], item["quote"],
                            item["published_at"], item["obtained_at"], item.get("note"), step.get("before"), step.get("after"),
                            step.get("credibility"), step.get("effective_reliability"),
                            step.get("probability_before"), step.get("probability_after")])
    for sheet, wide in [(plans, [2, 9, 22]), (nodes, [5, 6, 9, 10, 11, 18, 19]), (events, [7, 8, 11])]:
        finish(sheet, [44 if i in wide else 22 for i in range(1, sheet.max_column + 1)])
        sheet.auto_filter.ref = sheet.dimensions
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)


def _history_sheets(book, records, append):
    estimates = book.create_sheet("歷史估計")
    cases = book.create_sheet("歷史樣本")
    append(estimates, ["封存指紋", "公司", "期間", "資料類型", "截點", "用途", "節點", "必要前提", "總案例",
                       "前提不全", "缺觀測", "可判讀", "成立", "平滑機率", "Wilson 下界", "Wilson 上界",
                       "增減欄位", "增量筆數", "P10", "中位數", "P90", "期望 EPS", "中位 EPS",
                       "實績 EPS", "方向延續", "Brier", "輸入指紋", "可比性及限制"])
    append(cases, ["封存指紋", "案例", "出處", "原文或歷史對應季", "發布", "取得", "逐項觀測", "成立增量",
                   "前提未齊", "缺觀測", "可判讀", "成立"])
    stress = None
    for entry in records:
        result = entry["estimate"]
        if check := result.get("sensitivity"):
            if stress is None:
                stress = book.create_sheet("配對敏感度")
                append(stress, ["封存指紋", "公司", "期間", "省略的事件季", "對應下季", "原中位 EPS",
                                "重算中位 EPS", "變動", "資料缺口", "原事件申報", "對應下季申報"])
            periods = {pair["case_id"]: pair["outcome"] for pair in result["training"]}
            for trial in check["trials"]:
                event = trial["omitted"]
                outcome = periods[event]
                append(stress, [entry["id"], result["issuer"], result["period_end"] or result["quarter"],
                                event, outcome, Decimal(result["forecast"]["median_eps"]),
                                Decimal(trial["median_eps"]) if trial["median_eps"] is not None else None,
                                Decimal(trial["change"]) if trial["change"] is not None else None,
                                "、".join(trial["gaps"]), result["sources"][event]["source"],
                                result["sources"][outcome]["source"]])
        direct = result["kind"] == "direct"
        data = entry["inputs"]
        forecast = entry["forecast"] if direct else result["forecast"]
        actual = entry.get("actual", {})
        identity = data["baseline"]["key"] if direct else result
        for k, n in result["nodes"].items():
            scored = actual.get("nodes", {}).get(k, {})
            for driver, band in (n["effects"] or {"": {}}).items():
                append(estimates, [
                    entry["id"], identity["issuer"], identity["period_end"] or result.get("quarter"),
                    "直接觀測" if direct else "合併季報", result["as_of"], result["purpose"], k,
                    ", ".join(n["parents"]), result["n_cases"], len(n["blocked"]), len(n["missing"]),
                    n["n"], n["k"], n["prior"], *n["wilson95"], driver, band.get("n"),
                    *(Decimal(band[q]) if q in band else None for q in ("p10", "p50", "p90")),
                    Decimal(forecast["expected_eps"]), Decimal(forecast["median_eps"]),
                    Decimal(actual["eps"]) if "eps" in actual else None,
                    scored.get("continued") if scored.get("eligible") else None,
                    Decimal(scored["brier"]) if scored.get("brier") is not None else None,
                    result["input_sha256"], data.get("comparability", "") + " " + result["notice"],
                ])
        for item in data["cases"] if direct else result["training"]:
            if direct:
                source = [item[x] for x in ("source", "quote", "published_at", "obtained_at")]
            else:
                end = item["outcome"]
                ref = result["sources"][end]
                source = [ref["source"], " ／ ".join([item["previous"], item["baseline"], end]),
                          ref["filed"], result["captured_at"]]
            audit = [", ".join(k for k, n in result["nodes"].items() if item["case_id"] in n[attr])
                     for attr in ("blocked", "missing", "eligible", "positives")]
            append(cases, [entry["id"], item["case_id"], *source, json.dumps(item["states"]),
                           json.dumps(item["effects"]), *audit])
    sheets = [(estimates, {1, 5, 27, 28}), (cases, {1, 3, 4, 7, 8})]
    if stress is not None:
        sheets.append((stress, {1, 9, 10, 11}))
    for sheet, wide in sheets:
        finish(sheet, [46 if i in wide else 18 for i in range(1, sheet.max_column + 1)])
        sheet.auto_filter.ref = sheet.dimensions
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
