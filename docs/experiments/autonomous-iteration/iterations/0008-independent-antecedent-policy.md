# 第 8 輪：P3-08 獨立前提政策工程

日期：2026-12-03（Asia/Taipei）。開始於 P3-07 已合併的 `0985e06d0e19feaa84be8919197fa66998c3e9c6`，沿用[單一介入計畫](../../independent-antecedent-policy/plan.md)。本輪是工程工作，實驗模型啟動上限與實際啟動均為零。

## 問題與改變

P3-07 兩輪 Q 無一致優勢、必要假設軸均退步，且既有評審可見重複循環條件。選定一段可選生成政策，要求用原欄位區分獨立可觀察前提與預測結果；只加在 Hypogen stage 0 既有 instruction 末尾。原政策仍為預設，直接 Astra 封包、schema、預算、gate、rubric 與 scorer 不變。

`independent_antecedents_v1` 僅配 action-contract v2。政策綁定貫穿封存、續跑、事件、評審重建及報告；匿名內容沒有新增政策標籤。新政策不是語義自動刪除器，所有初始候選仍按既有分母評分。

## 實際結果

六個相關套件共 **263 passed、0 failed／errors、1 warning**；其中新政策聚焦測試 52 項。分離工程審查零阻擋，八項合成探測全部通過。測試前後 63 份檔案雜湊相同，v1／v2 原封存清單仍為 45／51 檔，可選版本為 57 檔。

首次開發測試曾因夾具建立檔案順序造成 22 個 setup errors；修正測試後通過，紀錄仍保留且明示初次輸出節錄與最終聚焦輸出重建的保存限制。原始整合 stdout、基底相容性雜湊、探測程式／結果與來源綁定已私有封存；CRC、manifest 與來源核對通過，保存成功。臨時合成 trial traces 未保留，不聲稱可由完整原始 trace 重播。

詳見[工程報告](../../independent-antecedent-policy/report.md)、[驗證](../../independent-antecedent-policy/validation.md)、[狀態](../../independent-antecedent-policy/engineering-status.json)、[保存](../../independent-antecedent-policy/persistence.json)。

## 品質與接續

本輪 Q／D／R 效果均為 null；最新實測仍為 P3-07 兩輪 Q −0.25／+0.0833、D +0.25／+0.50、R 0。工程通過不抵換品質失敗，連續完整未改善保持四，正式確認啟動零、成功旗標 false。

下一步 P3-09 先建立新的事前來源開發資料，依輸入特性而非已觀察的對照失敗選樣；保留原六案與所有失敗。取得合格資料後再另行登記政策對強直接 Astra 的完整比較，不能重抽同案直到 R 對照退步。

既有每六小時排程已實際恢復並讀回 active，恢復時下一個設定時點為 **2026-12-03 12:45（Asia/Taipei）**，原 cadence 與 prompt 未修改。排程繼承環境明細不可得；尚沒有恢復後的新排程結果，不能把本輪手動工作當作背景環境已確認可執行。每次仍以最新 state、PR 及實際工具回傳避免重疊工作。
