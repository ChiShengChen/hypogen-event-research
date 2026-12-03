# P3-08 報告：可選生成政策已接上，品質效果待測

日期：2026-12-03（Asia/Taipei）。基底為 [P3-07 合併 commit](https://github.com/ChiShengChen/hypogen-event-research/commit/0985e06d0e19feaa84be8919197fa66998c3e9c6)。本輪完成可選的獨立前提政策、封存／重播整合與工程驗證；沒有啟動新的品質實驗。

## 為什麼做這個改變

[P3-07](../sealed-handoff-comparison/report.md) 已完成八份必要交付，但 Q 差 −0.25／+0.0833、D 差 +0.25／+0.50、R 兩輪皆打平，共同門檻失敗。必要假設軸兩輪均為負，既有評審中有重複的循環條件問題。兩輪總 Q 的方向不同，故不能挑較佳評審作勝出依據，也不能說這一個缺陷解釋全部差距。

這次介入對準「條件已含預測結果」：要求在既有候選文字中分開可檢查的前提、機制與結果。只有前提、邊界或會計分解時，明示該範圍與缺少的預測連結。確切文字、原理與限制已記於[政策](policy.md)及[公式](formulas.md)；是否降低循環條件或改善 A／U，仍是下一個實驗要驗證的假說。

## 實際行為

新增 `generation_policy="independent_antecedents_v1"`，只允許 action-contract v2。`original` 是預設；原 v1／v2 封存清單仍為 45／51 檔，可選版本增加新政策模組與五份方法，共 57 檔。

唯一提示差異是在 Hypogen stage 0 原 instruction 末尾加上兩個換行及凍結段落。原 TREE 與 SUGGESTION 內容不重排，Hypogen 後兩階段 instruction 不變；相同資料與歷史下，直接 Astra 三階段完整請求 bytes 都不變。沒有新增輸出欄位、自評欄位、模型 pass 或查證額度。

政策在 trial、stage、dispatch、event、replay、evaluation、attempt result、verification 與 report 的非工作者資料中保持綁定。核心續跑與匿名評審重建都使用原封存值；局部刪除、降級或重新計算某一 seal 不能改變政策。政策標籤不進入工作者 payload 或匿名評審內容。相同候選／軌跡內容的匿名封包仍相同，評分公式、rubric 與原候選／問題 gate 均不變。

這段指引沒有實作語義循環檢查器。合成測試刻意確認一個原 gate 會接受的循環候選不會被新 adapter 自動刪除或改寫；後續品質評審與全部初始候選分母仍須對這類問題負責。

## 實際驗證

| 驗證 | 實際結果 | 支持範圍 |
| --- | --- | --- |
| 新政策聚焦測試 | 修正後 52 passed，0 failures／errors | 參數、相容性、政策綁定、篡改與重播 |
| 六個相關套件整合測試 | 263 passed，0 failures／errors，1 warning | 原 core／review／trial／v2／handoff 與新政策整合 |
| 分離工程審查 | 零阻擋，八項合成探測全部通過 | 對照 bytes、匿名性、跨檔降級、失敗收據與 handoff |
| 工程封存 | ZIP CRC、manifest、63 份來源綁定通過，保存成功 | 保存的既有紀錄與已測程式 bytes |

52 項新測試包含於 263 項整合測試內，不能把兩者相加稱為不同的品質樣本。整合 stdout 的 pytest 時間為 74.81 秒，控制端經過時間 75.1993 秒。一次第三方 anyio／pytest deprecation warning 不影響通過；完整紀錄與來源雜湊見[驗證](validation.md)。

首次聚焦開發測試曾為 30 passed、22 個 fixture setup errors：夾具在建立 response 檔前呼叫要求檔案已存在的 helper。只修正測試的操作順序，原 helper 與政策實作未為此變動。該次輸出節錄、最終聚焦輸出重建、原始整合 stdout 及分離審查均保留，各自的保存完整度明示於紀錄。

## 結論與下一步

工程檢查支持這個單一政策可以在隔離、公平的對照條件下進行下一次實驗，**不支持它已改善 Q／D／R**。本輪新增實驗工作者、品質分數及正式確認啟動皆為零；三個效果為 null，未改善計數維持四，`confirmation_ready=false`、`scoped_success=false`。

下一個 P3-09 先準備與封存新的來源開發案例，依輸入特性選樣，不依已知直接 Astra 失敗挑案。原六案已暴露，R 基線達上限；不能靠重抽同案等對照退步，也不將嚴格改善改成打平。資料、共同目標、Q／D 必需集合、可用行動、原始來源與範圍審查先固定，之後另行登記八次上限內的完整比較。

正式確認、獨立來源真值裁定、樣本量與誤差配置、實際 provider 版本及資源遙測仍未具備。舊 P3-07 試驗維持原 bytes，重播使用其原 commit，不以本輪改過的程式重設歷史 seal。
