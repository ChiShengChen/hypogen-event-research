# Hypogen · Astra 假說排序與營收機率校準

[互動報告](report.html) · [新公司測試計畫](protocol.md) · [新公司原稿](answers.json) · [新公司逐案評分](events.csv) · [分項金額](magnitudes.csv) · [解析核對](analytic.csv) · [原公司原稿](../joint-forecast-2026/answers.json) · [開發分析](../joint-forecast-2026/diagnostics.json)

先在 7 家原公司延伸至下一財年，再以 8 家不同的公司檢查不確定性範圍。共 37 次 gpt-6.2-astra 回覆、291 條劇本，全部可離線核對。測試比較歷史財報結果，未請評審重新投票。兩批樣本不合併。

| 八家新公司 | 營收 RPS ↓ | 80% 區間涵蓋 | 給定立場後的方向命中 | 同時命中 |
|---|---:|---:|---:|---:|
| 直接生成 | 0.2919 | — | 1/8 | 0/8 |
| 模型提供分項變動範圍後加總 | 0.2704 | 2/8 | 4/8 | 1/8 |
| 保留各項中位數，固定波動 | 0.2407 | 4/8 | 4/8 | 2/8 |
| 各項年增率變動以零為中心，固定波動 | 0.2594 | 4/8 | 4/8 | 2/8 |

同時命中要求營收區間和預排首選的兩個業務方向都符合。最高機率並列時平均給分。最後一列的區間機率沒有用模型中位數，分項排序仍使用量化版候選。即使給定營收區間，固定波動首選的兩項金額也都符合的案例為 0/8。

## 方法和解讀界線

上一季各業務年增率延續到去年同季金額，得出三個參照額。令 `w_i` 是 A、B、其他業務占上年 Q2 總營收的權重，`g_i` 是各項年增率相對 Q1 的變動百分點。則合併營收偏移量為三者加權和。偏移量超過 ±1 個百分點才離開基準區，單項貢獻超過 ±0.25 個百分點才記升降。

固定波動版保留每項的中位數，標準差定為 5 個百分點，將共同因子相關設為 0.35。兩個數值均為建模假設。使用 65,536 組 Sobol 點，以三項金額加總後的營收區間和雙業務方向組成 27 種狀態。只在同立場既有的候選中重排，未涵蓋的狀態不會被分配給任一劇本。觀望不納入三區機率。

新公司主要比較是固定波動與模型自報波動，平均 RPS 降 0.0297，8/8 同向，雙尾配對符號翻轉 p = 0.0078。直接生成為次要比較。公司可能有共同產業衝擊，八個獨立正負號的假設未必成立。七家公司開發組最初的主要比較並不顯著，RPS 差 −0.0058，p = 0.6094。

**事後數值檢查**　固定波動在未截斷的常態模型下，合併平均為各中位數的加權和，變異數為 25 × (0.35 + 0.65 Σ wᵢ²)。所有個案的零營收截斷機率上界均小於 10⁻⁶⁸。MSFT、META、TSLA 和 PG 的多空機率為解析平手，模擬排序有微小數值誤差。原始主指標保留。原始及解析 RPS 分別為 0.2407、0.2404。

兩批均無公司落在基準區，無法判定低波動時的代價。與固定波動零中心對照的解析差有 78% 來自 NVIDIA，配對 p = 0.125。固定波動尚未證明能更好地理解客戶行為、因果機制或交易機會。

## 來源及封存

- [原公司的模型輸入](../../../benchmarks/joint_forecast_2026.json)及[結算資料](../../../benchmarks/joint_forecast_2026_outcomes.json)，[新公司的模型輸入](../../../benchmarks/joint_transfer_2026.json)及[結算資料](../../../benchmarks/joint_transfer_2026_outcomes.json)均附公司或 SEC 原始連結。可從互動報告按公司展開。數字為手工轉錄，單位百萬美元，年季依各公司財年。可口可樂只使用第三方營收。Walmart 及 NVIDIA 的 FY2026 Q2 在 2025 年，微軟與寶僑的該季結束於 2025 年 12 月。
- 原公司排除 Adobe，原因見 [Q1 10-Q 單一分部揭露](https://www.adobe.com/cc-shared/assets/investor-relations/pdfs/adbe-10q-q126-final.pdf#page=23)。Apple 另有[營運說明](https://www.apple.com/newsroom/2026/01/apple-reports-first-quarter-results/)，微軟 [FY25 Q2 公告日期](https://www.microsoft.com/en-us/investor/earnings/fy-2025-q2/press-release-webcast)。兩輪只把 Q1 可知的資料放進生成輸入，模型未取得 Q2 結果。兩批都屬歷史資料，無法排除模型記憶。
- 計畫與模型回覆按 SHA-256 存檔，排序和機率表在計分前寫入 predictions.json，forecast_seal.json 保存雜湊。這是本地完整性檢查，沒有獨立的外部時間認證。歷史季度和新公司對照的原始評分都在 summary.json，新增診斷存入 diagnostics.json 或 analytic.json。

## 重算

以 [PR #90 合併版](https://github.com/ChiShengChen/hypogen-event-research/commit/b751a0ef7616d126d2698f83159256bc579bb207) 為基底。將壓縮檔解壓縮至該版本的倉庫根目錄即可執行。Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、Pydantic 2.13.4。以 LF 換行保留腳本雜湊。離線重播不需要模型金鑰。封存檔案內的腳本和輸入資料均不可任意改動，否則會因雜湊不同而中止。

```sh
python -m pip install -r requirements.txt numpy==2.3.5 scipy==1.17.0 pydantic==2.13.4
python -m research.joint_settlement
python -m research.joint_diagnostics
python -m research.joint_transfer_score
python -m research.joint_analytic
python -m research.joint_report
python -m pytest -q tests/test_joint_forecast.py tests/test_joint_transfer.py tests/test_statement_scenarios.py tests/test_identification.py
```
