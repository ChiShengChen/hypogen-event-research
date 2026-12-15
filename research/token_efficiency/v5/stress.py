"""Synthetic paired paraphrases. Each last row contains a fact needed by the question."""
import json

from research_app.competing import STANCE_LABELS
from research_app.stance_evidence import route
from research_app.token_efficiency import V4, V5

PAIRS = [
    ("本季如何決定產品價格？", "本季單價按銅價連動。", "每件收費按銅價連動。"),
    ("本季的交付是否延後？", "交付日已移至明年。", "買方收貨日已移至明年。"),
    ("哪項製程限制產能？", "封裝線是產能瓶頸。", "全廠吞吐量受限於封裝線。"),
    ("進口許可是否到期？", "進口許可月底失效。", "通關文件月底失效。"),
]
COMMON = ["去年同期毛利率 20%。", "年度訂單需求回升。", "運費上漲有下滑風險。", "下週公告進度。",
          "公司更換標誌。", "總部搬遷。", "展會結束。"]


def run():
    results = []
    for question, direct, indirect in PAIRS:
        for wording, fact in (("direct", direct), ("paraphrase", indirect)):
            packet = dict(event_text=question, evidence=[
                dict(id=str(i), quote=q, document_id=f"report-{i}", source=f"issuer-{i}") for i, q in enumerate([*COMMON, fact])])
            result = dict(question=question, wording=wording, fact=fact)
            for version in (V4, V5):
                _, audits, _ = route(packet, STANCE_LABELS, {"token_efficiency": version})
                result[version] = sum(str(len(COMMON)) in a["included"] for a in audits.values())
            results.append(result)
    return results


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
