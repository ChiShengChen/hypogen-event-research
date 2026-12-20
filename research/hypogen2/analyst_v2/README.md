# 分析師 V2 · 量價、毛利率與盈虧轉折

V2 處理當期尚未結束的單季損益。兩版共用 V1 的營收預測、股數推估、財報驗證和月報可見時間。V1 的四季情境與估值保留原樣。這批結果是歷史回放，不能驗證未來的預測能力。

## 重現與使用

在專案根目錄安裝原本的依賴後執行以下指令。

```sh
sha256sum --check research/hypogen2/analyst_v2/manifest.sha256
python -m research.hypogen2.analyst_v2.replay | diff - research/hypogen2/analyst_v2/results.json
python -m research.hypogen2.analyst_v2.replay --csv | diff - research/hypogen2/analyst_v2/audit.csv
python -m research.hypogen2.analyst_v2.stability | diff - research/hypogen2/analyst_v2/stability.json
python -m research.hypogen2.analyst_v2.offline > Hypogen-Analyst-V2.html
python -m pytest -q tests/test_analyst_v2.py tests/test_analyst_numbers.py tests/test_tw_earnings.py
```

啟動原 Hypogen 服務，進入 `/workbench/analyst-v2`。逐季拆解可匯入自訂資料，離線 HTML 則只含預先計算的歷史案例。離線版內嵌所有實績，「揭示」是展示控制，不是盲測隔離。

| 路徑 | 用途 |
| --- | --- |
| `GET /earnings/tw/analyst-v2/2408?period=2025Q3&budget=2&stage=input` | 當時可見的輸入，可直接修改供 POST 使用 |
| `GET /earnings/tw/analyst-v2/2408?period=2025Q3&budget=2` | V1、V2 的單季試算與輸入摘要，預設不回傳實績 |
| `GET /earnings/tw/analyst-v2/2408?period=2025Q3&budget=2&stage=review` | 加入實績、公告來源、量價命中和 EPS 誤差拆解 |
| `POST /earnings/tw/analyst-v2` | 與 V1 相同的 Packet。只讀請求本身，不查資料庫或公司檔案 |
| `GET /earnings/tw/analyst-v2/backtest` | 主回測與分組 |
| `GET /earnings/tw/analyst-v2/stability` | 額外實驗，逐一排除公司與動態加權 |

## 數字從哪裡來

1. 以最近最多八季計算相鄰的營收、銷貨成本對數變化 x、y。排除營收對數變化小於 0.02 的分母，用 y/x 中位數限定在 0 至 1 之間作為成本彈性。歷史成本率越穩定，預測越接近成本隨營收同比例變動。偏離越大，預測越接近由彈性與歷史成本變動幅度限定的成本。明確毛利率指引優先。這些參數是建模假設。
2. 費用使用最近一期和三季中位數的平均，配上 0.25 的營收彈性。業外、稅及歸屬差異合計先用四季中位數。營業利益長期有一定比例的扣減且當季營益為正時，再混合歷史扣減比例。股數不穩定就不報 EPS。
3. 對同一預測，以 v 表示量的對數變化，價格與單位成本分別為 x − v 和 y − v。最小化三者除以各自歷史尺度後的平方和。成本波動作量的尺度，成本率波動作價的尺度，單位成本的尺度設為後者的一半，並設定下限。這是對量價的假設，無法唯一識別。固定單位成本、出貨量、單價的其餘路徑保留為反例。罰分增加一單位時若可翻轉方向，輸出敏感標記。
4. 以費用率減去營業利益以下的淨貢獻率，得到淨利歸零的毛利率。用過往逐季回推的淨利率絕對誤差中位數，上下調整毛利率，至少一個百分點。回推使用當時實際營收，量到的是給定營收的誤差。這不是統計信賴區間。只有前後季 EPS 到分位嚴格異號才記為轉盈或轉虧。
5. 逐季揭示後，先以估計毛利率計營收差額，再按實際營收換成實際毛利率。加入營業費用、營業利益以下和股數差異，分項加總等於預測減實際 EPS。分解順序會影響歸因，不能解讀為因果。

## 固定版本回測

[事前指定的比較流程](PROTOCOL.md)與[輸入雜湊](manifest.sha256)對應本機回放。V1 使用主線 05d8be4e 的原始程式與四個 2025Q3 案例。開發者已見過部分原始數字，未做盲測或獨立預註冊。沒有合併其他專案的 42 筆回放或鎖定的前瞻目標。下表每列都是相同的 **57 個新增公司季**。

