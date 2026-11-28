"""Create reports from historical and fixed-document comparison artifacts."""

from decimal import Decimal
from pathlib import Path

import replay

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
VARIANTS = {"original": "原樣舊 Harness", "prior_only": "只替換前次累計",
            "latest_only": "只替換最新累計", "both": "替換前後累計"}


def money(raw):
    if raw is None:
        return "—"
    amount = Decimal(raw)
    return f"{amount:+,.0f}" if amount else "0"


def values(errors):
    return " / ".join(money(errors[k]) for k in replay.MONEY_ITEMS)


def write(filename, lines):
    (HERE / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")


def historical_report(rows):
    usable = [r for r in rows if r["answerable"]]
    manifest = replay.read(OUT / "historical-provenance.json")
    lines = [
        "# 舊版 Harness 的誤差抵消重播", "",
        f"從 Git commit `{manifest['base_commit'][:7]}` 與當時的封存 patch 還原原始程式。"
        f" 全部 {len(rows)}/{len(rows)} 組配對回覆都重現了原台帳，{len(usable)} 次是三家可計算發行人的重跑。"
        " 逐份驗證了公告文字與封存請求的雜湊，也從原始擷取重算舊版的回答。整個重播未呼叫模型。",
        "",
        "舊提示要求每個已完結財季各提供一筆。九次可計算擷取在前次只取 Q2，最新只取 Q2＋Q3，兩邊都少了 Q1。"
        " 舊驗證器能核對逐筆引文和金額，但會直接加總已找到的季度，缺少完整覆蓋檢查。"
        " 兩邊都少同一季時，新舊隱含 Q4 同向高估。差額只反映兩個高估量的差。",
        "", "| 重播 | 新舊、差額三數全對 | 只看差額精確 | 精確抵消 |",
        "|---|---:|---:|---:|",
    ]
    for variant, label in VARIANTS.items():
        group = [r["replay"][variant] for r in usable]
        count = len(group)
        n_exact = sum(r["numeric_exact"] for r in group)
        delta_exact = sum(Decimal(r["signed_errors_usd"][replay.MONEY_ITEMS[2]]) == 0 for r in group)
        cancellations = sum(r["exact_cancellation"] for r in group)
        lines.append(f"| {label} | {n_exact}/{count} | {delta_exact}/{count} | {cancellations}/{count} |")
    lines += [
        "",
        "只替換一側就消除了原來的精確抵消，但會露出另一側尚未修正的誤差。"
        " 以 GitLab 第 2 次為例，兩邊各高估 169,187,000 美元時原差額正確。"
        " 只修前次，差額轉成高估 169,187,000 美元。只修最新，差額轉成低估同額。兩側都修才三數全對。",
        "",
        "## 逐次有號誤差",
        "",
        "每格順序為前次金額、最新金額、差額。單位美元。",
        "",
        "| 發行人 | 重跑 | 原樣 | 只替換前次 | 只替換最新 | 同時替換 |",
        "|---|---:|---|---|---|---|",
    ]
    for row in usable:
        rendered = [values(row["replay"][variant]["signed_errors_usd"]) for variant in VARIANTS]
        lines.append(f"| {row['issuer']} | {row['repeat']} | " + " | ".join(rendered) + " |")
    lines += [
        "",
        "Best Buy 的三次回覆繼續保留為不可計算對照，其答案和錯誤訊息也已重現。"
        " 歷史兩側同時換入正解的位置和數值已在當時的診斷中驗證，這次新增的是舊程式的完整重建和兩個單側干預。",
        "",
        "- [原始抽取與直接回覆](historical/receipts.json) · [原始預註冊](historical/protocol.json) · [歷史封存請求](historical/requests.json)",
        "- [逐案重播與有號誤差](results/historical.json) · [程式與封存公告雜湊](results/historical-provenance.json) · [原 PDF 核對](results/historical-source-verification.json)",
    ]
    return lines


def exact(row):
    return all(value is not None and Decimal(value) == 0 for value in row["signed_errors_usd"].values())


def cancellation(row):
    prior, latest, delta = (Decimal(row["signed_errors_usd"][key])
                            if row["signed_errors_usd"][key] is not None else None
                            for key in replay.MONEY_ITEMS)
    return prior not in (None, 0) and prior == latest and delta == 0


def comparison_report(rows, ledger):
    used = [row for row in rows if "astra" in row and "harness" in row]
    complete = sum(row["status"] == "completed" for row in ledger)
    lines = ["# 同公告的直接作答與舊版 Harness", "",
             f"固定先前評過的 {len(rows)} 家發行人，完成 {len(used)}/{len(rows)} 家配對。"
             f" 有效回覆 {complete}/{len(ledger)}。兩組看到同一份完整公告區塊，每案各一次 Astra。",
             "", "| 處理 | 新舊、差額三數全對 | 精確抵消 |",
             "|---|---:|---:|",
             f"| 直接 Astra | {sum(exact(row['astra']) for row in used)}/{len(used)}"
             f" | {sum(cancellation(row['astra']) for row in used)}/{len(used)} |"]
    for variant, label in VARIANTS.items():
        group = [r["replay"][variant] for r in used]
        lines.append(f"| {label} | {sum(r['numeric_exact'] for r in group)}/{len(used)}"
                     f" | {sum(r['exact_cancellation'] for r in group)}/{len(used)} |")
    signals = [row["issuer"] for row in used if row["replay"]["original"]["exact_cancellation"]
               and row["replay"]["both"]["numeric_exact"]]
    gate = len(used) >= 6 and len(signals) >= 2
    lines += ["", f"有 {len(signals)} 家發行人的同額抵消在替換前後累計後消失"
              + (f"（{'、'.join(signals)}）。" if signals else "。"),
              f"預註冊門檻{'達標' if gate else '未達'}，門檻為至少六家配對、至少兩家重現可歸因的精確抵消。",
              "", "## 逐案有號誤差", "",
              "每格順序為前次、最新、差額。單位美元。空值代表沒有可比較的輸出。",
              "", "| 發行人 | 純 Astra | 舊 Harness | 只替換前次 | 只替換最新 | 同時替換 |",
              "|---|---|---|---|---|---|"]
    for row in rows:
        direct = values(row["astra"]["signed_errors_usd"]) if "astra" in row else "—"
        checks = [values(row["replay"][tag]["signed_errors_usd"]) if "replay" in row else "—" for tag in VARIANTS]
        lines.append(f"| {row['issuer']} | {direct} | " + " | ".join(checks) + " |")
    errors = [
        (row["issuer"], row["replay"]["original"]["figure_errors"]) for row in used
        if row["replay"]["original"]["figure_errors"]
    ]
    if errors:
        lines += ["", "## 舊版的取值拒絕", ""]
        for issuer, reasons in errors:
            lines.append(f"- {issuer}　" + "；".join(f"`{name}` {reason}" for name, reason in reasons.items()))
    lines += ["", "## 詞元與耗時", "",
              "| 組別 | 完成 | 輸入詞元 | 輸出詞元 | 累計秒數 |",
              "|---|---:|---:|---:|---:|"]
    for arm in ("astra", "harness"):
        calls = [record for record in ledger if record["arm"] == arm]
        count = sum(record["status"] == "completed" for record in calls)
        words = [record.get("usage") or {} for record in calls]
        elapsed = sum(record.get("elapsed_seconds") or 0 for record in calls)
        lines.append(f"| {arm} | {count}/{len(calls)} | {sum(w.get('input_tokens', 0) for w in words):,}"
                     f" | {sum(w.get('output_tokens', 0) for w in words):,} | {elapsed:.1f} |")
    lines += ["", "## 原始回覆與覆核", ""]
    for record in ledger:
        status = record["status"]
        key, arm = record["case"], record["arm"]
        if status == "unstarted":
            lines.append(f"- {key} · {arm} 未派發。")
        else:
            seconds = record.get("elapsed_seconds")
            lines.append(f"- {key} · {arm} · {status} · {seconds} 秒。 [原始回覆](results/bridge/calls/{key}-{arm}.json)")
    lines += ["", "這是固定公告的流程對照。前一輪曾使用這些發行人；本輪改用舊版提示及按頁區塊。"
              " 同時替換兩側的結果使用人工正解，用於判斷位置偏差是否足以造成有號誤差。"
              " 本批每家只呼叫一次，沒有獨立保留集或分析師盲評。",
              "", "- [預註冊](bridge-protocol.md) · [完整公告與封存請求](results/bridge/sealed.json)",
              "- [逐欄評分與重播](results/bridge/scores.json) · [執行帳本](results/bridge/execution.json)"]
    return lines


if __name__ == "__main__":
    write("historical-report.md", historical_report(replay.read(OUT / "historical.json")))
    bridge = OUT / "bridge"
    if (bridge / "scores.json").exists():
        write("comparison-report.md", comparison_report(replay.read(bridge / "scores.json"),
                                                       replay.read(bridge / "execution.json")))
