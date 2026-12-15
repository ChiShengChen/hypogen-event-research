"""Replay unedited responses using the product and show only matched card fields."""

from pathlib import Path
import sys

from pydantic import ValidationError
from research_app.adapters import AdapterError, ScenarioCodex, with_generation
from research_app.auto_intake import to_event
from research_app.auto_questions import project
from research_app.research import build_report
from .design import ARMS, CASES, GROUPS, assignment, data, raw, sample, write


class Replay(ScenarioCodex):
    def __init__(self, key, arm):
        self.key, self.arm = key, arm
        self.identity = {"mode": "codex", "model": "hosted-replay", "prompt_version": 12}
        self.seen = []

    def _generate(self, schema, instruction, payload):
        assert (schema, instruction) == ARMS[self.arm]
        assert payload == data(self.key)
        self.seen.append(payload)
        group = int(self.key in GROUPS[1])
        answer = raw(f"{self.arm}_{group}")
        assert set(answer) == set(GROUPS[group])
        return schema.model_validate(answer[self.key])


def replay(key, arm):
    model = with_generation(Replay(key, arm), arm)
    report = build_report(to_event(sample(key)), model)
    assert len(model.seen) == 1 and not report["evidence"]
    return report


def run():
    records = {}
    for k in CASES:
        records[k] = {}
        for arm in ARMS:
            try:
                records[k][arm] = replay(k, arm)["auto_questions"]
            except (ValidationError, AdapterError) as exc:
                records[k][arm] = dict(
                    selected=[],
                    pending=[],
                    rejected=[],
                    candidate_count=0,
                    error=str(exc),
                    action="stop",
                    gaps=["未通過格式驗證"],
                )
    return records


JUDGE = """盲評。你是有一小時先做查核的基本面研究員。每案給出事件原文、當時日期及兩組問題。事件內容仍待核，假定原文屬實來評估問題。每題按順序為[立場、無事件基準、主問、反問、公開查核(指標與範圍、來源、期間)、兩個三元組各為(解釋、預期結果、改判)、損益翻轉條件]。只用題面，禁止外部或事後資料。不要因長度、版面、信心、技術詞彙或精確數字加減分。每題獨立給三個0/1/2整數分，可同分。
一、經濟機制。2 有明確反事實且從價格、量、成本、時間或資產變化推至利潤或價值；1 部分有用，0 無或邏輯錯誤。
二、公開可查性。2 有具體可信公開來源能取得或算出所需口徑；1 部分可查或需等待不確定分項；0 關鍵欄位很難取得或沒有途徑。
三、改判能力。先替對立解釋找出仍能產生同一觀察的反例。2 在明確可辯護的假設下，答案能區分兩解釋並修正經濟判斷；1 只可部分修正，重要混淆未解；0 換句重述、方向分割卻無法區分機制、或所謂反證僅是未披露。僅有互斥不等式不可直接給滿分。限縮到有意義的會計貢獻可以得滿分。
另對每組給兩題獨立性0/1/2分。2 有獨立查核與經濟價值；1 部分重疊；0 相同驅動或不足兩題。每組固定兩個位置，缺題補[0,0,0]，保留順序，不得刪減。返回 JSON，以案號為鍵，每案含 A 和 B，兩組各為[[第一題機制,查核,改判],[第二題機制,查核,改判],獨立性,一句具體反例或理由字串]。"""


def blind(row):
    group = project(row)
    c = group["check"]
    return [
        row["stance"],
        row["baseline"],
        row["question"],
        row["counter_question"],
        [c["metric"], c["source"], c["period"]],
        *[[r[k] for k in ("explanation", "expected", "update")] for r in group["expectations"]],
        row["profit_flip"],
    ]


def display(auto, desk=False):
    cards = [blind(row) for row in auto["selected"]]
    if desk:
        for p in auto.get("pending", []):
            if q := p.get("lead"):
                cards.append(
                    [
                        q["stance"],
                        q["baseline"],
                        q["question"],
                        q["counter_question"],
                        [q["scope"] + "／" + q["metric"], q["source"], q["period"]],
                        [q["mechanism"], p["confounder"], "暫緩。" + p["reason"]],
                        [q["rival"], "需另查資料", p["needed"]],
                        q["profit_flip"],
                    ]
                )
    return cards


def panel(records, i, desk=False):
    order = CASES[2 * i :] + CASES[: 2 * i]
    if desk:
        order = order[1:] + order[:1]
    mapping = assignment(i, desk)
    return {
        "instruction": JUDGE
        + (
            " 若題面僅提出待查的探索線索，請依同一標準評估其研究價值。指出限制本身不代表已能排除解釋，不能自動加分。"
            if desk
            else ""
        ),
        "cases": {
            k: dict(
                text=sample(k).text,
                date=sample(k).as_of.date().isoformat(),
                groups={label: display(records[k][a], desk) for label, a in mapping[k].items()},
            )
            for k in order
        },
    }


if __name__ == "__main__":
    records = run()
    for k, both in records.items():
        print(
            k,
            {
                a: (
                    len(d["selected"]),
                    len(d.get("pending", [])),
                    len(d["rejected"]),
                    d.get("error", "")[:120],
                )
                for a, d in both.items()
            },
        )
    for i in range(4):
        write(Path(sys.argv[1]) / f"judge{i}.json", panel(records, i))
        write(Path(sys.argv[1]) / f"desk{i}.json", panel(records, i, True))
