# 財務傳導假說 E0／E1

E0 從已封存的 [V10 連動評測](../../linkage-depth/README.md) 和 [V11 排序評測](../../linkage-rank/README.md) 重建原始候選、規則保留、發布與既有模型評分。舊先導與保留集在本實驗一律屬開發資料。直接 Astra 的歷史輸出走不同發布規則，其產品驗證欄保留未知。同一份收據在後期回歸重用時，仍可回溯到第一次推論。

E1 從同一份經過驗證的候選池比較三種選擇法。S0 依原稿順位交替選取，每個營運起點、受影響公司、業務與指標組合保留一條。S1 依 V11 一般排序原則。S2 另外要求核對研究目標、標的財務終點、已知事實與必要條件。S1、S2 共用相同證據、候選文字、匿名 ID、輪換順序、回覆格式和執行條件。排序理由保存在原始紀錄。

## 離線重播

```bash
python -m benchmarks.hypothesis_improvement --phase seal
python -m benchmarks.hypothesis_improvement --phase dry-run
python -m benchmarks.hypothesis_improvement --phase pool --split dev
python -m benchmarks.hypothesis_improvement --phase select --split dev
python -m benchmarks.hypothesis_improvement --phase review-export
python -m benchmarks.hypothesis_improvement --phase report
```

預設輸出在 `output/hypothesis-improvement-v1/`。設定使用 [JSON](../../../configs/hypothesis_improvement.json)，可用 `--config` 與 `--out` 指定其他檔案和目錄。上述命令全程使用本機資料，模型呼叫為零。既有報告和工作台資料庫由原流程管理。

- `manifest.json` 保存 checkout、工作區變更路徑、設定與工件雜湊。 `dry-run.json` 列出 36 次生成、24 次選擇的待執行識別碼與 180 秒單次上限。60 次是 12 案新先導的規劃量。
- `archives.json` 保留歷史四階段的可觀察結果與收據來源。 `pools.json` 保存逐次原稿、現行規則的逐條判定與共用池的雜湊。預設 12 案用同事件的歷史原稿演示固定池，其中 10 案有三份原稿、2 案有兩份。這些原稿是 V10、V11 或直接 Astra。
- `selector-requests.json` 保存 S1、S2 的可重播請求。 `selection.json` 記錄 S0 已選結果，以及各組回執與失敗狀態。S1、S2 只有在匯入回執後才出現選擇結果。
- `e0-report.md`、`e0-summary.json`、`e0-lineage.csv` 保存重算結果。發給研究員的盲評資料在 `blind-review/`。題卡與空白覆核表可分享，內部對照鍵保留在該目錄外。

## 校驗新開發資料與收據

可在 `seal` 用 `--cases <cases.json>` 指定 12 個獨立的開發事件，應為 8 正例及 4 負例。每筆含 `case_id`、`event_family`、`issuer`、`positive`、`research_question`、`event`。 `event` 沿用 `Event` schema，搜尋關閉、期限以解析後的 ISO 日期表示。另附以文件 ID 為鍵的 `source_history`。每份資料填入真實 `retrieved_at`、模型可見的 `replay_available_at`、依據 `basis`，以及段落字典的 `content_sha256`。雜湊沿用 `v9_equal.digest` 的排序 JSON。來源在截止點可得才會通過封存，`synthetic` 標籤保留。

以下介面讀取執行器已保存的收據，匯入時核對試次、情境和請求。

- `pool --receipts <dir>` 讀取 `<trial_id>.json`。每檔包含 `trial_id`、`attempt_id`、`request_sha256`、`execution: "codex_cli"`、`status`。完成回執附 `response`，內容為完整 v12 結構。可附實際 `usage`、`elapsed_seconds` 和失敗理由。三份原稿均完成公開報告驗證後才建新試驗候選池，零候選仍是有效的完成結果。
- `select --receipts <dir>` 讀取 `<case_id>-generic_rank.json` 或 `<case_id>-target_bridge.json`。離線回執包含 `pool_sha256`、`request_sha256`、`response: {"candidate_ids": [...]}`，ID 使用相應請求展示的匿名 ID。若要附帶執行成本與狀態，再提供 `attempt_id`、`execution: "codex_cli"`、`status` 和用量。失敗回執可省略 `response`。候選池外的 ID、重複 ID、第四條與試圖重寫內容皆會被拒絕。
- 重新執行時會重用已保存的收據。同一試次的 `running` 可由後續終結收據補齊，等待期間記為 `interrupted`。所有分派試次均保留在離線帳本。

開發演示完成後，應以獨立盲評確認主要路徑、有效新機制、錯誤歸因和具體缺件，再判斷候選池或選擇策略有無增益。這次歷史重算的分數沿用原模型覆核，人工表分開記錄。

## 執行封存的 12 案開發先導

2026-11-30 的先導共有 8 案可做三組配對，S1 與 S2 有 3 案選擇不同。人工品質評分仍待覆核。[實跑報告](e1-pilot/e1-report.md) · [12 案輸入](e1-pilot/case-input.json) · [候選與缺件盲評表](e1-pilot/e1-blind-review.zip)

[離線重播封存](e1-pilot/e1-replay.zip) 保留原始快照、封存請求、52 份結構化收據與執行帳本。解壓縮到暫存目錄即可重新算出選擇結果與報告，模型呼叫為零。重建的盲評包使用新代碼，已發出的表單應沿用同一份原始盲評包與對照鍵。

```bash
e1_replay_dir=$(mktemp -d)
unzip -q docs/experiments/hypothesis-improvement/e1-pilot/e1-replay.zip -d "$e1_replay_dir"
python -m benchmarks.hypothesis_improvement --phase pool --out "$e1_replay_dir"
python -m benchmarks.hypothesis_improvement --phase select --out "$e1_replay_dir"
python -m benchmarks.hypothesis_improvement_e1_report --out "$e1_replay_dir"
```

重新實跑時，用 `--cases` 與新的 `--out` 封存。以下入口依序執行 36 個生成試次與最多 24 個選擇試次。每個試次至多啟動一次，CLI 連線、用量、失敗和未派發皆留在同一帳本。

```bash
python -m benchmarks.hypothesis_improvement_live --out output/hypothesis-improvement-e1-live --workers 4
python -m benchmarks.hypothesis_improvement_e1_report --out output/hypothesis-improvement-e1-live
```

CLI 回報限流並提供冷卻時間時，可在同一目錄加 `--resume-after-cooldown`。恢復流程會等到記錄的時間，接續封存中尚未啟動的試次。需要降低派發壓力時，可使用 `--workers 1 --minimum-start-spacing 152`，在啟動間至少留 152 秒。原始執行政策與後續派發設定各自留存。

`e1-report.md` 彙整候選保留、選擇差異和實際詞元。`e1-blind-review.zip` 收錄完整候選池及缺件卡，涵蓋被機械規則擋下的原稿候選，附四份空白表單。兩位評審的回覆各自存入 `e1-full-review/e1-blind-review/` 的對應表單，重跑報告即可彙整一致的判定。負例任務成功以第一個生成試次的缺件說明作為三組共同基準，並核對各組選入原文是否有錯誤歸因或重大錯誤。
