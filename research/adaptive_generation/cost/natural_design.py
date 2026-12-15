"""Independent compact hypothesis intervention. Only prior records are read."""

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PACKETS = {
    "A": [(0, "V"), (1, "C"), (2, "V"), (3, "C")],
    "B": [(0, "C"), (1, "V"), (2, "C"), (3, "V")],
    "C": [(4, "C"), (5, "V"), (6, "C"), (7, "V")],
    "D": [(4, "V"), (5, "C"), (6, "V"), (7, "C")],
}
COMMON = """你是獨立研究員。禁止使用工具、檔案、外部資料或事後知識。四案互不相關，不猜公司。每案三列依序上年Q1、上年Q2、本年Q1。欄位依序總營收r、客運p、費用c、燃油f、旅客里程m、座位里程s。僅根據這些數字預測今年Q2相對去年Q2。每案產生一條能被下一份季報推翻的具體營運假說。單位營業利益為 (r-c)/s=Y*L+N-U-F，Y=p/m票價收益，L=m/s載客率，N=(r-p)/s非客運，U=(c-f)/s非燃油費用，F=f/s燃油。五選一預測絕對貢獻最大的驅動項及該指標本身的同比升降。Y與L貢獻各為自身變化乘另一項兩期平均。檢查一個本期原始欄位成本為1，去年資料免費。預算為2。每題依題末個別指示獨立作答。僅回JSON陣列，每列為[題號,指標字母,指標升降+或-,單位營業利益升降+或-,繁中機制與反證]，最後字串最多85字元。"""
BASE = "先比較競爭解釋，從量價或成本推導損益，選能區分解釋且影響最大的假說，寫明反證。"
EXTRA = "先數驗證該指標需查幾欄。超過預算就改挑預算內預期貢獻最大的機制。"


def inputs():
    return json.loads((REPO / "benchmarks/airline_inputs_2025.json").read_text())


def packet(key):
    lines = [COMMON]
    for index, arm in PACKETS[key]:
        event = inputs()[index]
        rows = [",".join(str(event[period][k]) for k in ("total", "passenger", "cost", "fuel", "rpm", "asm"))
                for period in ("q1_prior", "q2_prior", "q1")]
        lines.append(f"{index+1} " + " / ".join(rows) + " " + BASE + (EXTRA if arm == "C" else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    for key in PACKETS:
        print(key, packet(key))