| 當季月報 | 共同營收 MAPE | 毛利率 MAE（百分點）V1 → V2 | EPS MAE（元）V1 → V2 | EPS 季變動命中 V1 → V2 | 真翻轉命中 V1 → V2 | 誤報 V1 → V2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 10.71% | 11.41 → 5.18 | 1.610 → 1.000 | 29 → 38 | 2 → 2 | 6 → 1 |
| 1 | 5.49% | 11.41 → 4.72 | 1.526 → 1.079 | 34 → 39 | 2 → 1 | 6 → 2 |
| 2 | 3.16% | 11.41 → 4.74 | 1.464 → 0.991 | 32 → 40 | 2 → 3 | 6 → 3 |

查兩月時，沿用上季毛利率及 EPS 的誤差分別為 5.53 個百分點與 1.301 元。V2 比 V1 的毛利率更準 34 案，EPS 更準 33 案。按公司看，台積電、南亞科、旺宏 EPS 有改善，聯電、聯發科、友達退步。V2 估中 1/4 次轉盈及 2/4 次轉虧，漏判均為友達。15 案損益兩平壓力測試跨零，包含全部 8 次實際翻轉，另外 7 案沒有翻轉。不可將警示當成方向命中。

| 兩月資料的雙因素 | 可評 | 兩項全看增 | V1 固定單位成本對照 | V2 量 | V2 價 | V2 雙中 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 南亞科位元與公告 ASP | 15 | 3 | 2 | 11 | 10 | 6 |
| 台積電約當晶圓與每片合併營收 | 8 | 5 | 1 | 7 | 6 | 5 |
| 聯電晶圓與每片合併營收 | 5 | 2 | 3 | 4 | 3 | 2 |

V1 只列多個相容路徑，沒有首選。兩種每片營收代理都包含產品組合、匯率和其他業務。另 29 案沒有同口徑雙因素，均不進分母。南亞科的平盤以 0 記，模型以未四捨五入的季變化方向比對，絕對值小於等於 1e-9 視為 0。

原四案另列。查兩月後毛利率誤差 8.72 → 2.12 個百分點，EPS 誤差 1.589 → 1.040 元。南亞科 2025Q3 的 V2 EPS 依序為 −0.93、−0.15、+0.41 元，實績 +0.50 元。不能據此聲稱季初已知會轉盈。

## 資料邊界

* [逐筆紀錄](audit.csv)有 61 × 3 列。營收、損益為新台幣百萬元，EPS 為元／股。四家原有公司沿用 [V1 季報](../analyst_numbers/)和[月營收](../tw_earnings/)的來源及 EPS 口徑。聯電毛利與營業利益按揭露至一位小數的比率乘營收估算。
* [補充季報](quarters.json)逐筆列公司原始網址及可用日，2026Q3 止。友達與旺宏採基本 EPS，月營收採[證交所友達](https://www.twse.com.tw/pdf/ch/2409_ch.pdf#page=4)、[證交所旺宏](https://www.twse.com.tw/pdf/ch/2337_ch.pdf#page=4)的歷史月表，另補[南亞科 2020](https://www.nanya.com/en/IR/36/Monthly%20Revenue?Year=2020)。月表為滾動網頁，[儲存的讀數](months.json)用千元。月合計和正式季報可能因修訂、四捨五入略有差異，沿用 V1 容許度。友達 2024Q4 的差異約 32.27 百萬元。
* [量價標籤](drivers.json)與同公司同季的財報來源對應。2408 是出貨與 ASP 的方向序對，2330 是千片十二吋約當晶圓，2303 為有明確數字的季增百分率。可核對[南亞科 2022Q4](https://www.nanya.com/en/IR/16/Press%20Release?IRId=846)、[南亞科 2025Q3](https://www.nanya.com/en/IR/16/Press%20Release?IRId=10046)、[台積電 2026Q3](https://investor.tsmc.com/chinese/encrypt/files/encrypt_file/reports/2026-10/f83780000ddc0c3b48e57a87eab6814c4ab35058/3Q26%20ManagementReport.pdf#page=1)、[聯電 2026Q3](https://www.umc.com/zh-TW/News/press_release/Content/investor/20261028)。
* 友達 2024Q2 及 2025Q3 有併表範圍變化，依公告口徑保留公司整體損益。回放未取得所有當日版本。案例有時序及同產業相關性，勿將樣本數當作獨立重複試驗。

[穩定性壓力測試、數學界限與建議架構](STABILITY.md) · [主結果](results.json) · [額外實驗](stability.json)
