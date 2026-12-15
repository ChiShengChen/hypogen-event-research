"""Portable review of financial hypotheses, recorded forecasts and observed outcomes."""

from decimal import Decimal
from io import BytesIO
import json
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment

from .forecast_translation import LABELS, view
from .memo_export import finish, text_cells


def workbook(report, forecasts):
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
                ],
            )

    for c in view(report)["cards"]:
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
            ],
        )
        numbers(c, c)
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
    for sheet, widths, cols in [
        (cases, [10, 24, 48, 42, 36, 36, 36, 36, 36, 32, 26, 40], ()),
        (estimates, [10, 28, 18, 15, 10, 15, 22, 22, 22, 40, 48, 30, 22, 12, 50, 62], (7, 8, 9)),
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
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()
