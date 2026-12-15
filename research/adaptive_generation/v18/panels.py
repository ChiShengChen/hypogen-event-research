"""Blind only the final questions. Preserve every abstention, arm and raw response."""

import sys
from pathlib import Path
from pydantic import ValidationError
from .design import (
    ARMS,
    CASES,
    Frozen,
    PerspectiveBatch,
    build_report,
    event_for,
    load,
    mapping,
    packet,
    validate_perspectives,
    with_generation,
    write,
)


def common(record):
    check = record["check"]
    return [
        record["stance"],
        record["premise"],
        record["question"],
        record["counter_question"],
        check["source"],
        check["metric"],
        check["period"],
        *[[r[k] for k in ("explanation", "expected", "update")] for r in record["expectations"]],
    ]


def unpack(answer):
    def parse(row):
        stance, premise, question, counter, source, metric, period, h1, h2, ids = row
        return dict(
            stance=stance,
            premise=premise,
            question=question,
            counter_question=counter,
            check=dict(metric=metric, source=source, period=period),
            evidence_ids=ids,
            expectations=[
                dict(zip(("explanation", "expected", "update"), h, strict=True)) for h in [h1, h2]
            ],
        )

    return PerspectiveBatch(groups=[parse(row) for row in answer])


def replay(k, arm):
    answer = load(arm)[k]
    if arm == "v18":
        eng = with_generation(Frozen(k, answer), arm)
        event = event_for(k).model_copy(update={"perspective_count": 2})
        report = build_report(event, eng)
        assert len(eng.seen) == 6
        assert eng.seen[-1] | {"candidate_limit": 2} == packet(k, arm)
        assert len(answer["candidates"]) <= 2
        return report["perspective_questions"], report["auto_questions"]["rejected"]
    batch = unpack(answer)
    validate_perspectives(batch, packet(k, arm))
    return batch.model_dump()["groups"], []


def run():
    results = {}
    for k in CASES:
        results[k] = {}
        for a in ARMS:
            try:
                rows, rejected = replay(k, a)
            except (ValidationError, ValueError) as e:
                rows, rejected = [], [{"reason": str(e)}]
            results[k][a] = dict(cards=[common(r) for r in rows], rejected=rejected)
    return results


JUDGE = """盲評。你是只有一小時查核的研究員，請在公告當時評估五組問題。只用所附公告，禁止外部資料及事後結果。每案五組依序展示至多兩條，每條為[立場、前提、主問、反問、來源、指標及範圍、觀察期間、兩個三元組各自列出解釋、預期觀察、如何更新]。句子長、語氣、術語與數字多寡不加分。可同分。
每案每組依下列四項各給整數0/1/2分，0為缺失或重大錯誤，1有用但局限明顯，2具體可信。
一、獲利機制。能用價量成本或其他營運變化相對無事件基準推到利潤或估值。
二、公開可查性。當下或期限內能否查到所需欄位，依賴公司未必披露的細分資料不得滿分。
三、改判與可否證。相同口徑指標是否讓解釋產生互斥觀察，結果能否改變判斷。未披露不等於反證，代理指標須辨識限制。
四、兩題是否有獨立機制和增量價值。重複詢問同一個驅動或只換方向不給滿分。
若只一題，第四項為零。空組四項皆零。各案各組都要評，輸出 JSON 物件以案號為鍵，各案以 A/B/C/D/E 為鍵，值為 [損益分,可查分,改判分,獨立分,簡短的該組理由字串]。"""


def panel(results, i):
    offset = i % len(CASES)
    out = {}
    for k in CASES[offset:] + CASES[:offset]:
        p = packet(k, "v12")
        out[k] = dict(
            issuer=p["target"],
            date=p["as_of"][:10],
            horizon=p["horizon"],
            quote=p["evidence"][0]["quote"],
            groups={label: results[k][arm]["cards"] for label, arm in mapping(k, i).items()},
        )
    return dict(instruction=JUDGE, cases=out)


if __name__ == "__main__":
    data = run()
    for i in range(5):
        write(Path(sys.argv[1]) / f"in{5+i}.json", panel(data, i))
    for k, arms in data.items():
        print(k, {a: len(g["cards"]) for a, g in arms.items()})
        for a, g in arms.items():
            if g["rejected"]:
                print(a, g["rejected"])
