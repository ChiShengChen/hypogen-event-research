# E8 跨欄選擇與證據敏感度

E8 於 2026-12-01 以 24 個不同發行人的歷史點時資料重驗 E7。每案用相同證據各生成一份 Hypogen V12 和一份直接 Astra 首稿，完成 48 次 Codex CLI 呼叫。E8 輸出 217 張待人工盲評卡。研究員各自填票，第三位研究員處理分歧。[原始契約](protocol.md) · [案例與來源](case-input.json) · [生成結果](e8-report.md)

2026-12-03 的後續比較使用同一批首稿。每臂都測固定順位、E7 重疊、P1 品質與 P1 機制去重。P1 的選擇標籤來自 6 次 Astra CLI 呼叫。另一模型 Sol 以正序、逆序各重評全部 217 張匿名卡，共 12 次 CLI 呼叫。兩輪各自計算正例主要路徑命中、負例成功、錯誤歸因及重大錯誤。兩份評分均保留逐卡理由。每案三段引文各撤一次，重新找出適格候選及排序，量測原候選保留與替補效果。這是歷史資料上的一次選擇壓力測試。[穩定性報告](stability-report.md) · [數值、配對區間與用量](stability-summary-public.json) · [驗證紀錄](validation.md)

公開資料含方法、官方來源案例、程式、執行摘要及統計。原始模型候選、請求、逐卡評分、盲評包和代碼對照留存在研究封存，人工盲評完成後可在持有封存的工作區匯回。

## 離線重播

在已安裝專案依賴的 checkout，將研究封存解開到忽略追蹤的目錄。以下變數各代表解開後的目錄。

- `e8_receipts` 內有 E8 的 `manifest.json`、`cases.json`、`requests.json`、`execution.json` 與生成收據。
- `e8_source` 內有 E8 的 `e8-replay.zip`、`selection.json` 和 `e8-reviewer-a.zip`。可使用上一步生成的 `selection.json` 和匿名包。
- `e8_stability` 內有穩定性比較的 `manifest.json`、`requests.json`、`execution.json` 與評分收據。

```bash
python -m benchmarks.hypothesis_improvement_e8_replay --out "$e8_receipts"
python -m benchmarks.e8_stability.report --e8-dir "$e8_source" --out "$e8_stability"
```

第一個命令核對 E8 封存程式雜湊。若建稿程式已有新版，使用 repo 既有的 V12 來源快照在暫存環境重播，並重建匿名票與逐案交付。回收票目錄可透過 `--ballots` 附加。第二個命令驗證封存卡片和請求雜湊，重算 `stability-summary-public.json`，並輸出本機完整理由與逐案結果。兩個命令均使用已完成的收據。

部署中的跨欄清單使用固定順位。本輪排序比較的分析程式位於 benchmarks。
