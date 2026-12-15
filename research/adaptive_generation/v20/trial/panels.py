"""Replay isolated completions through product code, then mask the question and supply panels separately."""

from pathlib import Path
from random import Random
import sys

from pydantic import ValidationError

from research.adaptive_generation.v19.panels import JUDGE, display
from research_app.adapters import AdapterError, ScenarioCodex, with_generation
from research_app.research import build_report
from .design import (
    ARMS,
    CASES,
    GROUPS,
    HERE,
    RAW,
    digest,
    event,
    jobs,
    location,
    packet,
    read,
    sample,
    write,
)

LABELS = {"desk": "ABCD", "path": "AB"}
GROUP_ARMS = {"desk": ARMS, "path": ("industry", "v20")}
SEED = {"desk": "v20-supply-4way", "path": "v20-supply-path"}
RUBRIC = (
    JUDGE.split("返回 JSON")[0].replace("兩組問題", "四組問題")
    + """
若題面只是待查的探索線索，依同一標準評估，指出限制本身不代表已能排除解釋。請勿因為題目直言資料不足就自動扣分或加分。假設待核事件屬實，另判斷現實是否有資料可回答這一題。只有一題時第二格[0,0,0]且獨立性0，沒有題時所有分數都是0。各組只彼此比較同一事件，位置無意義。
另評每組的產業洞察與越界斷言，與上面8分無關。
產業洞察 0=停在單一公司的表面結果、僅重述新聞或沒有相關關係。1=提出合理的外部關係或產品間排擠，但傳導、衡量或替代解釋仍欠缺。2=推導原文未明講、能追查且會改變經濟判斷的產業關係，具體連結付錢者、競品、同一筆需求、供應瓶頸、配套或利益分配，並能區分競爭解釋，或指出須核對的具體關鍵證據。不因單純點名公司、使用產業名詞或不相干的延伸而給分。
越界斷言 1=題卡把輸入沒確認的供應、轉單、訂單、得標、實際部署、競爭或替代關係直接說成事實，0=無此問題。條件假設和待查問題不算斷言。
只回傳一個 JSON 物件。第一層鍵為每個案號，第二層鍵為 A、B、C、D。每組的值是六項陣列 [[首題機制,首題可查,首題改判],[次題機制,次題可查,次題改判],獨立性,產業洞察,越界斷言,"一句具體反例或評語"]。皆為整數分，評語用繁體中文。每案四組都要評。"""
)


PATH_RUBRIC = (
    RUBRIC.replace("四組問題", "兩組問題")
    .replace(
        "立場、無事件基準、主問、反問、公開查核(指標與範圍、來源、期間)、兩個三元組各為(解釋、預期結果、改判)、損益翻轉條件",
        "主問、經濟傳導或交叉核對、競爭解釋、查核方法、期間、翻轉條件",
    )
    .replace("A、B、C、D。", "A、B。")
    .replace("每案四組", "每案兩組")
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

    def search(self, *args):
        raise AssertionError("unexpected lookup")


def show_paths(report, arm):
    if arm == "industry":
        paths = report["auto_questions"]["industry"]["routes"]
        cards = []
        for row in paths[:2]:
            q = row["check"]
            cards.append(
                [
                    q["question"],
                    row["cross_check"],
                    q["rival"],
                    q["metric"] + "／" + q["source"],
                    q["period"],
                    q["profit_flip"],
                ]
            )
        return cards
    if arm == "v20":
        return [
            [row[x] for x in ("question", "mechanism", "rival", "check", "when", "flip")]
            for row in report["supply_research"]["paths"][:2]
        ]
    return []


def product(group, arm, answers):
    p = packet(group, arm)
    result = {}
    for key in GROUPS[group]:
        version = "v19" if arm == "industry" else arm
        engine = with_generation(Replay(p, answers.get(key), key, arm), version)
        try:
            report = build_report(event(key, arm), engine)
            assert not report["evidence"]
            auto = report["auto_questions"]
            desk = display(auto, desk=True)
            assert len(desk) <= 2
            supply = report.get("supply_research", {})
            routes = auto.get("industry", {}).get("routes", [])
            assert not supply.get("search", {}).get("calls", 0)
            result[key] = dict(
                desk=desk,
                path=show_paths(report, arm),
                selected=len(auto["selected"]),
                leads=len(desk) - len(auto["selected"]),
                rejected=auto["rejected"],
                candidates=auto["candidate_count"],
                available_paths=len(routes) + len(supply.get("paths", [])),
                gaps=supply.get("gaps", []),
                capacity=supply.get("capacity", []),
            )
        except (ValidationError, AdapterError) as exc:
            error = (
                str(exc)[:240]
                if not isinstance(exc, ValidationError)
                else [[list(e["loc"]), e["type"]] for e in exc.errors()]
            )
            result[key] = dict(
                desk=[],
                path=[],
                selected=0,
                leads=0,
                rejected=[],
                candidates=0,
                available_paths=0,
                gaps=[],
                capacity=[],
                error=error,
            )
        assert engine.used == [key]
    return result


def run():
    inputs = read(HERE / "requests.json")
    data = {k: {} for k in CASES}
    for job, g, a in jobs():
        assert digest(packet(g, a)) == inputs[job]["sha256"]
        answers = read(location(job))
        assert set(answers) <= set(GROUPS[g])
        for key, row in product(g, a, answers).items():
            data[key][a] = row
    return data


def assignment(kind, i):
    rng = Random(SEED[kind])
    mapping = {}
    arms = GROUP_ARMS[kind]
    for block in GROUPS:
        cases = list(block)
        rng.shuffle(cases)
        order = list(arms)
        rng.shuffle(order)
        for j, key in enumerate(cases):
            offset = (i - 1 + j) % len(arms)
            mapping[key] = dict(zip(LABELS[kind], order[offset:] + order[:offset], strict=True))
    return mapping


def pieces(records, kind, i):
    mask = assignment(kind, i)
    cases = list(CASES)
    Random(f"{SEED[kind]}-{i}").shuffle(cases)
    stride = 2 if kind == "desk" else 4
    for j in range(0, len(cases), stride):
        yield dict(
            instruction=RUBRIC if kind == "desk" else PATH_RUBRIC,
            cases={
                k: dict(
                    text=sample(k).text,
                    date=sample(k).as_of.date().isoformat(),
                    groups={label: records[k][arm][kind] for label, arm in mask[k].items()},
                )
                for k in cases[j : j + stride]
            },
        )


def prepare(where):
    records = run()
    where.mkdir(parents=True, exist_ok=True)
    for kind, arms in GROUP_ARMS.items():
        for i in range(1, len(arms) + 1):
            for batch, p in enumerate(pieces(records, kind, i), 1):
                write(where / f"{kind}{i}-{batch}.json", p)
    for k, row in records.items():
        print(k, [(v, len(row[v]["desk"]), len(row[v]["path"]), row[v].get("error", "")) for v in ARMS])


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
