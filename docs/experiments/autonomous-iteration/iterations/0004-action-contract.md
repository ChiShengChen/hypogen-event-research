# 第 4 輪：明示合法行動並記錄逐案違規

日期：2026-12-03（Asia/Taipei）。起始 main：`8f15df320d85b33b575efb2dfe826ebbdcb635f5`。

本檔為完成後紀錄。方法在[計畫](../../action-contract/plan.md)、[協議](../../action-contract/protocol.json)與 [AC-1 至 AC-4](../../action-contract/formulas.md)中固定；本工作單元限於工程實作，新增實驗啟動上限零，實際也是零。

## 問題與交付

P3-03 的兩臂各在兩個沒有合法 wait 的案例提出 wait，原版整批拒收。這輪增加明確 opt-in 的 `action_contract_version=2`，兩臂共用每案合法行動、check ID、公告 checkpoint 與 JSON Schema 條件。可以辨識的行動違規保留 literal 提議、留下逐案收據；活動階段扣一次既有機會、沒有新證據或時間前進。同批合法案例繼續；結構、hash、引用與階段錯誤仍整批拒收。

三階段全部違規都進入計數；保留評審原始適當性，第一步非法時有效適當性為 false。新增逐案違規不退步與 Hypogen 全案零違規守門，原 Q／D／R 門檻不變。完整版本鏈、舊版依賴隔離與原文字邊界均已實作。

## 實際驗證

六個模組合併執行 260 項測試全部通過，僅一則既有 anyio 棄用警告。分離工程覆核 59 項合成檢查通過，18 份舊版請求／重播／評審資料完全相同。原 P3-03 的 45 份凍結實作檔、兩份原始失敗回答與不完整結果不變。

不計分檢查讀取原 12 個控制提議：兩臂各四合法、兩非法 wait；原 hash 綁定使兩份舊回答均無法直接匯入 v2。沒有修寫原回答、接受階段或新增語義分數。詳見[完成報告](../../action-contract/report.md)、[驗證](../../action-contract/validation.md)與[工程狀態](../../action-contract/engineering-status.json)。

## 判斷與下一步

本輪支持工程正確性，尚未測得新模型品質差。最新實驗仍為未完成的 P3-03；最近完整比較仍為 P3-01。連續未改善計數維持三，正式確認啟動零，`confirmation_ready=false`、`scoped_success=false`。

下一工作單元 P3-05：另行固定 v2 的完整開發比較與八次啟動上限，保留強直接 Astra、相同證據／機會／輸出範圍，再取得 Q／D／R。若重用六案，明示已暴露開發身分；新工作不能重置或覆寫 P3-03 的兩次失敗，也不代表新確認集。未知 provider 用量繼續是 null。
