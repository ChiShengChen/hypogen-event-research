"""Render the onsemi example through deep_brief. The text was written by Claude Opus 5.6 in a chat session on
2026-12-22 with the page open; the estimates were added the same day. It shows the format and the audit. It is not a blind-test output."""
from pathlib import Path
import json, sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from research_app import deep_brief  # noqa: E402

URL = "https://investor.onsemi.com/news-releases/news-release-details/onsemi-reports-third-quarter-2026-results"
QUOTES = """Revenue (GAAP): $1,722.3 million in Q3 2026; $1,603.5 million in Q2 2026; $1,550.9 million in Q3 2025
PSG revenue: $889.9 million in Q3 2026; $829.0 million in Q2 2026; $737.6 million in Q3 2025
AMG revenue: $597.3 million in Q3 2026; $545.7 million in Q2 2026; $583.3 million in Q3 2025
ISG revenue: $235.1 million in Q3 2026; $228.8 million in Q2 2026; $230.0 million in Q3 2025
Gross margin (GAAP): 41.4% in Q3 2026; 38.4% in Q2 2026; 37.9% in Q3 2025
Gross margin (non-GAAP): 41.2% in Q3 2026; 39.3% in Q2 2026; 38.0% in Q3 2025
Total operating expenses (GAAP): $334.7 million in Q3 2026; $357.7 million in Q2 2026; $322.8 million in Q3 2025
Restructuring, asset impairments and other: $4.6 million in Q3 2026; $41.2 million in Q2 2026; $19.6 million in Q3 2025; $375.1 million in nine months 2026
Operating income (GAAP): $378.3 million in Q3 2026; $264.4 million in Q3 2025
Other income, net: $21.0 million in Q3 2026; $8.6 million in Q3 2025
Income tax provision: $84.9 million in Q3 2026; $17.7 million in Q3 2025
Net income attributable to the company (GAAP): $313.9 million in Q3 2026; $255.0 million in Q3 2025
Inventories: $2,069.7 million at October 2, 2026; $2,047.5 million at July 3, 2026; $1,989.6 million at December 31, 2025
Capital expenditures: $27.8 million in Q3 2026; $46.3 million in Q3 2025
AI data center revenue growth stated by the CEO: 39% sequentially and 175% year over year; no dollar figure
Revenue outlook: $1,715 million to $1,815 million in Q4 2026
Gross margin outlook (GAAP): 41.4% to 43.4% in Q4 2026
Operating expense outlook (GAAP): $331 million to $346 million in Q4 2026
Other income and expense outlook, net: ($27) million in Q4 2026
Diluted EPS outlook (GAAP): $0.88 to $1.00 in Q4 2026; diluted shares 397 million""".splitlines()

