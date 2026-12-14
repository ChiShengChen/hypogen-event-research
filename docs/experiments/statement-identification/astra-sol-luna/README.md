# Astra 與 Terra 財報假說盲評 · 2026-12-14

[下載互動報告](Hypogen_Astra_20261214.html?raw=1) · [原始封存與重算程式](Hypogen_Astra_Audit_20261214.zip?raw=1) · [生成與評審提示](instructions.md) · [逐次輸入全文](prompts.zip?raw=1) · [逐次回覆原檔](astra_experiment/records/calls) · [評分總表](astra_experiment/records/summary.json)

**Astra 加入 Hypogen 聯合劇本提示後，Sol 和 Luna 都較常選擇這份答案。兩組同時猜對合併區間與分項方向的次數仍是 0/8。** 本次使用 FY2025 Q2 的八家歷史案例。這批結果已參與方法設計，底模也可能見過歷史資料。每個方法每案只生成一次，不能據此宣稱穩定的預測優勢。

## 逐公司原稿和原票

每頁有四份完整回答、八張評票、逐立場判定、左右換位對照和財報來源。下表列出評審在同一底模的兩種方法間做出的選擇。若換位前後沒有選中同一方法，該評審記平手。

| 公司 | 兩項業務 | Astra · Sol | Astra · Luna | Terra · Sol | Terra · Luna |
|---|---|---|---|---|---|
| [Apple](cases/AAPL.md) | iPhone、服務 | Hypogen | Hypogen | Hypogen | Hypogen |
| [Adobe](cases/ADBE.md) | 數位媒體、數位體驗 | 平手 | 平手 | 直接 | Hypogen |
| [Amazon](cases/AMZN.md) | 北美、AWS | 直接 | 平手 | Hypogen | 平手 |
| [Alphabet](cases/GOOG.md) | 搜尋與其他、雲端 | 直接 | Hypogen | Hypogen | 平手 |
| [IBM](cases/IBM.md) | 軟體、顧問 | Hypogen | Hypogen | Hypogen | 平手 |
| [McDonald’s](cases/MCD.md) | 直營、加盟餐廳 | 平手 | 直接 | Hypogen | Hypogen |
| [Starbucks](cases/SBUX.md) | 北美、國際 | 平手 | Hypogen | Hypogen | 平手 |
| [Walmart](cases/WMT.md) | 美國、國際 | Hypogen | Hypogen | Hypogen | Hypogen |
| **Hypogen 勝／平／負** | | **3／3／2** | **5／2／1** | **7／0／1** | **4／4／0** |

## 如何讀分數

| 底模與方法 | 結構通過 | 嚴格通過 | 合併營收命中 | 已知實際立場時首選分項命中 | 兩者同時命中 | RPS ↓ |
|---|---:|---:|---:|---:|---:|---:|
| Astra 直接生成 | 27/32 | 0/32 | 2/8 | 1/8 | 0/8 | 0.2598 |
| Astra ＋ Hypogen | 29/32 | 1/32 | 2/8 | 1/8 | 0/8 | 0.2579 |
| Terra 直接生成 | 17/32 | 0/32 | 2/8 | 2/8 | 0/8 | 0.2516 |
| Terra ＋ Hypogen | 29/32 | 0/32 | 2/8 | 7/8 | 1/8 | 0.2667 |

- 兩組收到相同線索、數據、敏感度試算與格式要求。`direct` 直接生成，`contrast` 加入聯合劇本提示。兩組都寫多方、基準、空方、觀望。每立場最多兩條，保留原排序與缺口。
- 結構通過要求兩條劇本有對應引用、不同業務焦點、機制文字與分項方向組合。主要指標「嚴格通過」進一步要求兩位評審在兩種順序下均認可機制獨立、證據連結和可檢驗性。Astra 唯一新增通過的是 Apple 觀望組。以公司配對的雙尾檢定 p = 1.00。
- 先指定財報實際立場，再看第一條的分項方向，衡量的是條件命中。兩者同時命中還要求事前選對合併區間。RPS 衡量區間機率誤差，越低越好。方向相符也可能不滿足劇本的金額門檻，見 [Walmart](cases/WMT.md) 空方首選。
- [先前補測](../README.md)用 Sol 與 Astra 評 Terra，加入提示後嚴格通過 7/32。這次採用 Sol 與 Luna，兩位生成模型均未評自己的答案。Terra 原稿和 Sol 評票不變，Luna 的判定使共同通過降到 0/32。跨輪比較請同時看評審組合。

## 研究紀錄

| 底模 | 逐條假說 | 逐立場分數 | 原票與解盲對照 | 逐案財報分數 | 逐條判定 |
|---|---|---|---|---|---|
| Astra | [123 條](astra_experiment/records/Astra/paths.csv) | [64 組](astra_experiment/records/Astra/pairs.csv) | [32 票](astra_experiment/records/Astra/ballots.csv) | [16 份](astra_experiment/records/Astra/events.csv) | [JSON](astra_experiment/records/Astra/checked.json) |
| Terra | [125 條](astra_experiment/records/Terra/paths.csv) | [64 組](astra_experiment/records/Terra/pairs.csv) | [32 票](astra_experiment/records/Terra/ballots.csv) | [16 份](astra_experiment/records/Terra/events.csv) | [JSON](astra_experiment/records/Terra/checked.json) |

[32 份原稿](astra_experiment/records/answers.json) · [64 張原票](astra_experiment/records/votes.json) · [完整輸入、左右順序與規則](astra_experiment/records/plan.json) · [財報核對](astra_experiment/records/outcomes.json) · [本輪呼叫記錄](astra_experiment/records/ledger.jsonl) · [原始雜湊](astra_experiment/records/seal.json)

本輪新增 64 次呼叫，包含 16 份 Astra 原稿、32 張關於 Astra 的評票與 16 張 Luna 評 Terra 的票。其餘 32 筆沿用 [PR #89](https://github.com/ChiShengChen/hypogen-event-research/pull/89) 的 16 份 Terra 原稿與 16 張 Sol 原票。每張票對兩種方法、四個立場分別標記 distinct 與 linked。每份 ballots.csv 將同一評審的兩次換位合在一列，保留兩個原始選擇與評語。

## 離線核對

原始 ZIP 保留交付時的檔案。另附的 [publish.py](publish.py) 以封存計畫、原稿及左右順序還原 96 份呼叫輸入，逐一比對原始 SHA-256，並產生逐案頁和提示包。可在本提交的倉庫根目錄執行下列指令，無需呼叫模型。若其他版本的計分程式有變，請依照[固定版本重算說明](astra_experiment/README.md)執行。

```sh
d=docs/experiments/statement-identification/astra-sol-luna
(cd "$d" && sha256sum -c SHA256SUMS)
PYTHONPATH="$PWD/$d:$PWD" python -m astra_experiment.verify
python "$d/publish.py"
(cd "$d" && sha256sum -c SHA256SUMS)
```
