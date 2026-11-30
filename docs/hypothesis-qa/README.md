# Hypogen 逐輪 QA 覆核

下載 [review.html](review.html) 後用瀏覽器開啟即可檢閱。題目、回答、封存引文、原始結構化模型輸出、主評與複評均內嵌於頁面。人工覆核與備註儲存在目前的瀏覽器，可匯出 JSON。

逐輪問答、回答覆核、深度主評與複評理由也可直接在 Markdown 閱讀。[逐輪 QA 與評分理由](qa-records.md)

| 檢閱分頁 | 樣本 | 結果 |
| --- | ---: | --- |
| 題庫 QA | 20 家公司 × 5 輪 | 程式檢查 100 輪通過。模型回答覆核 94 輪通過、5 輪部分通過、1 輪失敗。題目深度平均 6.42／8 |
| 自動追問 | 12 家發行人 × 4 種策略 | 平均 7.73／8，45 則達 7 分以上 |
| 停止判定 | 4 家發行人 × 4 種策略 | 16 則停止理由均獲子代理判定合理 |
| 固定候選池 E1 | 12 案，8 案完成三組比較 | S1 與 S2 在 3 案選出不同內容。可逐案查看選入候選、拒絕原因、缺件與封存引文。品質待人工盲評 |

深度覆核由三位子代理評定。聚焦、辨別力、查證性、判斷更新各 0–2 分，總分 7–8 分列為高分。22 道題交叉複評，總分最多相差 1 分，兩位評分者對是否達到 7 分均一致。另有 4 則停止理由獲得複評。自動追問使用封存的末季指引案例，評分尚無人工覆核。[逐題 CSV](depth-scores.csv) · [自動追問原評測](../hypothesis-followup/holdout-report.md)

E1 分頁也可下載包含 25 張候選、31 張缺件卡及空白表單的盲評包。[E1 實跑報告](../experiments/hypothesis-improvement/e1-pilot/e1-report.md)

## 執行新批次

安裝專案依賴並登入 Codex CLI 後，可用新的輸出目錄執行。每家公司依序建稿、展開多立場、追問、自訂立場、再追問。設定為 `gpt-6.2-astra` 生成、`gpt-6.2-sol` 覆核，停用搜尋。

```bash
python -m benchmarks.hypothesis_qa_batch --phase seal --out output/hypothesis-qa-fresh
python -m benchmarks.hypothesis_qa_batch --phase run --out output/hypothesis-qa-fresh
python -m benchmarks.hypothesis_qa_review --batch output/hypothesis-qa-fresh
```

使用已保存的對應 QA 批次與深度評分時，可用 `--batch` 指定執行目錄，並用 `--depth-scores` 指定逐題評分 JSON。預設 100 題批次會載入封存的 E1 結果，其他批次可用 `--e1-pilot` 指定先導目錄。加上 `--standalone --output <檔名>` 可匯出內嵌資料與盲評包的 HTML。CLI 事件與 SQLite 由批次執行器保留在本機輸出目錄。
