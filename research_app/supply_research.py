"""V20. Mechanism discovery within the same model pass as the V19 questions."""

import re
from typing import Literal
from pydantic import Field

from . import auto_questions, discrimination, supply_signals
from .schema import Nonempty, Schema

Kind = Literal[
    "upstream",
    "downstream",
    "bottleneck",
    "inventory",
    "transfer",
    "substitute",
    "technology",
    "cannibalization",
    "bargaining",
    "expectations",
]
LABELS = dict(
    upstream="上游投入",
    downstream="下游交付",
    bottleneck="瓶頸轉移",
    inventory="庫存緩衝",
    transfer="訂單轉移",
    substitute="同需求替代",
    technology="跨技術替代",
    cannibalization="新舊品互蝕",
    bargaining="成本與議價",
    expectations="預期差",
)


class Path(Schema):
    kind: Kind
    signal: Nonempty
    actor: Nonempty
    affected: Nonempty
    product: Nonempty
    mechanism: Nonempty
    rival: Nonempty
    question: Nonempty
    check: Nonempty
    when: Nonempty
    flip: Nonempty
    evidence_ids: list[Nonempty] = Field(max_length=4)


class SupplyBatch(discrimination.TestedBatch):
    paths: list[Path] = Field(max_length=6)


PROMPT = (
    discrimination.PROMPT
    + """
另用 paths 提出事件特有的產業研究線索，與 candidates 同批作答。先問誰向誰買什麼、要完成什麼任務，才判斷影響。沿供應方向向上下游各查一至兩步。找可能限制增量交付的工序、原料、認證、物流或驗收。測試若放寬這項限制，下一個限制、可交付量、單位利潤會如何變化。排除需求不足、去庫存與遞延認列。供應中斷須比較復工時間與庫存可撐多久、第二來源的認證與閒置產能。對競品研究同客戶同用途的其他產品、跨技術路線、轉換成本與交付能力，區分轉單、延後採購及自家產品互蝕。找出價格轉嫁、議價權、誰保留增量毛利。沒有外部市場共識不可聲稱已定價。只選適用且彼此獨立的問題，不要湊數。
每條 path 的 signal 必須逐字摘取一小段連續原文（至少四字），不可改寫。若摘自事件，evidence_ids=[]，明示條件待核；若摘自可見揭露，填原始 id。actor、affected、product 各自必須是該段來源內逐字出現的公司、角色或產品名稱，沒有則僅填「待查」。不可從記憶中添加公司、代號或數字。不同產品不可自動串接。supply.signals 僅為字詞線索，supply.edges 是需核對的既有供貨關係，supply.capacity 僅為同口徑串聯假設下的上限。三者都不能證明本事件轉單或獲利。每條 question 要具體，mechanism 要寫出相對於無事件基準的收入或利潤傳導，rival 提出能解釋同一觀察的替代機制，check 列出可區分的指標與來源，when 指明觀察期，flip 寫出何種結果會推翻。線索不可當成已成立的事實。無相關內容時 paths 留空。"""
)


def packet(report, limit):
    data = auto_questions.context(report, limit)
    data["supply"] = supply_signals.packet(report)
    return data


def _counts(text):
    # Match only explicit physical units. Calendar dates and model names are not output estimates.
    return {
        (n.replace(",", ""), unit.lower())
        for n, unit in re.findall(
            r"(?<![\d.,])([0-9][0-9,]*(?:\.[0-9]+)?)\s*(件|套|台|臺|輛|顆|片|批|units?\b|pieces?\b|lots?\b)",
            text,
            re.I,
        )
    }


# Only a comparison explicitly framed as a hypothetical falsifier is exempt.
# The numeric matcher handles all other fields as observed claims, including
# equals-zero and language such as "the actual result".
_SUPPLY_ZERO_COMPARISON = re.compile(
    r"(?:<=|>=|!=|[<>=≤≥]|高於|低於|大於|小於|等於|不超過|超過)\s*(?:0(?:\.0+)?\s*(?:" + auto_questions._UNIT + r")|百分之零)", re.I
)
_SUPPLY_CONDITIONAL = re.compile(r"若|如果|假設|假定|倘若")
_SUPPLY_FACT = re.compile(r"實際|事實|上季|去年|歷史|已(?:經)?(?:發生|認列|實現)|但|然而|不過")


def _conditional_flip_text(text):
    """Strip zero from explicit hypothetical comparisons, never observed facts."""
    parts = re.split(r"([。；;！？!?])", text)
    for i in range(0, len(parts), 2):
        clause = parts[i]
        def replace_bound(match):
            prefix = clause[:match.start()]
            if not prefix.strip():
                return "假設的零比較界線"
            condition = list(_SUPPLY_CONDITIONAL.finditer(prefix))
            if not condition or _SUPPLY_FACT.search(prefix[condition[-1].end():]):
                return match.group(0)
            return "假設的零比較界線"
        parts[i] = _SUPPLY_ZERO_COMPARISON.sub(replace_bound, clause)
    return "".join(parts)

