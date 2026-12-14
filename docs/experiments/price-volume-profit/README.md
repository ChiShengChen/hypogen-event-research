# 同時預測營收、營業利益和背後的主因

[離線報告](report.html) · [ICML 評估及近鄰研究](ICML.md) · [主試驗設計](protocol.md) · [真實逐案分數](scores.csv) · [營業利益五項貢獻](bridge.csv) · [方向分布](direction_audit.json) · [敏感度與配對檢定](results.json)

前一版固定波動實驗保留在 [joint-forecast-transfer](../joint-forecast-transfer/README.md)。本次不改舊答案和評分，另以同一模型、同樣資料、相同固定波動檢驗分項假說能否預測財報的方向及金額。舊版兩項業務金額區間與本試驗的總營收及營業利益點估計並非同一終點，不能直接把 0/8 與 7/16 比作進步。

## 真實申報

8 家公司各兩年 Q2，40 份 SEC 10-Q。32 次 gpt-6.2-astra 回答，每次各一條首選和競爭假說。兩組共用會計恆等式，直接組也提供分項，機制組增加跨季、單位經濟、特殊費用和逆轉門檻。兩組都用分項閉合與模型自行給的金額交叉比較。單次抽樣，兩年重複同公司。當期報告在預測封存後讀取，模型仍可能由既有知識識別匿名數字。封存是內部雜湊，無外部時間戳。

| 首選事件 | 直接生成 | 機制提示＋公式 |
|---|---:|---:|
| 營收區外 Brier，12 案 | 0.21881 | 0.14171 |
| 營業利益區外 Brier，14 案 | 0.12034 | 0.06442 |
| 營收、利益三區方向皆正確 | 5/16 | 10/16 |
| 方向及兩個金額皆正確 | 2/16 | 7/16 |
| 最大會計貢獻及其符號正確 | 7/16 | 11/16 |
| 方向、金額和最大貢獻皆正確 | 0/16 | 7/16 |
| 競爭解釋至少改一個方向 | 15/16 | 12/16 |

方向是相對延續基準的偏移，高低門檻為上年同期營收的 ±1%。金額誤差對營收、營業利益分別容許 3%、2%，分母均為上年同期營收，避免損益接近零時百分比發散。公式重算沒有改變兩組共同命中數。新增 5 案僅來自 JBLU、ALK、ULCC。公司分群符號翻轉的兩項主要檢定，營收 Brier 和共同命中率的 Holm 調整 p 分別為 0.2344、0.25。

**單邊問題**　全部 12 個營收區外結果都低於基準。只用去年同期金額的營收條件 Brier 0.11179 已優於兩組模型。事後加入的永遠偏低對照直接命中 12/12。不能以此聲稱具備雙向優勢。營業利益區外也只有一次偏高。

**失敗例**　ALGT 2025 預測營業利益 +76.03 百萬美元，實際 −67.489。即使判對低於延續基準和最大費用貢獻，仍會漏掉由盈轉虧。該期報表另列特殊費用淨額 117.924 百萬美元。此為事後核對，沒有把費用補回預測。[ALGT 10-Q](https://www.sec.gov/Archives/edgar/data/1362468/000136246825000042/algt-20250630.htm)

### 封存

- 2024 [輸入](../../../benchmarks/airline_inputs_2024.json) · [匿名題面](2024/plan.json) · [原文](2024/answers.json) · [計算](2024/predictions.json) · [逆轉條件](2024/thresholds.csv) · [實績](../../../benchmarks/airline_outcomes_2024.json)
- 2025 [輸入](../../../benchmarks/airline_inputs_2025.json) · [匿名題面](2025/plan.json) · [原文](2025/answers.json) · [計算](2025/predictions.json) · [逆轉條件](2025/thresholds.csv) · [實績](../../../benchmarks/airline_outcomes_2025.json)
- 2024 年紀錄另含 4 次在本地初始化即失敗的啟動紀錄。這些請求未取得模型答案。完成回答後依輸入雜湊重用，不選擇重抽。兩年申報按公司指定口徑保留，示例包含 ALK 併購前後及 ALGT 定期客運里程配合合併費用，敏感度分開列出。JBLU 2023 Q2 燃油科目當期與次年重列數不同，輸入保留當期版本。

## 合成識別試驗

[配對設計](twins.md) · [情境及標籤](twins/worlds.json) · [逐對結果](twins/pairs.csv) · [訊號精度](twins/precision.csv) · [捨入設計](twins/rounded/protocol.md) · [拒答與誤判](twins/rounded/scores.csv)

這兩輪另外各執行 16 次批次模型推論。64 個合成情境共享 16 個真實資料基準，不能計入真實財報樣本數。32 對同額、反向主因的題目在完整資料下，兩組都是 32/32，達到天花板。隱藏唯一識別線索時，確定性逐題解法只能命中每對一側。整數載客率下，40 案可判、24 案應保留兩個解釋，兩組皆 64/64。完整試驗和捨入試驗使用不同任務，請勿直接比較準確率。詳細條件與結果見報告。

## 重算

在 58976b8 分支版本上套用本次研究檔案，於根目錄以 Python 3.12 執行。使用已存模型答案時預設零新增推論，未選配任何金鑰。

```sh
python -m pip install -r requirements.txt numpy==2.3.5 scipy==1.17.0 pydantic==2.13.4
export OPENBLAS_NUM_THREADS=1
python -m research.airline_scenarios 2024
python -m research.airline_scenarios 2025
python -m research.airline_evaluation
python -m research.airline_precision
python -m research.airline_diagnostics
python -m research.airline_abstention_score
python -m research.airline_report
python -m pytest -q tests/test_airline.py tests/test_historical_covariance.py tests/test_joint_forecast.py tests/test_joint_transfer.py tests/test_statement_scenarios.py tests/test_identification.py --tb=short
```

報告文字針對此封存資料。手工轉錄後按期別、相鄰比較欄及會計關係檢查。捨入與分項重分類可能影響個案。若使用新資料，需另外保存目錄、更新案例及檢查敘述。
