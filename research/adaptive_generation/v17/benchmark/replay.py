"""Offline replay of the three stance sections and preparation of blinded panels."""

from pathlib import Path
from types import SimpleNamespace
import sys

from research_app.adapters import ScenarioCodex, with_generation
from research_app.competing import DRAFT, REVIEW, CrossReview, unsupported
from research_app.hypothesis_shortlist import build_shortlist
from research_app.research import build_context, build_report, company_key
from research_app.scenario_research import ScenarioCase, StanceCases, verify_stance_cases
from .design import (
    EVENTS,
    FIELDS,
    SIDES,
    VERSIONS,
    event_for,
    facts,
    load,
    mapping,
    packet,
    response,
    review_input,
    write,
)

AUDIT = (
    "keep",
    "axis",
    "issues",
    "reason",
    "patches",
    "rival",
    "discriminator",
    "flip",
    "check_now",
    "proxy",
    "test",
)


def decision(s, row):
    r = dict(zip(AUDIT, row, strict=True))
    r["patches"] = [{"field": k, "value": v} for k, v in r["patches"].items()]
    return dict(stance=s, **r)


class Replay(ScenarioCodex):
    def __init__(self, k, inputs):
        self.identity = dict(mode="codex", prompt_version=12, model="dev12-stance-replay")
        self.k, self.inputs = k, inputs
        self.calls = []

    def _generate(self, schema, instruction, data):
        assert all(data[key] == value for key, value in packet(self.k).items())
        side = data.get("stance")
        self.calls.append(side or "review")
        if side:
            assert instruction == DRAFT
            return schema.model_validate(response(self.k, load(side)[self.k]))
        assert instruction == REVIEW and schema is CrossReview
        for field in ("drafts", "flagged_numbers"):
            assert data[field] == self.inputs[field]
        return schema(
            target=data["target"],
            items=[decision(s, r) for s, r in load("review")[self.k].items()],
            supply_chain=[],
            trade_opportunities=[],
            business_linkages=[],
            business_linkage_gap="未評估其他欄位",
        )


def ordered(shortlist):
    index = {c["id"]: c["stance"] for c in shortlist["candidates"]}
    return [index[i] for i in shortlist["selected_ids"]]


def earlier(k, arm, raw):
    rep = build_context(event_for(k))
    groups = [
        StanceCases(stance=s, cases=[r["case"]] if r["case"] else [], evidence_gap=r["gap"])
        for s, r in raw.items()
    ]
    rep["stance_cases"] = verify_stance_cases(
        SimpleNamespace(stance_cases=groups), rep, rep["evidence"], company_key
    )
    orders = {}
    for v in VERSIONS[:2]:
        rep["adapter"] = {"prompt_version": int(v[1:])}
        shortlist = build_shortlist(rep)
        orders[v] = ordered(shortlist)
    return rep, orders[arm], orders


def cards(rep):
    return {g["stance"]: g["cases"][0] for g in rep["stance_cases"] if g["cases"]}


def size(row):
    return sum(len(x) if isinstance(x, str) else sum(map(len, x)) for x in (row[f] for f in FIELDS))


def flags(k, rows):
    return {
        s: nums
        for s, card in rows.items()
        if (nums := unsupported(ScenarioCase(**card), {"S:1": facts(k)[-1]}, packet(k)))
    }


def run():
    auditor = review_input()["inputs"]
    answers = {}
    for k in EVENTS:
        answers[k] = {}
        for a in VERSIONS:
            rows = load(a)[k] if a != "v17" else {s: load(s)[k] for s in SIDES}
            assert set(rows) == set(SIDES)
            raw = {s: response(k, rows[s]) for s in SIDES}
            drafts = {s: r["case"] for s, r in raw.items() if r["case"]}
            checks = {}
            if a == "v17":
                engine = with_generation(Replay(k, auditor[k]), a)
                rep = build_report(event_for(k), engine)
                audit = rep["competition"]
                assert audit["drafts"] == drafts and not audit["errors"]
                assert engine.calls == [*SIDES, "review"]
                order = ordered(rep["hypothesis_shortlist"])
                review = audit["review"]
                checks = dict(
                    critic_dropped=[s for s in drafts if s in review and not review[s]["keep"]],
                    missing_review=[s for s in drafts if s not in review],
                    gate_dropped=[
                        s for s in drafts if s in review and review[s]["keep"] and s not in cards(rep)
                    ],
                    gaps=audit["gaps"],
                    repaired=[s for s in cards(rep) if drafts[s] != cards(rep)[s]],
                    tests=[s for s in cards(rep) if review[s]["test"] is not None],
                )
            else:
                rep, order, selectors = earlier(k, a, raw)
                checks["selectors"] = selectors
            valid = cards(rep)
            assert len(set(order)) == len(order) and set(order) <= set(valid)
            answers[k][a] = dict(
                draft_lengths={s: size(r) for s, r in drafts.items()},
                lengths={s: size(r) for s, r in valid.items()},
                flags_before=flags(k, drafts),
                flags_after=flags(k, valid),
                selected=order,
                retained=valid,
                **checks,
            )
    return answers


JUDGE = """請獨立盲評六案，每案 A/B/C 各列最多兩條已排序假說。每案只有一小時可研究，依公告截點及未來180日判斷營運，禁止使用外部資訊或已知事後結果。以查核價值為準，不獎勵字數、複雜度、單純方向偏好或出現數字。可平手。若沒有首條，首條三項皆零。若缺第二條，獨立性為零，其他項仍按實質品質評。各案資料依序為公司、起訖日及公告。卡片為 [立場,標題,驅動,條件,機制,財務指標,方向,量級依據或缺口,基準,公開指標,公開來源,觀察期間,預測,反證]。
對每組先只評第一張，依序評三項。再對整組依序評四項。每項用整數：0 不可用或嚴重缺陷，1 有價值但有重要缺口，2 有力。
一、營運及損益機制。能否以價、量、成本等相對基準推導獲利，缺口是否誠實。
二、公開可查性。所需欄位和期間能否在期限內用公開資料合理取得。須公司特別自願拆分才成立者不得滿分。
三、同口徑可否證。比較對象、方向及期間明確，反證真的相反，識別代理混淆，不以未公布為反證。
四、兩條機制獨立且能以觀察區分。只改方向或重複同一門檻不得滿分。
只回傳一個 JSON 物件，以案號為鍵，各案以 A/B/C 為鍵，值為 [[首條損益,可查,否證],[整組損益,可查,否證,獨立區分],一個針對該組得失的短理由字串]。三組都要評。"""


def displayed(record):
    return [[s, *[record["retained"][s][f] for f in FIELDS]] for s in record["selected"][:2]]


def panel(answers, i):
    seq = EVENTS[2 * i :] + EVENTS[: 2 * i]
    return dict(
        instruction=JUDGE,
        cases={
            k: dict(
                facts=facts(k),
                groups={letter: displayed(answers[k][a]) for letter, a in mapping(i, k).items()},
            )
            for k in seq
        },
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    answers = run()
    for i in range(3):
        write(out / f"in{7 + i}.json", panel(answers, i))
