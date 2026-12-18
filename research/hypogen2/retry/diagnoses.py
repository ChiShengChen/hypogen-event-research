"""Link separately reviewed counterexamples to the fixed primary outcomes."""

import json

from research.hypogen2.focus.audit import replay

from .audit import stage
from .cases import cell
from .design import FIRST, HERE
from .open_review import evaluate as open_review
from .rejected import diagnostic


def document():
    rows = {
        r["id"]: r
        for r in map(json.loads, (HERE / "cases.jsonl").read_text().splitlines())
    }
    _, _, _, cases = stage()
    veto = diagnostic()
    blind = open_review()
    calendar = []
    for k, c in cases.items():
        if "focus" not in c["raw"]:
            continue
        status, _ = replay(c["event"], "focus", c["raw"]["focus"], calendar=False)
        if not status["valid"] and c["rows"]["focus"]["status"] == "accepted":
            calendar.append(k)
    misses = []
    lines = [
        "# 兩種失敗要分開看",
        "",
        "[主要比較](README.md) · [原始提案與主評](CASES.md) · [退件評語](diagnostic.json) · [不提供參考條件的評語](open.json)",
        "",
        "以下兩個檢查都是看過資料後追加，使用新的模型評審。保留原試驗所有分數和退件決定。",
        "",
        "## 被數字檢查擋下的首稿",
        "",
        "「等值」要求兩位都認為全部問題出在不同寫法、等值單位或切詞。「含計算」表示至少一位要求由原文計算，兩人仍認為有根據。若有任何一位存疑則列為「待查」。後三欄均要求兩位評審同時認可經濟口徑和可查性。首稿在此採退件複評，另兩欄採主試驗原票。",
        "",
        "| 題號 | 數字 | 首稿複評 | 直接重試 | 口徑補提 |",
        "|---|---|---|---|---|",
    ]
    for k in sorted(veto["votes"]):
        support = (
            "等值"
            if k in veto["both_literal"]
            else ("含計算" if k in veto["both_supported"] else "待查")
        )
        accepted = k in veto["both_supported_and_economic"]
        a, b = (rows[k]["outcomes"][m]["hit"] for m in ("retry", "economic"))
        if accepted and not (a or b):
            misses.append(k)
        marks = ["通過" if v else "未過" for v in (accepted, a, b)]
        lines.append(
            f"| [{k}](CASES.md#event-{k}) | {support} | " + " | ".join(marks) + " |"
        )
    lines.extend(
        [
            "",
            f"兩種補提都沒有找回的複評合格首稿共 {len(misses)} 份，包括"
            + "、".join(misses)
            + "。這些是需查核的退件，不能算成已實現的改善。",
            "",
            "關閉口徑補提的季度換寫，再比對同一份回答，以下題目失去有效提案。",
            "",
            "、".join(sorted(calendar))
            + "。原有直接首稿和直接重試則沒有靠新增季度換寫恢復的案例。",
            "",
            "## 同一份首稿，評審有沒有看到參考條件",
            "",
            "四個新工作階段分兩組，每組評讀全部有效首稿，不給事前參考答案。這次要求指標足以驗證提案自己選定的重要經濟解釋。評分定義與評審均有改變，差異不能全歸因於隱藏參考。",
            "",
            "| 事前口徑 | 自選問題通過 | 自選問題未過 |",
            "|---|---:|---:|",
            f"| 通過 | {blind['counts']['both']} | {blind['counts']['reference_only']} |",
            f"| 未過 | {blind['counts']['open_only']} | {blind['counts']['neither']} |",
            "",
            "### 事前口徑未過的首稿",
            "",
            "每題列一則主評中未通過的理由和一則自選問題的評語。自選未過時優先列未過理由，其餘取甲組。可由連結核對兩組完整原票與首稿。",
            "",
            "| 首稿 | 事前口徑未過的理由 | 自選問題 | 不給參考的評語 |",
            "|---|---|---|---|",
        ]
    )
    for k, row in rows.items():
        if (
            not row["outcomes"]["shared"]["selected"]
            or row["outcomes"]["shared"]["hit"]
        ):
            continue
        draft = row["drafts"][FIRST]
        a = next(v for v in draft["votes"].values() if not (v["fit"] and v["test"]))
        votes = blind["votes"][k]
        b = next(
            (v for v in votes.values() if not (v["useful"] and v["test"])), votes["a"]
        )
        state = "通過" if k in blind["ids"]["open_only"] else "未過"
        lines.append(
            f"| [{k} {draft['alias']}]({draft['sheet']}.json) | {cell(a['reason'])} | {state} | {cell(b['reason'])} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (HERE / "AUDIT.md").write_text(document(), encoding="utf8")
