"""Generate isolated input packets using only the archived disclosures and app prompts."""

import json
from pathlib import Path
from random import Random
import sys

from research.adaptive_generation.replay import event_for
from research_app.adapters import V16_EXTRA
from research_app.competing import DRAFT, REVIEW, unsupported
from research_app.research import build_context
from research_app.scenario_research import (
    STANCE_LABELS,
    ScenarioResearchGeneration,
    ScenarioCase,
)

HERE = Path(__file__).resolve().parent
EVENTS = tuple(f"D{i:02}" for i in range(2, 13, 2))
VERSIONS = ("v12", "v16", "v17")
SIDES = tuple(STANCE_LABELS)
FIELDS = list(ScenarioCase.model_fields)[:-1]
FIELDS.remove("review_by")
TASK = """你是事件研究員，使用此檔所列資料獨立作答。六案各自只用該案唯一公告 S:1，禁止外部資料、其他案件的證據、事後知識及捏造數字。研究問題為未來180天，哪些假說最值得花一小時查核、能改變對該公司營運的判斷？各立場至多一條，查核日期固定為各案截止日，引用固定 S:1，這兩欄由系統加入。預測須明列同口徑比較與方向，未公布不等於反證。只需完成情境部分。
用以下縮寫格式輸出卡，每條卡為 JSON 陣列，依序為 [標題,驅動,[一至三個條件],營運獲利機制,財務指標,方向,量級依據或缺口,無事件基準,公開指標,公開來源,觀察期間,可查驗預測,同口徑反證]。每項必填、繁體中文、勿空白，方向固定為 up/down/flat/unknown 其中一字。每張卡所有字串合計不超過180字元。若無法提出有根據的假說，以一個字串說明缺口代替整張卡。只用緊湊的 JSON，不寫分析。"""


def load(name):
    return json.loads((HERE / "raw" / (name + ".json")).read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def packet(key):
    ctx = build_context(event_for(key), None)
    assert len(ctx["evidence"]) == 1 and ctx["evidence"][0]["id"] == "S:1"
    return {k: ctx[k] for k in ("target", "as_of", "horizon", "evidence")}


def facts(key):
    p = packet(key)
    return [p["target"], p["as_of"][:10], p["horizon"], p["evidence"][0]["quote"]]


def generation(name):
    if name in VERSIONS[:2]:
        ext = ScenarioResearchGeneration.hypothesis_extension.split("Also generate the stance_cases")[1]
        wording = "Generate the stance_cases" + ext + ("\n" + V16_EXTRA if name == "v16" else "")
        fmt = "本題每立場最多一條。輸出物件以案號為鍵，各案值是四個鍵 bull/base/bear/wait 及其卡或缺口，四立場都要有。"
    else:
        assert name in SIDES
        wording = DRAFT
        fmt = f"本題六案都只處理 {name} 立場。輸出物件以案號為鍵，各案值直接給一張卡陣列或缺口字串。"
    return dict(task=TASK, instruction=wording, format=fmt, inputs={k: facts(k) for k in EVENTS})


def response(key, row):
    if isinstance(row, str):
        return dict(case=None, gap=row)
    case = ScenarioCase(
        **dict(zip(FIELDS, row, strict=True)), review_by=packet(key)["horizon"], evidence_ids=["S:1"]
    )
    return dict(case=case.model_dump(mode="json"), gap=None)


def review_input():
    rows = {}
    for k in EVENTS:
        drafts = {s: response(k, load(s)[k])["case"] for s in SIDES}
        drafts = {s: r for s, r in drafts.items() if r}
        p = packet(k)
        sources = {"S:1": facts(k)[-1]}
        flags = {s: unsupported(ScenarioCase(**r), sources, p) for s, r in drafts.items()}
        rows[k] = dict(facts=facts(k), drafts=drafts, flagged_numbers=flags)
    return dict(
        instruction=REVIEW,
        task="""只看各案公告 S:1，六案各自獨立，不能使用未來結果或外部資訊。每案期間從截點到列示截止日。只評情境，略去供應鏈、交易機會及連動。只能輸出一個 JSON 物件，以案號為鍵，每案值為物件，以非空草稿的 stance (bull/base/bear/wait) 為鍵。每個值使用固定長度陣列 [keep布林,axis字串,issues字串陣列,reason字串,patches物件,rival字串,discriminator字串,flip字串,check_now字串,proxy布林,test]。axis 限 price/volume/mix/unit_cost/fixed_cost/timing/financing/other。issues 用指令列出的英文代碼。patches 為欄名到替換字串的映射，無需修補填 {}，只能修 title/driver/mechanism/financial_metric/scale_basis_or_gap/baseline/public_metric/public_source/observation_period/prediction/falsifier。test 不適用填 null，否則給 {"op":"gt或lt或ge或le或eq","threshold":"數值字串","unit":"單位"}。所有說明必填且簡練，單欄約二十五字，維持卡片一百八十字上限。退回也要寫全。""",
        inputs=rows,
    )


def mapping(index, k):
    versions = list(VERSIONS)
    Random("benchmark17-" + k).shuffle(versions)
    return dict(zip("ABC", versions[index:] + versions[:index], strict=True))


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(exist_ok=True, parents=True)
    if sys.argv[1] == "draft":
        for i, role in enumerate((*VERSIONS[:2], *SIDES)):
            write(out / f"in{i}.json", generation(role))
    elif sys.argv[1] == "review":
        write(out / "in6.json", review_input())
    else:
        raise ValueError(sys.argv[1])