def screen(row, data):
    refs = row["evidence_ids"]
    quotes = {e["id"]: e["quote"] for e in data["evidence"]}
    if len(set(refs)) != len(refs) or not set(refs) <= quotes.keys():
        return "無法連回可見揭露"
    original = re.sub(r"^【(?:使用者貼上文字|上傳 PDF|公告網址)[^】]*】\s*", "", data["event_text"])
    inputs = [quotes[i] for i in refs] if refs else [original]
    matching = [text for text in inputs if row["signal"] in text]
    if len(row["signal"]) < 4 or not matching:
        return "找不到來源中的訊號原文"
    names = [row[k] for k in ("actor", "affected", "product") if row[k] != "待查"]
    if not any(all(name in text for name in names) for text in matching):
        return "公司、角色與產品未在訊號的同一來源中出現"
    if supply_signals.key(row["mechanism"]) == supply_signals.key(row["rival"]):
        return "競爭解釋重複"
    base = " ".join(inputs)
    for c in data["supply"]["capacity"]:
        if bool(c["evidence_ids"]) == bool(refs) and set(c["evidence_ids"]) <= set(refs):
            base += " " + c["formula"] + f' 缺口 {c["unmet"]} {c["unit"]}'
    text = " ".join(_conditional_flip_text(v) if key == "flip" else v
                    for key, v in row.items() if isinstance(v, str))
    candidate_numbers = auto_questions.quantities(text, exempt_zero_boundaries=False)
    if any(unit == "invalid double sign" for _, unit in candidate_numbers):
        return "金額符號有歧義"
    if any(unit == "invalid fraction" for _, unit in candidate_numbers):
        return "分數無效或超出數字長度限制"
    if any(unit == "invalid chinese amount" for _, unit in candidate_numbers):
        return "中文金額寫法不明確，請改用明確數字"
    if any(unit == "invalid chinese percent" for _, unit in candidate_numbers):
        return "中文百分比寫法不明確，請改用明確數字"
    if candidate_numbers - auto_questions.quantities(base, basis=True):
        return "金額或比率缺乏對照"
    if _counts(text) - _counts(base):
        return "交付數量缺乏對照"
    return None


def attach(report, data, batch, limit):
    from .supply_search import audit

    supply = data["supply"]
    paths, seen, notes = [], set(), []
    for proposal in batch.paths:
        row = proposal.model_dump()
        reason = screen(row, data)
        if reason:
            notes.append(reason)
            continue
        tag = supply_signals.key(row["question"]).strip("？?")
        if tag in seen:
            continue
        seen.add(tag)
        status = "引文可定位，傳導仍待核" if row["evidence_ids"] else "輸入與傳導均待核"
        if any(
            e["id"] in row["evidence_ids"] and e["text_format"] == "summary" for e in data["evidence"]
        ):
            status = "摘要可定位，須回查原文與傳導"
        paths.append(dict(**row, kind_label=LABELS[row["kind"]], status_label=status))
    target = data["target"] if data["target"] != "由事件與可見證據識別" else ""
    chains = supply_signals.chains(supply["edges"], target)
    if not paths:
        notes.append("尚無通過原文核對的產業線索。請補產品、交易對象或交付條件。")
    if chains:
        notes.append("路徑取自輸入關係。須確認同一料號、訂單與生效日，不能據此宣稱轉單。")
    # The public supply panel keeps its original cap. Ranking can inspect all screened paths.
    screened, paths = paths, paths[:limit]
    if any(r["actor"] == "待查" or r["affected"] == "待查" for r in paths):
        notes.append("未具名的交易對手先保留為待查，需用同一產品的客戶或供應商資料補證。")
    report["supply_research"] = {
        "search": report.get("discovery", {}).get("search") or audit("off"),
        "signals": supply["signals"],
        "capacity": supply["capacity"],
        "chains": chains,
        "paths": paths,
        "gaps": list(dict.fromkeys(notes)),
    }
    return screened


def lines(block, cite):
    search = block["search"]
    out = [
        "",
        "## 供應鏈與瓶頸",
        "",
        search["reason"],
        f"建稿補查 {search['calls']} 輪，記錄 {search['web_actions']} 項網頁動作，採用 {search['accepted']} 份補充來源。",
    ]
    names = {"initial": "公司公告", "follow_up": "後續與更正", "supply_chain": "供應鏈與競爭者"}
    if search.get("rounds"):
        out.append("- 各輪採用　" + "、".join(
            f"{names.get(r['stage'], r['stage'])} {'失敗' if r.get('status') == 'failed' else r['accepted']}"
            for r in search["rounds"]
        ))
    if search["focus"]:
        out.append("- 查核重點　" + search["focus"])
    for sig in block["signals"]:
        ref = cite(sig["evidence_id"]) if sig["evidence_id"] else "輸入待核"
        out.append(f'- 用語線索（{sig["label"]}）　{sig["signal"]} · {ref}')
    for row in block["capacity"]:
        out.extend(
            ["", row["formula"], row["assumption"] + " " + "、".join(map(cite, row["evidence_ids"]))]
        )
    for row in block["chains"]:
        out.extend(
            ["", row["route"], row["question"] + " " + "、".join(map(cite, row["evidence_ids"]))]
        )
    for row in block["paths"]:
        out.extend(
            [
                "",
                f"### {row['kind_label']} · {row['product']}",
                "",
                f"**{row['question']}**",
                f"- 觀察對象　{row['actor']} → {row['affected']}（{row['status_label']}）",
                "- 線索　" + row["signal"] + " " + "、".join(map(cite, row["evidence_ids"])),
                "- 損益傳導　" + row["mechanism"],
                "- 競爭解釋　" + row["rival"],
                "- 查核　" + row["check"] + " · " + row["when"],
                "- 推翻條件　" + row["flip"],
            ]
        )
    out.extend(["", *["- " + s for s in block["gaps"]]])
    return out