BRIEF = {
"question": "onsemi 這一季的毛利率跳升，是需求帶動的產能利用率改善，還是折舊下降與存貨吸收固定成本的會計結果？前者可以延續到 2027 年，後者會在幾季內見頂。第二個問題更急：第四季 EPS 指引的升幅，有多少來自本業？",
"facts": """**毛利增得比營收該有的多。**【計算】第三季 GAAP 毛利約 1,722.3 × 41.4% ＝ 713.0 百萬美元，去年同期約 1,550.9 × 37.9% ＝ 587.8 百萬美元，增加約 125.2 百萬美元 [E1][E5]。
【計算】營收只增加 171.4 百萬美元，增量毛利率約 73%。

**一次性低基期幾乎可以排除。**改用非 GAAP 毛利率 41.2% 對 38.0% [E6]。
【計算】毛利增額約 120.3 百萬美元，增量毛利率仍約 70%。特殊項目只解釋其中約 5 百萬美元。

**季增不是只靠 PSG。**
【計算】第三季營收季增 118.8 百萬美元，其中 PSG 60.9 百萬美元、AMG 51.6 百萬美元、ISG 6.3 百萬美元；AMG 季增 9.5%，比 PSG 的 7.3% 還快 [E2][E3][E4]。只看年增會得到「PSG 獨撐」的錯覺。

**營業費用的底層增速較高。**
【計算】GAAP 營業費用年增 3.7%；扣掉重組減損後，由 303.2 百萬美元增為 330.1 百萬美元，年增 8.9% [E7][E8]。

**第四季 EPS 指引靠稅率。**
【計算】取各項中點：營收 1,765 百萬美元 × 毛利率 42.4% ＝ 毛利 748.4 百萬美元，減營業費用 338.5 百萬美元，得營業利益 409.9 百萬美元 [E16][E17][E18]。
【計算】若表中的（27）代表淨收益，稅前約 436.9 百萬美元；EPS 中點 0.94 美元 × 397 百萬股 ＝ 373.2 百萬美元，隱含稅率約 14.6% [E19][E20]。
【計算】第三季稅率為 84.9 ÷ 399.3 ＝ 21.3% [E9][E10][E11]。若第四季維持這個稅率，EPS 約 0.87 美元，低於指引下緣。""",
"estimates": [
 {"name": "減損壓低折舊後，每季毛利率被墊高的幅度", "unit": "個百分點", "formula": "(A-B-C)*D/100/L/4/R*100",
  "disclosed": [
   {"key": "A", "name": "前九個月重組與減損", "value": 375.1, "unit": "百萬美元", "evidence_id": "E8", "quote": "$375.1 million in nine months 2026"},
   {"key": "B", "name": "其中第二季", "value": 41.2, "unit": "百萬美元", "evidence_id": "E8", "quote": "$41.2 million in Q2 2026"},
   {"key": "C", "name": "其中第三季", "value": 4.6, "unit": "百萬美元", "evidence_id": "E8", "quote": "$4.6 million in Q3 2026"},
   {"key": "R", "name": "第三季營收", "value": 1722.3, "unit": "百萬美元", "evidence_id": "E1", "quote": "$1,722.3 million in Q3 2026"}],
  "assumed": [
   {"key": "D", "name": "第一季減損中屬於可折舊設備的比例", "low": 30, "mid": 60, "high": 100, "unit": "%",
    "reason": "這一項還含遣散費與無形資產，比例未揭露；高值是全部都算設備。", "replace_with": "10-Q 重組與減損附註的分項"},
   {"key": "L", "name": "剩餘折舊年限", "low": 10, "mid": 8, "high": 5, "unit": "年",
    "reason": "一般設備年限的粗估。", "replace_with": "10-Q 或年報的折舊政策與減損附註"}],
  "threshold": 1, "threshold_basis": "同期 GAAP 毛利率年增 3.5 個百分點 [E5] 的約三成。不到這個比例，就不算主因。",
  "if_above": "折舊下降足以列為毛利率跳升的主因。", "if_below": "折舊只是配角，主因仍是利用率與產品組合。"},
 {"name": "營收退回第二季水準時，季毛利減少的金額", "unit": "百萬美元", "formula": "(A-B)*M/100",
  "disclosed": [
   {"key": "A", "name": "第三季營收", "value": 1722.3, "unit": "百萬美元", "evidence_id": "E1", "quote": "$1,722.3 million in Q3 2026"},
   {"key": "B", "name": "第二季營收", "value": 1603.5, "unit": "百萬美元", "evidence_id": "E1", "quote": "$1,603.5 million in Q2 2026"}],
  "assumed": [
   {"key": "M", "name": "減量毛利率", "low": 50, "mid": 70, "high": 75, "unit": "%",
    "reason": "取自本季非 GAAP 增量毛利率約七成，假設槓桿上下對稱。", "replace_with": "上一輪衰退期各季的營收與毛利"}],
  "threshold": 35.3, "threshold_basis": "第四季毛利率指引上下緣差 2.0 個百分點 [E17]，乘上營收指引中點 1,765 百萬美元 [E16]。",
  "if_above": "一次補庫存回吐，就足以讓毛利跌出指引的寬度。", "if_below": "回吐的影響還在指引寬度之內。"},
 {"name": "同一情況下的季毛利率", "unit": "%", "formula": "(A*G/100-(A-B)*M/100)/B*100",
  "disclosed": [
   {"key": "A", "name": "第三季營收", "value": 1722.3, "unit": "百萬美元", "evidence_id": "E1", "quote": "$1,722.3 million in Q3 2026"},
   {"key": "B", "name": "第二季營收", "value": 1603.5, "unit": "百萬美元", "evidence_id": "E1", "quote": "$1,603.5 million in Q2 2026"},
   {"key": "G", "name": "第三季 GAAP 毛利率", "value": 41.4, "unit": "%", "evidence_id": "E5", "quote": "41.4% in Q3 2026"}],
  "assumed": [
   {"key": "M", "name": "減量毛利率", "low": 50, "mid": 70, "high": 75, "unit": "%", "reason": "同 S2。", "replace_with": "同 S2"}],
  "threshold": 41.4, "threshold_basis": "第四季 GAAP 毛利率指引下緣 [E17]。",
  "if_above": "改善不靠利用率，劇本三的傳導不成立。", "if_below": "營收一退回第二季水準，毛利率就守不住指引下緣。"},
 {"name": "第四季 EPS 隨稅率變動的水準", "unit": "美元", "formula": "((A+B)/2*(C+D)/2/100-(F+G)/2+I)*(1-T/100)/N",
  "disclosed": [
   {"key": "A", "name": "營收指引下緣", "value": 1715, "unit": "百萬美元", "evidence_id": "E16", "quote": "$1,715 million to $1,815 million in Q4 2026"},
   {"key": "B", "name": "營收指引上緣", "value": 1815, "unit": "百萬美元", "evidence_id": "E16", "quote": "$1,715 million to $1,815 million in Q4 2026"},
   {"key": "C", "name": "毛利率指引下緣", "value": 41.4, "unit": "%", "evidence_id": "E17", "quote": "41.4% to 43.4% in Q4 2026"},
   {"key": "D", "name": "毛利率指引上緣", "value": 43.4, "unit": "%", "evidence_id": "E17", "quote": "41.4% to 43.4% in Q4 2026"},
   {"key": "F", "name": "營業費用指引下緣", "value": 331, "unit": "百萬美元", "evidence_id": "E18", "quote": "$331 million to $346 million in Q4 2026"},
   {"key": "G", "name": "營業費用指引上緣", "value": 346, "unit": "百萬美元", "evidence_id": "E18", "quote": "$331 million to $346 million in Q4 2026"},
   {"key": "I", "name": "業外淨收益指引", "value": 27, "unit": "百萬美元", "evidence_id": "E19", "quote": "($27) million in Q4 2026"},
   {"key": "N", "name": "稀釋股數", "value": 397, "unit": "百萬股", "evidence_id": "E20", "quote": "diluted shares 397 million"}],
  "assumed": [
   {"key": "T", "name": "第四季稅率", "low": 14.6, "mid": 18, "high": 21.3, "unit": "%",
    "reason": "低值是指引隱含的稅率，高值是第三季實際稅率，見上一節的計算。", "replace_with": "法說逐字稿或向投資人關係詢問的第四季稅率"}],
  "threshold": 0.88, "threshold_basis": "第四季 GAAP EPS 指引下緣 [E20]。",
  "if_above": "EPS 仍在指引範圍內。", "if_below": "本業達標，EPS 仍跌破指引下緣。"}],
"thesis": """主假說：毛利率改善大部分是真的，來自利用率與產品組合，但市場容易高估它的延續性，因為同一季還疊加了兩個與需求無關的助力。

理由有三。第一，非 GAAP 口徑下增量毛利率仍約七成，一次性項目解釋不了。第二，PSG 與 AMG 同時季增，較像共用產線的利用率回升，而非單一產品漲價。第三，存貨金額仍在增加、資本支出仍在下降，所以固定成本被攤薄的同時，也可能有一部分暫時停在存貨裡 [E13][E14]。

這個假說比「AI 需求爆發」多解釋一件事：執行長說 AI 資料中心營收年增 175%，但沒有給金額 [E15]。如果它是主因，AMG 不該季增得比 PSG 快，除非 AI 相關產品有相當部分歸在 AMG。這點必須查清楚。""",
"transmission": """1. 終端拉貨回升，帶動投片增加。時間落差約一季以上。斷點：拉貨只是客戶補庫存。
2. 投片增加，單位固定成本下降。斷點：產出沒有賣掉，固定成本先資本化到存貨，之後才回到銷貨成本。
3. 銷貨成本率下降，毛利率上升。這一步已在本季發生 [E5][E6]。
4. 毛利轉成營業利益。底層費用增速快於帳面數字，吃掉一部分槓桿。
5. 營業利益轉成 EPS。這一步現在最脆弱。
【計算】第三季稅前利益年增 46.3%，歸屬淨利只增 23.1%，因為去年同期稅率僅 6.5% [E9][E10][E11][E12]。

**存貨吸收的上限可以估。**
【計算】存貨季增 22.2 百萬美元，就算全部是固定成本，也只有營收的 1.3 個百分點；同期非 GAAP 毛利率季增 1.9 個百分點 [E6][E13]。所以它最多解釋大半，不會是全部。實際占比應低得多，因為存貨還含材料與直接人工。""",
"bottleneck": """以下除標示證據者外，全部是【背景，待查】，用途是決定下一步查誰，不是結論。

**下游第一層，電源與系統廠。**【背景，待查】AI 資料中心的功率元件，多半經過伺服器電源廠進入機櫃，例如台達電、光寶科、麥格米特。
**下游第二層，雲端業者與加速器平台。**【背景，待查】平台改採高壓直流供電時，會重排功率元件的規格與供應商名單。每次改版都是換人的窗口，對 onsemi 是機會也是風險。

**上游第一層，晶圓與基板。**【背景，待查】矽基產品靠自有晶圓廠；碳化矽靠自製基板搭配外購。基板供應商包括 Wolfspeed、Coherent、天岳先進，以及未上市的天科合達。
**上游第二層，長晶設備、石墨件與高純度粉體。**【背景，待查】供給分散，近年碳化矽基板偏向過剩，不像會先卡住。

**最先耗盡的環節可能不是晶圓，而是合格產能。**【背景，待查】車規與伺服器電源的認證通常以季或年計，換產品組合時，空機台不等於可出貨的產能。
資本支出只有 27.8 百萬美元，去年同期 46.3 百萬美元 [E14]。公司目前不像在為成長擴產，較可能是現有產能還夠用。這支持「利用率還有空間」，但也表示一旦需求續增，瓶頸會轉到特定製程與封裝。

**誰拿走利潤。**供給寬鬆的碳化矽，利潤偏向客戶；規格綁定的伺服器電源元件，利潤偏向通過認證的供應商。所以同樣一元營收，組合往哪邊移動，比總量更重要。公司沒有揭露這個拆分。""",
"scenarios": [
 {"name": "劇本一　利用率持續回升", "story": "車用與工業去庫存結束，AI 電源同時放量，PSG 與 AMG 一起成長。固定成本繼續攤薄，毛利率走向指引上緣。",
  "financial_path": "【計算】營收 1,815 百萬美元 × 43.4% ＝ 毛利 787.7 百萬美元，比第三季多約 74.7 百萬美元 [E16][E17]。之後每季增量毛利率應逐步回落，因為閒置產能會用完。",
  "confirms": "公司揭露利用率上升；存貨天數下降；兩個部門都季增；經營現金流與淨利同步。",
  "refutes": "營收續增但毛利率停在 41.4% 附近，代表攤薄已到頂 [E17]。"},
 {"name": "劇本二　會計助力見頂", "story": "先前的資產減損壓低了折舊，存貨又吸收部分固定成本，毛利率先跳升、後走平。需求沒有惡化，只是改善的來源用完了。",
  "financial_path": "【計算】2026 年前九個月重組減損共 375.1 百萬美元，扣掉第二、三季後，第一季約 329.3 百萬美元 [E8]。\n之後每季少提的折舊，約墊高毛利率 0.36 個百分點 [S1]。",
  "confirms": "10-Q 顯示折舊明顯低於去年同期；存貨增速高於銷貨成本；毛利率連兩季持平。",
  "refutes": "折舊與去年相近，或減損多為商譽、無形資產與遣散費，那就與毛利率無關。"},
 {"name": "劇本三　補庫存回吐", "story": "客戶與通路因擔心缺料或漲價提前拉貨，出貨高於終端消化。兩到三季後訂單回落，投片下修，固定成本反向壓回毛利率。",
  "financial_path": "同一個槓桿會倒過來走。營收若回到第二季的 1,603.5 百萬美元 [E1]，季毛利減少約 83 百萬美元 [S2]，毛利率降到約 39.3% [S3]。",
  "confirms": "通路庫存週數上升；PSG 季增轉負但 AI 說法不變；公司存貨天數由第三季約 187 天再往上。",
  "refutes": "通路週數持平或下降，且車用與工業終端銷售同步成長。"},
 {"name": "劇本四　本業達標，EPS 仍失手", "story": "營收與毛利率都在指引內，但稅率或業外收入不如預期。股價反應的是 EPS，研究結論卻可能是對的。",
  "financial_path": "【計算】稅率由 14.6% 回到 21.3%，EPS 中點由 0.94 美元降到約 0.87 美元，差約 0.07 美元。\n稅率到約 20% 就跌破指引下緣 [S4]。",
  "confirms": "法說或 10-Q 說明第四季有一次性稅務利益。",
  "refutes": "公司說明全年有效稅率本來就接近第四季的隱含值，第三季才是偏高的一季。"}],
"rivals": """**去年低基期。**已大致排除。非 GAAP 毛利率去年同期為 38.0%，與 GAAP 的 37.9% 幾乎相同 [E5][E6]。
**漲價。**無法排除。需要價量拆解，公司未在此揭露。若是漲價，存貨天數不必下降，毛利率也會升。
**產品組合。**無法排除，而且可能與利用率並存。AMG 本季成長較快，若其毛利率高於平均，組合就能解釋一部分。要等分部毛利。
**折舊下降。**無法排除，但可以用一份 10-Q 附註解決，成本最低，所以排第一個查。
**客戶補庫存。**無法排除。要看通路庫存週數，不能只看公司自己的存貨。""",
"decisive_checks": """1. **本季 10-Q 的折舊與減損附註。**應已申報。【自訂門檻】折舊年減若超過 15 百萬美元，約為毛利增額的八分之一，就把劇本二提到首位。
2. **第四季稅率與業外收入。**查法說逐字稿或向投資人關係詢問（27）的正負號。這決定 EPS 指引能不能當本業訊號。
3. **分部毛利率。**10-Q 分部附註。若 AMG 毛利率升幅大於 PSG，主因偏向組合。
4. **通路庫存週數與利用率。**法說逐字稿。兩者同升，偏向劇本三；利用率升而週數降，偏向劇本一。
5. **伺服器電源廠的月營收。**【背景，待查】台灣電源廠每月公告營收，可當 AI 需求的領先參考，但無法歸因到 onsemi。""",
"gaps": """- 沒有市場共識與股價，不能判斷哪些已被反映，因此不提出交易方向。
- AI 資料中心沒有金額，年增 175% 可能來自很小的基數 [E15]。
- 指引表的（27）按第三季業外淨收益 21.0 百萬美元推定為淨收益 [E10][E19]。【計算】若是淨費用，隱含稅率只剩約 2.5%，更不合理，但仍應向公司確認。
- 【計算】毛利以四捨五入後的毛利率回推，約有正負 0.9 百萬美元誤差，不影響方向。
- 供應鏈一節沒有本案證據，補上客戶與供應商揭露後可能整段改寫。"""}


class Saved:
    identity = {"mode": "saved_example", "author": "claude-opus-5-6, chat session"}

    def _generate(self, schema, instruction, data):
        return schema.model_validate(BRIEF)


def report():
    now = "2026-12-22T00:00:00+00:00"
    evidence = [{"id": f"E{i}", "kind": "disclosure", "synthetic": False, "text_format": "structured_figures", "quote": q,
                 "source": URL, "published_at": "2026-11-02T23:59:59+00:00", "obtained_at": now} for i, q in enumerate(QUOTES, 1)]
    return {"event_text": "onsemi Reports Third Quarter 2026 Results", "target": "onsemi", "as_of": now,
            "horizon": "公告後一年", "evidence": evidence, "stance_cases": [], "assessment": {}}


if __name__ == "__main__":
    out = deep_brief.generate(report(), Saved())
    (HERE / "EXAMPLE.md").write_text(out["markdown"], encoding="utf-8")
    print(json.dumps(out["audit"], ensure_ascii=False, indent=1))
