# 2026-12-20 · 外部歷史檢查

先固定候選，再取得此次新增的公司資料。V4 與先前 57 案均為開發資料。以 V4 之外且不屬原六家的台灣上市非金融公司作外部歷史檢查。以公開月營收與單季報表有連續資料的公司為限，記錄每個缺口。不同時間區間與不同比較基礎分列。回放資料未逐筆證實最初可見時間，不能升級為事前結果。

1. 僅對當季已有前兩個月營收、未使用指引或毛利相關證據的預測，將毛利率替換為模型、上季、去年同季的中位數。保留費用率、營業利益以下淨調整率、股數、營收、原模型的校準歷史。候選不回饋原模型。其餘保持原值。
2. 主要測試沿用 V4 的前四季月季容差、歸母與股數規則。同公司同季比較 EPS 絕對誤差，對照不變 EPS、去年同期 EPS 及 V4。公司季與公司等權並列，單一公司剔除，按公司及季度區塊重抽。MAE 降幅至少 5%、公司等權改善、逐家公司拿掉後仍改善、公司 95% 重抽區間上界小於 0，並確認季度衝擊，才考慮升級。需達 100 家與 1,000 個合格公司季、可見日、獨立轉折與前瞻覆核要求，達標前不自動升級。
3. 補充檢查可直接比較毛利率，以及月營收或歸母缺漏時的簡化估計，但不得混入主要樣本。轉盈、轉虧分計，列明誤報、棄判，與固定覆核額度排名。在不增加誤報率、轉虧召回不降下，轉盈召回率改善至少 10 個百分點。其他方法均為探索性。
4. 對舊面板的差異不先改值。保留每季原數、版本及證據。不得以後來的季報回填當時月報，不得使用目標季財報作預測輸入。既有前瞻登錄分開。

## Independent implementation and replication, 2026-12-20

- Confirmatory rule fixed in the previous protocol. Reproduce V4 byte-for-byte. Keep A and B separate from all external data. No calendar Q1 targets in primary estimates because the prior annual report may arrive after March 20. Cutoff is the 20th of the third month, using 0/1/2 months as input masks. Simulated quarter availability = two months from quarter-end. No historical revision timestamps are inferred.
- C is the earlier 361-issuer external snapshot. Require four consecutive broker rows, no preferred dividend, a corroborating income statement for history (sales, gross and operating profit within 0.5 million at source precision), a usable share basis, and an EPS label. Score 2025Q2–2026Q3 excluding Q1.
- D is a disjoint replication using TWSE listed companies listed before 2022, excluding financials, depositary receipts, preferred shares, the original 36 companies, and C. Take the first 270 ordered by SHA256("desk-v6-20261220/" + code). Apply V4 to TWSE monthly history starting Jan 2022 and quarterly FinMind statements with owner income and basic EPS. Check parent + minority vs total if provided. Cross-check available broker shares with corresponding sales, EPS, owner income and preferred dividend. Fall back to the unchanged V4 historical ratio test without a verified denominator. 2024Q2–2026Q3 excluding Q1. Keep failed lookups in the sample.
- Absolute EPS error on identical cases, relative reduction, mean issuer MAE change, all issuer deletions and percentile bootstrap using 10,000 draws of issuer or calendar-quarter clusters. Report C and D separately and combined without pooling model histories. No promotion unless improvement also replicates on D and observed intervals are available. Never count the same case at multiple month budgets as multiple quarters. Historical panels are exposed to survivorship and revision bias. No claim of a prospective score.
- Additional exploratory comparison on D only. Last 90 fixed issuer codes in sample.json are held out of residual training. Train only from earlier periods in the first 180, minimum 40 scores. Standardized Huber and shallow CatBoost regressors, sector historical residual mean shrunk toward global, previous margins and change in known sales, drop-one-group checks. No tuning against the held-out group. Calibrate 90% residual intervals separately per forecast using the V3 order statistic on prior rows. No synthetic predictors for missing external inputs.
