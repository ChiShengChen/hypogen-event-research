# V13 · 從財報生成營收分布

Core 和 Desk 支援 POST `/api/hypogen/v13/scenarios`。Desk 需 analyst 權限。輸入只有 `filings`，依公布日期遞增的 5 到 80 季 V12 Filing。每列須含 date、sales、dc、cost、opex、profit、net、inventory、receivables、guide。金額以百萬計，dc 是資料中心營收，guide 是當期公布的下季營收財測。呼叫者須提供連續且當時已公開的資料，服務只檢查日期順序與欄位，無法核實公布時間或修訂。

- `empirical` 為主要分布。把每季實際營收除以前一季給的財測，再乘以最新財測。每筆等權，date 對應誤差實現日。mean 使用這個分布。
- `raw` 為閱讀用摘要。依誤差排序後分組，組數採 V12 的四分位距規則，上限為已結算季數。各組用中位營收比與資料中心對其他業務營收比的中位變化倍數推估，機率按筆數累計四捨五入。每列依序為整數百分比、資料中心、其他業務、機制類別、條件說明。兩項營收以最新一季總營收為 100。source_dates 對應各組資料，重複值可能產生相同情境。
- trace 保留 V12 診斷，並未用挑選的假說調整分布。沒有外部模型呼叫、因果歸因或市場共識估計。V12 手動入口保留。

## 歷史重播

使用 [股鏡 V12 已使用的 NVIDIA 資料](https://github.com/ChiShengChen/tw-stock-radar/blob/4e505586f08b2962859bf9d5de146fe192b65e2e/research/news_v12/releases.json)。從第 5 季開始，每次只傳當下已知財報，預測下一季。忽略新聞文字。從專案根目錄執行

```sh
python -m research.news_v13.replay /path/to/releases.json
```

18 季平均 CRPS（最新季營收為 100，越低越好）

| 方法 | CRPS |
| --- | ---: |
| 公司財測單點 | 8.949 |
| 完整歷史分布 | 5.152 |
| 精簡劇本 | 5.259 |

完整分布在 15 季優於財測單點，13 季優於精簡劇本。單一公司且資料已看過，無法據此主張跨公司泛化或優於 Astra。下次應在未用過的公司比較完整分布、精簡劇本與同資訊模型，另評估分業務誤差。未改交易設定與前瞻登錄。
