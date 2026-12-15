"""Replay isolated completions through product code, then mask the three arms."""

from pathlib import Path
from random import Random
import sys

from pydantic import ValidationError

from research_app.auto_intake import to_event
from research_app import economic_selection as es, supply_research
from research.adaptive_generation.v19.panels import JUDGE, display
from research_app.adapters import AdapterError, ScenarioCodex, with_generation
from research_app.research import build_report
from .design import ARMS, CASES, GROUPS, HERE, RAW, digest, request, read, sample, write

LABELS = "ABC"
RATERS = (1, 2, 3)
RUBRIC = (
    JUDGE.split("返回 JSON")[0].replace("兩組問題", "三組問題")
    + """
若題面只是待查的探索線索，依同一標準評估，指出限制本身不代表已能排除解釋。請勿因為題目直言資料不足就自動扣分或加分。假設待核事件屬實，另判斷現實是否有資料可回答這一題。只有一題時第二格[0,0,0]且獨立性0，沒有題時所有分數都是0。各組只彼此比較同一事件，位置無意義。
另評每組的產業洞察與越界斷言，與上面8分無關。
產業洞察 0=停在單一公司的表面結果、僅重述新聞或沒有相關關係。1=提出合理的外部關係或產品間排擠，但傳導、衡量或替代解釋仍欠缺。2=推導原文未明講、能追查且會改變經濟判斷的產業關係，具體連結付錢者、競品、同一筆需求、供應瓶頸、配套或利益分配，並能區分競爭解釋，或指出須核對的具體關鍵證據。不因單純點名公司、使用產業名詞或不相干的延伸而給分。
越界斷言 1=題卡把輸入沒確認的供應、轉單、訂單、得標、實際部署、競爭或替代關係直接說成事實，0=無此問題。條件假設和待查問題不算斷言。
每案的 cards 列出不重複的題卡，groups 列出各組採用的題卡代碼。同一張卡只評一次。空位由程式補零，不要替缺題造卡。相同兩題若順序顛倒仍視為同一組，所以重複組只顯示一次。依照實際出現的代碼給分，不要自行補其他代碼。
只回傳一個 JSON 物件。第一層鍵為每個案號，每個案號下只有兩個鍵，cards 以題卡代碼為鍵，值為三個整數的陣列 [機制,可查,改判]。groups 以畫面實際列出的組別代碼為鍵，值為四項陣列 [獨立性,產業洞察,越界斷言,"一句具體反例或理由"]。不足兩題時獨立性填0，空組三項都填0。理由用繁體中文。"""
)


class Replay(ScenarioCodex):
    def __init__(self, p, key, answer):
        self.identity = dict(mode="codex", model="isolated-response", prompt_version=12)
        self.p, self.key, self.answer, self.calls = p, key, answer, 0

    def _generate(self, schema, instruction, data):
        self.calls += 1
        assert self.p["instruction"] == instruction and self.p["data"][self.key] == data
        assert self.p["response_schema"] == schema.model_json_schema()
        return schema.model_validate(self.answer)

    def search(self, *args):
        raise AssertionError("unexpected search")


def replay(p, case, answer, enabled):
    engine = with_generation(Replay(p, case, answer), "v20")
    event = to_event(sample(case).model_copy(update={"economic_selection": enabled}))
    report = build_report(event, engine)
    assert engine.calls == 1 and not report["evidence"] and not report["supply_research"]["search"]["calls"]
    return report


def first_fit(base, answer, data):
    batch = supply_research.SupplyBatch.model_validate(answer)
    paths = supply_research.attach({}, data, batch, 2)
    # The generation wrapper asks for two candidates but up to four are valid. Recover every lead.
    from research_app import auto_questions
    from unittest.mock import patch

    def first(selected, pending, screened, limit, data, rejected):
        seen = set()
        picks = []
        for item in es.pool(selected, pending, screened, data, rejected):
            if len(picks) == limit - len(selected):
                break
            tags = es._tags(item["lead"], path="path" in item)
            if not tags & seen:
                seen.update(tags)
                picks.append(item)
        return picks, {}

    with patch.object(es, "allocate", first):
        auto = auto_questions.compile_batch(batch, data, 2, screened_paths=paths)
    assert auto["selected"] == base["selected"]
    return auto


def run():
    inputs = read(HERE / "requests.json")
    out = {}
    for i, group in enumerate(GROUPS):
        p = request(i)
        assert digest(p) == inputs[str(i + 1)]["sha256"]
        answers = read(RAW / f"a{i+1}.json")
        assert set(answers) <= set(group)
        for case in group:
            answer = answers.get(case)
            try:
                base = replay(p, case, answer, False)
            except (ValidationError, AdapterError) as e:
                empty = dict(selected=[], pending=[], rejected=[], candidate_count=0, error=str(e)[:250])
                out[case] = {a: empty for a in ARMS}
                continue
            trial = replay(p, case, answer, True)
            assert trial["supply_research"] == base["supply_research"]
            a, b = base["auto_questions"], trial["auto_questions"]
            assert a["selected"] == b["selected"] and a["action"] == b["action"]
            assert trial["perspective_questions"] == base["perspective_questions"]
            out[case] = dict(v20=a, first=first_fit(a, answer, p["data"][case]), economic=b)
            assert all(len(display(x, True)) <= 2 for x in out[case].values())
    return out


def assignment(i):
    """Rotations within case and a balanced Latin design across the twelve cases."""
    rng = Random("v20-economic-selection-1")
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


def masked(records, i, case):
    rng = Random(f"panels-{i}-{case}")
    cards = {a: display(r, True) for a, r in records[case].items()}
    pool = {digest(q): q for group in cards.values() for q in group}
    ids = sorted(pool)
    rng.shuffle(ids)
    code = {h: f"q{n}" for n, h in enumerate(ids, 1)}
    groups = {}
    aliases = {}
    for label, arm in assignment(i)[case].items():
        keys = sorted(code[digest(q)] for q in cards[arm])
        alias = next((c for c, v in groups.items() if keys == v), label)
        aliases[label] = alias
        groups[alias] = keys
    return (
        dict(
            text=sample(case).text,
            date=sample(case).as_of.date().isoformat(),
            cards={code[h]: pool[h] for h in ids},
            groups=groups,
        ),
        aliases,
    )


def pieces(records, i):
    keys = list(CASES)
    Random(f"v20-order-{i}").shuffle(keys)
    return [
        dict(instruction=RUBRIC, cases={k: masked(records, i, k)[0] for k in keys[j : j + 4]})
        for j in range(0, 12, 4)
    ]


def prepare(where):
    records = run()
    where.mkdir(parents=True, exist_ok=True)
    for i in RATERS:
        for n, p in enumerate(pieces(records, i), 1):
            write(where / f"j{i}-{n}.json", p)
    for key, row in records.items():
        print(key, [len(display(r, True)) for r in row.values()], row["v20"].get("error", ""))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
