"""Offline tests for the number audit: no model calls."""
import csv
import json
from datetime import date

import pytest

from research import economic_eval as ev
from research import economic_eval_audit as au

EVIDENCE = ("Item 2.03 Creation of a Direct Financial Obligation. On September 10, 2024, Acme Corp issued "
            "$500,000,000 aggregate principal amount of 6.375% Senior Notes due 2034 and sold 1,854,006 shares. "
            "Exhibit 99.1 is incorporated by reference. ") * 5
ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-09-11", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1564708/000156459024000001/a.htm", "evidence": EVIDENCE}


def values(text, names=()):
    return [(round(q.value, 6), q.kind) for q in au.quantities(text, names)]


def test_identifiers_dates_durations_and_list_markers_are_not_quantities():
    text = ("Item 8.01 與 Exhibit 99.1/99.2（S:1）；CIK 1564708；https://www.sec.gov/a/000156459024000001.htm。"
            "(1) 2024-09-11 起 180 天、3 個月內；FY2025 第二季 10-Q 與 8-K。1. 共 3 項，另有 11 家供應商。"
            "對應 hypothesis-d7668d5361a5c2709ad83556（合併 811108、250d1d）；讀 pct-20240911.htm 與 424B 文件；"
            "Item 1.01、2.01 或 2.03；SOX 302／906；出現 4.02；售出 0 股、0.97X；每週約 $79.9k。")
    assert values(text) == [(11.0, "amount"), (79900.0, "amount")]
    assert (11.0, "amount") in au.evidence_pool("the eleven Federal Home Loan Banks")


def test_chinese_and_english_scales_currencies_and_percentages():
    assert values("最高 10 億美元，$500M × 6.375% ≈ $31.9M，90.0 百萬美元，5,000 萬，25 bps，3 美分") == [
        (1e9, "amount"), (5e8, "amount"), (6.375, "percent"), (3.19e7, "amount"), (9e7, "amount"),
        (5e7, "amount"), (0.25, "percent"), (0.03, "amount")]
    assert values(EVIDENCE[:240]) == [(5e8, "amount"), (6.375, "percent"), (1854006.0, "amount")]
    assert values("3M 公司增資 2 億美元", names=("3M",)) == [(2e8, "amount")]


def test_grounding_uses_the_cards_rounding_within_half_a_percent_and_five_percent():
    pool = au.evidence_pool(EVIDENCE)
    grounded = lambda text: [au.matches(q, pool) for q in au.quantities(text)]
    assert grounded("5 億美元、6.4%、185 萬股") == [True, True, True]
    assert grounded("6.375 美元、7%、3 億美元") == [False, False, False]
    q = au.quantities("3,000 萬美元")[0]
    assert not au.matches(q, [(31_955_000, "amount")]) and au.matches(au.quantities("3,200 萬")[0],
                                                                       [(31_955_000, "amount")])
    assert (3e7, "amount") in [(v, k) for v, k in au.evidence_pool("(in thousands) total 30,000 ")]


def test_classes_follow_the_sentence_and_its_derivation_marker():
    pool = au.evidence_pool(EVIDENCE)
    text = ("票面 5 億美元、票息 6.375%，推算年利息約 3,190 萬美元。另一說法：年利息 3,190 萬美元。估計市占 12%。"
            "營收約 8 億美元。年利息 3,188 萬美元，票面 5 億美元、票息 6.375%。")
    labels = [(q.raw, label) for q, label, _ in au.classify(text, pool)]
    assert labels == [("5 億美元", au.GROUNDED), ("6.375%", au.GROUNDED), ("3,190 萬美元", au.DERIVED),
                      ("3,190 萬美元", au.NO_SOURCE), ("12%", au.UNVERIFIED), ("8 億美元", au.NO_SOURCE),
                      ("3,188 萬美元", au.UNLABELLED), ("5 億美元", au.GROUNDED), ("6.375%", au.GROUNDED)]


def test_a_url_equals_sign_is_not_a_derivation_marker():
    pool = au.evidence_pool(EVIDENCE)
    [(_, label, _)] = au.classify("見 https://x.test/a?b=1 營收 8 億美元。", pool)
    assert label == au.NO_SOURCE


def test_card_counts_each_value_once_in_its_best_class_and_audits_dates():
    seen = au.visible(ROW)
    assert seen[1:] == (date(2024, 9, 11), date(2025, 3, 10))
    card = {field: "" for field in ev.FIELDS}
    card.update(mechanism="營收 8 億美元。推算 5 億美元 × 6.375% = 3,190 萬美元，另 3,190 萬美元。",
                baseline="2024-06-30 現金餘額；9 月 10 日公告",
                prediction="2024-12-31 季報顯示 8 億美元", invalidation="2025-06-30 前未見")
    numbers, found = au.audit_card(card, ROW, seen, candidates=[(8e8, "amount")])
    by_value = {n["value"]: n for n in numbers}
    assert len(numbers) == 4 and by_value[3.19e7]["class"] == au.DERIVED
    assert by_value[8e8]["class"] == au.NO_SOURCE and by_value[8e8]["inherited"]
    assert {d["date"]: d["class"] for d in found} == {"2024-06-30": "background", "9 月 10 日": au.GROUNDED,
                                                      "2024-12-31": "planning", "2025-06-30": "out_of_window"}


def test_audit_writes_paired_comparisons_and_a_blinded_sheet(tmp_path):
    def write(folder, arm, backbone, card, **extra):
        path = tmp_path / folder / "cards" / f"N01-{backbone}-{arm}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"card": card, **extra}, ensure_ascii=False))

    blank = {field: "" for field in ev.FIELDS}
    clean = {**blank, "mechanism": "發行 5 億美元。推算市占 12%。"}
    made_up = {**blank, "mechanism": "營收 8 億美元、毛利 2 億美元。"}
    for backbone in ("Opus", "Sonnet"):
        write("dev72-synthesis", "A1x", backbone, clean, synthesized=True)
        write("dev72-control", "Nx", backbone, made_up)
        write("dev72", "N", backbone, made_up)
        write("dev72-derived", "A1sr", backbone, None)
    for folder, seal in au.ARMS.values():
        (tmp_path / folder / seal).write_text("{}")
    root = tmp_path / "repo"
    (root / "research").mkdir(parents=True)
    (root / au.CODE).write_text("code")
    summary = au.audit(tmp_path, [ROW], root, backbones=["Opus", "Sonnet"])
    primary = next(c for c in summary["comparisons"] if c["comparison"] == "A1x vs Nx" and c["measure"] == "no_source")
    assert (primary["pairs"], primary["fewer"], primary["more"]) == (2, 2, 0)
    assert summary["decision"]["backbones_in_direction"] == 2 and not summary["decision"]["faithfulness_gain"]
    a1sr = next(a for a in summary["arms"] if a["arm"] == "A1sr")
    assert a1sr["cards"] == 0 and len(summary["seals"]) == 4
    with (tmp_path / au.OUT / "sheet.csv").open() as handle:
        sheet = list(csv.DictReader(handle))
    with (tmp_path / au.OUT / "sheet-key.csv").open() as handle:
        key = list(csv.DictReader(handle))
    # A1x: no class 5, so its two class 4 numbers fill in; plus two grounded. Nx: four class 5.
    assert len(sheet) == len(key) == summary["sheet_items"] == 8
    assert not {"arm", "class", "backbone"} & set(sheet[0]) and {row["arm"] for row in key} == {"A1x", "Nx"}
    assert sorted(row["class"] for row in key if row["arm"] == "A1x") == [au.UNVERIFIED] * 2 + [au.GROUNDED] * 2
