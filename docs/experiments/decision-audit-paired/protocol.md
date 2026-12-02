# Decision audit 前後比較：範圍與封存規則

日期：2026-12-01。Base：`442860ffc899404679d5095ca810815c7149aab6`。

## 問題

把研究選題時的「找最強替代解釋、縮小主張、事先說清楚查證結果會怎樣改變建議」加入 Hypogen，是否真的改善既有查證與更新？

本輪只測既有 E3 的必要前提策略 Q1，再加一段有界 decision audit 提示。沒有新增候選、重新排序 ICML 題目、搜尋近作或修改 production 預設。現有 Q1 已要求同公司、業務、指標、期間以及區分資料不可得與反證，因此比較的是強基線上的增量。

## 材料與版本

- 全部 6 個 [`e3-fixtures.json`](../hypothesis-improvement/e3-fixtures.json) 合成案例。
- 全部 6 個 [`e3-archival-cases.json`](../hypothesis-improvement/e3-archival-cases.json) 公告節錄案例。
- 每一組內按 case ID 排序，沒有依本次輸出挑選案例。
- 共 12 案、14 條固定假說。這是既有開發材料重播，不能當作未見保留集。
- 真實來源組使用封存節錄，不是完整公告。查證選單、資料可得時間由環境提供，並不測模型自行找到來源或發布日期的能力。

最初考慮的 `hypothesis_questions_holdout.sources()` 需要未版控的 `output/guidance-table/filings/` 公告原文，工作區缺少這些檔案。因此在任何可計分輸出出現前改用上述可完整重現材料；沒有把舊 judge 引文補成生成輸入。

## 兩組共同條件

| 項目 | 規則 |
|---|---|
| Before | 原 `hypothesis_evidence_e3_live.RUBRIC`、`BatchReply`、`choose("Q1")` |
| After | 同一提示與 schema，只附 `AUDIT_DELTA` |
| 初始資料 | 相同固定假說、初始可見證據、可選查證與截止時間 |
| 取得證據 | 各自執行選到的查證；只有該臂實際取得的證據可見 |
| 行動上限 | 每案最多兩步；等待也消耗一步且不自動取得原文 |
| 推論輪次 | 各組每個 track 三輪：選第一步、更新並選第二步、最終判斷 |
| 批次 | 每批六案，各案獨立作答；兩組共十二個批次回覆 |
| Gold | 僅 scorer 可讀；生成輸入不含 `reference` 與未取得的 evidence ID |
| 重跑 | 已接受回覆只重播，不重生成；復用時核對 request hash |
| 評審 | 主指標由既有程式評分；補充 assistant 語義審閱不改分，不稱獨立人類盲評 |

沿用基線 schema 的 `probability_percent` 與 `gain_percent` 欄位，但兩組都只執行 `preferred_action`，完全不使用 VOC 數值決定查證。不把這些自報數值當成校準後的機率或改善證據。

## 兩種執行紀錄分開保存

### CLI 正式規格：未成功推論

原定規格為 `gpt-6.2-astra`、medium、每次 200 秒、兩個 workers、停用模型工具與搜尋。四個首輪 CLI 程序均在初始化時回報唯讀檔案系統錯誤，無 stdout 模型事件、無可計分回覆、無用量紀錄。

另外做了一個不含研究案例的相容性 probe，僅把 SQLite state 與 log 指向可寫目錄，仍得到相同錯誤。沒有修改登入資料、繞過權限、把失敗算成零成本成功或聲稱取得指定模型結果。

### 隔離工作階段：品質比較

替代執行使用全新、`fork_turns=none` 的隔離 worker。每個 worker 只讀自己的 `request.json`、回傳一份符合 schema 的 `answer.json`；不得讀其他 repo 檔案、gold、外部來源或與其他 worker 溝通。根據工作階段提供的結果建立派發紀錄與 request hash。

兩組均繼承同一環境預設模型，不覆寫 model 或 reasoning effort。精確模型 snapshot、實際推理設定、token 用量與模型端 latency 不可觀測，因此這輪只屬品質先導。它不能替代指定模型與成本設定的正式 CLI 實驗，也不能用作成本或速度提升的證據。工具隔離由任務指令約束，不能聲稱具有 CLI 的執行器級禁用。

此處的十二個單位是**隔離批次回覆／worker 工作階段**。讀檔與寫檔可能包含多個內部模型回合，所以不能說成十二次等預算 provider 推論呼叫。為沿用執行帳本，JSON 的 `calls_recorded` 與 `max_generation_calls` 保留既有名稱；在 `transport=agent-files` 時必須依此解讀。

## 指標與判讀

主要指標是 **每案所有假說的參考狀態與必要引文命中**：狀態等於固定 reference、必要 evidence IDs 全部被引用，而且引用均已由本臂取得。原函式名稱是 `correct_resolution_at_2`；它不驗證理由中的所有語義、數值與算式。

另外分開報告：

- 錯誤排除：本來不應 ruled out 的假說被排除。
- 無支持裁定：做了確定裁定，但狀態或必要證據不符合參照。
- 未完成可解裁定：參照可解，最終仍 unresolved。
- 已取證仍不裁定：前項中，本臂已取得全部必要證據的子集。
- 無效行動、重複查證、有效查證、行動總數。
- 逐輪未見引文、未取得必要證據就先下確定結論的診斷。
- 真實可觀測的成本；缺失值保留為 null，不填零。

`stop` 只是停止派發查證，不代表假說被反證。未決參照的必要引文可能為空，因此單靠得分也無法證明找對缺件。最終理由另做數值、口徑與缺件檢查，清楚標成補充審閱，不更改主指標。

本輪「值得擴大測試」的訊號要求全部 12 案配對完整，after 命中案例嚴格增加，任一 track 不退步，錯誤排除、無支持裁定、未完成可解裁定、已取證仍不裁定與無效行動均不增加。即使達成，仍不據此切換 production 預設；持平則直接報未看到增量，不事後換弱基線或改題宣稱改善。

## 重播與另開正式實驗

完整原始資料另以 `hypogen-decision-audit-replay.zip` 交付，本 PR 不包含該檔。取得附件後，將下列第一個路徑換成下載位置，即可離線重播已接受的回覆並重新核對 hash 與分數：

```bash
python -m zipfile -e hypogen-decision-audit-replay.zip output/decision-audit-reproduction
python -m benchmarks.decision_audit_paired --transport agent-files --out output/decision-audit-reproduction/quality --phase run
python -m benchmarks.decision_audit_diagnostics output/decision-audit-reproduction/quality
python -m unittest tests.test_decision_audit_paired -v
```

若輸出目錄尚未有回覆，`agent-files` 只產生待派發請求，不能自行生成答案。不可把準備請求稱為完成推論。

在可運作的 Codex CLI 環境另用新目錄，才會執行新的指定模型比較：

```bash
python -m benchmarks.decision_audit_paired --out output/decision-audit-cli-confirmation --phase seal
python -m benchmarks.decision_audit_paired --out output/decision-audit-cli-confirmation --phase run
```

新執行必須與此次隔離工作階段的品質重播分開報告。既有封存輸入、提示或程式有更動時，runner 會拒絕沿用原目錄。
