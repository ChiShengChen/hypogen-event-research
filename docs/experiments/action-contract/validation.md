# P3-04 工程驗證

日期：2026-12-03（Asia/Taipei）。本頁記錄實際工程驗證，不包含新 live 跑分。

## 合併整合測試

```bash
PYTHONPATH=/tmp/hypogen-p3-pytest:. python -m pytest -q \
  tests/test_fresh_generation_core.py \
  tests/test_fresh_generation_selection.py \
  tests/test_fresh_generation_review.py \
  tests/test_fresh_generation_trial.py \
  tests/test_fresh_generation_actions.py \
  tests/test_fresh_generation_action_trial.py
```

實際結果：**260 passed，0 failed，1 warning，73.29 秒**。173 項既有測試與 87 項新版測試一起通過；警告來自既有 anyio plugin 使用 pytest 的 `CallSpec2` 棄用別名。未因該警告變更依賴。

環境為 Python 3.12、Pydantic 2.13.4、pytest 9.2.0；pytest 使用目前環境的暫存 target 路徑。重建環境時需提供相同相容依賴，不能把這個絕對暫存路徑當成專案安裝規格。這是本機驗證；GitHub CI 狀態須以 PR 實際檢查紀錄為準。

主要覆蓋：完整 fixture 的 prepare→dispatch→ingest→advance→review→report→verify；合法 check／wait；逐案違規成本；最後及已停止階段；原文空白／ID／引用／長度；同批原子性；錯誤履歷不壓制後續合法查證；全階段評分守門；版本、依賴與分派篡改拒絕。Fixtures 不能通過 live 成功門檻。

## 分離工程覆核

另一個未編輯公開實作的工程覆核工作者獨立檢查方法與程式，執行 59 項合成行為檢查、18 份舊版資料精確比對，以及四項針對性 runner／review 測試。其三項已解決發現為：非法提議不應阻擋下一次有效問題、v1 不應引入未封存的新 helper 依賴、字串空白處理不應偷偷修正原控制或繞過原文字限制。

18 份比對包含 12 份生成請求、四份完整重播及兩份評審 bundle，與原 checkout 的 default／explicit v1 完全一致。原 P3-03 的 45 份凍結實作檔仍未改變。這是工程覆核，不是人類真值裁定；原試驗完整性驗證仍必須使用其原凍結 commit。

## 原始控制的不計分檢查

從 P3-03 兩份原回答讀取 12 個 action／selected ID，僅與新版可見契約比對。每臂四個合法、兩個 `wait_not_offered`；總共八合法、四違規。兩份原回答若直接交給 v2 接受器，都因原 request hash 不符拒絕，沒有重寫 hash 或建立任何接受階段。

原資料集、兩份原始回覆與全部 17 個原試驗檔的前後雜湊相同。檢查未執行環境動作、原生發布或問題 gate，未啟動模型、評審或評分。腳本與收據保存在私有工程包；公開只記衍生數量與雜湊。

## 收據雜湊

| 收據 | SHA-256 |
| --- | --- |
| 合併整合測試 | `d31bcae057e078d8945562f331f5f19374698da39cc4544b2bf2429e451ec73f` |
| 分離工程覆核 | `8bdeed257bb474cb3afcf86230a2878901e01c93972217556d1a9fd48eb657d9` |
| 原控制檢查 | `73a41874517564a8022aa43672c111f39ec53fc8eacea4f28a0343b2d55f3546` |

這些收據綁定實際受測實作、兩個新增測試檔及五份方法文件。工程狀態與完整性資訊另見 [engineering-status.json](engineering-status.json)及 [persistence.json](persistence.json)。方法文件沒有因測試結果放寬 Q／D／R 門檻，production 預設仍為原版。
