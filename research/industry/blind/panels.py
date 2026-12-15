"""Replay isolated completions through product code, then mask the three arms."""

from pathlib import Path
from random import Random
import sys

from pydantic import ValidationError

from research.adaptive_generation.v19 import design as old
from research.adaptive_generation.v19.panels import JUDGE, display
from research_app.adapters import AdapterError, ScenarioCodex, with_generation
from research_app.research import build_report
from .design import ARMS, CASES, GROUPS, HERE, RAW, compact, digest, event, jobs, packet, read, sample, write

LABELS = "ABC"
RATERS = (1, 2, 3)
RUBRIC = (
    JUDGE.split("返回 JSON")[0].replace("兩組問題", "三組問題")
    + """
若題面只是待查的探索線索，依同一標準評估，指出限制本身不代表已能排除解釋。請勿因為題目直言資料不足就自動扣分或加分。假設待核事件屬實，另判斷現實是否有資料可回答這一題。只有一題時第二格[0,0,0]且獨立性0，沒有題時所有分數都是0。各組只彼此比較同一事件，位置無意義。
另評每組的產業洞察與越界斷言，與上面8分無關。
產業洞察 0=停在單一公司的表面結果、僅重述新聞或沒有相關關係。1=提出合理的外部關係或產品間排擠，但傳導、衡量或替代解釋仍欠缺。2=推導原文未明講、能追查且會改變經濟判斷的產業關係，具體連結付錢者、競品、同一筆需求、供應瓶頸、配套或利益分配，並能區分競爭解釋，或指出須核對的具體關鍵證據。不因單純點名公司、使用產業名詞或不相干的延伸而給分。
越界斷言 1=題卡把輸入沒確認的供應、轉單、訂單、得標、實際部署、競爭或替代關係直接說成事實，0=無此問題。條件假設和待查問題不算斷言。
只回傳一個 JSON 物件。第一層鍵為每個案號，第二層鍵為 A、B、C。每組的值是六項陣列 [[首題機制,首題可查,首題改判],[次題機制,次題可查,次題改判],獨立性,產業洞察,越界斷言,"一句具體反例或評語"]。皆為整數分，評語用繁體中文。每案三組都要評。"""
)


class Replay(ScenarioCodex):
    def __init__(self, p, answer, key, arm):
        self.identity = dict(mode="codex", model="isolated-fresh-response", prompt_version=12)
        self.key, self.request, self.answer, self.arm = key, p, answer, arm
        self.used = []

    def _generate(self, schema, instruction, data):
        assert self.request["instruction"] == instruction
        assert self.request["response_schema"] == schema.model_json_schema()
        assert self.request["data"][self.key] == data
        self.used.append(self.key)
        return schema.model_validate(self.answer)


def product(group, arm, answers):
    p = packet(group, arm)
    result = {}
    for key in GROUPS[group]:
        version = "v18" if arm == "v18" else "v19"
        engine = with_generation(Replay(p, answers.get(key), key, arm), version)
        try:
            report = build_report(event(key, arm), engine)
            item = report["auto_questions"]
        except (ValidationError, AdapterError) as exc:
            item = dict(
                selected=[],
                pending=[],
                rejected=[],
                candidate_count=0,
                action="stop",
                error=(
                    str(exc)[:240]
                    if not isinstance(exc, ValidationError)
                    else [(e["loc"], e["type"]) for e in exc.errors()]
                ),
            )
        assert engine.used == [key]
        assert len(display(item, desk=True)) <= 2
        result[key] = item
    return result


def run():
    inputs = read(HERE / "requests.json")
    result = {k: {} for k in CASES}
    for name, group, arm in jobs():
        p = packet(group, arm)
        assert digest(p) == inputs[name]["sha256"]
        answers = read(RAW / f"a{name[1:]}.json")
        assert set(answers) <= set(GROUPS[group])
        for key, auto in product(group, arm, answers).items():
            result[key][arm] = auto
    return result


def assignment(i):
    """Rotations within case and a balanced Latin design across the twelve cases."""
    rng = Random("industry-122-blind-1")
    shuffled = list(CASES)
    rng.shuffle(shuffled)
    mapping = {}
    for block in range(4):
        order = list(ARMS)
        rng.shuffle(order)
        for shift, case in enumerate(shuffled[3 * block : 3 * block + 3]):
            offset = (shift + i - 1) % 3
            mapping[case] = dict(zip(LABELS, order[offset:] + order[:offset], strict=True))
    return mapping


def panel(records, i):
    labels = assignment(i)
    order = list(CASES)
    Random("order-industry-" + str(i)).shuffle(order)
    return dict(
        instruction=RUBRIC,
        cases={
            key: dict(
                text=sample(key).text,
                date=sample(key).as_of.date().isoformat(),
                groups={label: display(records[key][arm], desk=True) for label, arm in labels[key].items()},
            )
            for key in order
        },
    )


def pieces(records, i):
    data = panel(records, i)
    items = list(data["cases"].items())
    return [dict(instruction=RUBRIC, cases=dict(items[j : j + 4])) for j in range(0, 12, 4)]


def prepare(where):
    records = run()
    where.mkdir(parents=True, exist_ok=True)
    for i in RATERS:
        for n, p in enumerate(pieces(records, i), 1):
            write(where / f"j{i}-{n}.json", p)
    for key, row in records.items():
        print(
            key,
            [
                (arm, len(row[arm]["selected"]), len(display(row[arm], True)), row[arm].get("error", ""))
                for arm in ARMS
            ],
        )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
