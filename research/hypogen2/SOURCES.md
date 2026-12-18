# P0 離線診斷的 30 個事件

[cases.py](cases.py) 從專案已收錄的生成原答各取一題。30 個事件代號與 30 段題文皆不重複。這批開發資料可檢查流程能否跑通，未經新一輪盲評，不能用來估計選證品質或預測準確率。

| 既有原答 | 案數 | 取樣範圍 |
| --- | ---: | --- |
| V20 損益選題 [a1](../industry/selection/raw/a1.json)、[a2](../industry/selection/raw/a2.json)、[a3](../industry/selection/raw/a3.json) | 12 | 八個歷史開發事件及 S1 至 S4。S1、S2 為未具名的情境輸入。 |
| V20 供應鏈試驗 [t5](../adaptive_generation/v20/trial/raw/t5.json) | 4 | H1 至 H4 為原試驗設計的虛構情境。 |
| V21 試驗的 V20 原稿 [g1](../adaptive_generation/v21/raw/g1.json)、[g2](../adaptive_generation/v21/raw/g2.json) | 2 | 取 D02、D08。其餘四案已在損益選題中計入。 |
| 航空業 [study.zip](../quality_cost_v1/study.zip) | 12 | AAL、DAL、UAL、LUV、JBLU、ALK 各取 2024 與 2025 年第一季披露後的第二季問題。同公司跨年可能相關。 |

## 如何回查原題

每列 `source` 的井號前為專案相對路徑，驚嘆號後為 ZIP 內的檔名。井號後為 JSON Pointer，索引從零起算。航空案從 `outputs/{年份}-{代號}-v6.json` 的最後一筆 `trace` 找出 `calls/{雜湊}.json`，確認為該次 `SupplyBatch` 回答。只讀取原答，無須模型或網路。

26 案取第一項 `candidates[0]`。另四案為涵蓋不同因果路徑，指定 D10 通路庫存 `paths[0]`、S1 算力遷移 `paths[1]`、S2 改配訂單 `paths[1]`、S4 遞延交付 `paths[2]`。沒有按評分或財報結果篩題，也未重建原產品的入選順位。

[財報轉譯](../../research_app/forecast_translation.py) 的 `question_card` 保留原問句、機制、競爭解釋與引文代號，再依文字判定 `driver` 類別。`Q-` 開頭的卡號只供本次重播識別。16 題的引文代號為空，其餘引文也須逐項查核。檔案路徑可證明題文來源，無法證明假說成立。

[本機拆圖](../../research_app/causal_graph.py) 依關鍵字套用查核步驟，可能誤判語境。例如 D06 提到應用程式商店的通路費，卻會生成實體庫存問題。解讀節點數和查核覆蓋率時，須另行檢視節點是否切合原題。
