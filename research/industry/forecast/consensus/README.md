# Tesla 四季共識對帳與第四季獲利門檻

**2026 Q3 的稀釋 EPS 是 0.22 美元。它低於平均預估 0.01 美元，卻高於中位數 0.01 美元。** 選擇比較基準會改變「優於預期」的判定。Hypogen 保留兩個統計量、樣本數和發布日期，將平均值作為主要比較點。

[四季計算結果](results.json) · [可匯入的全年快照](tesla.json) · [來源數字](inputs/) · [重播](replay.py) · [擷取與轉換](../../../../research_app/consensus_feed.py) · [測試](../../../../tests/test_consensus_feed.py)

## 從毛利到 EPS 的查核

各季共識來自 Tesla IR 彙整的賣方預估。點選季度可查看原始表格。實績採用 [Tesla Q3 2026 季報第 7 頁](https://ir.tesla.com/_flysystem/s3/sec/000162828026066738/tsla-20261021-gen.pdf#page=7) 的 GAAP 稀釋 EPS，單位為美元。結果公告日見 [Tesla 新聞稿](https://ir.tesla.com/press?view=all)。

| 財季 | 份數 | 平均 | 中位數 | 實績 | 實績減平均 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [2025 Q4](https://ir.tesla.com/press-release/earnings-consensus-fourth-quarter-2025) | 19 | 0.30 | 0.30 | 0.24 | −0.06 |
| [2026 Q1](https://ir.tesla.com/press-release/earnings-consensus-first-quarter-2026) | 20 | 0.16 | 0.14 | 0.13 | −0.03 |
| [2026 Q2](https://ir.tesla.com/press-release/earnings-consensus-second-quarter-2026) | 23 | 0.36 | 0.34 | 0.32 | −0.04 |
| [2026 Q3](https://ir.tesla.com/press-release/earnings-consensus-third-quarter-2026) | 23 | 0.23 | 0.21 | 0.22 | −0.01 |

下表每格均為「實績減共識平均」，單位為百萬美元。營業費用按支出正數列示，正差額代表花得比預期多。

| 財季 | 營收 | 毛利 | 營業費用 | 營業利益 |
| --- | ---: | ---: | ---: | ---: |
| 2025 Q4 | +408 | +857 | +501 | +356 |
| 2026 Q1 | +970 | +976 | +576 | +400 |
| 2026 Q2 | +652 | −627 | +479 | −1,105 |
| 2026 Q3 | −295 | +433 | +436 | −3 |

2026 Q3 毛利超出預期 4.33 億美元，額外營業費用達 4.36 億美元，幾乎完全抵銷。2026 Q1 則是營業利益高於預期，EPS 卻低於預期。要解釋這個差距，還得核對業外損益、稅額、稀釋分子調整與股數。不同科目的均值各自取整，2026 Q2 留有 100 萬美元尾差，程式會保留這項差額。

四季資料在 2026 年 12 月 15 日事後整理。這是單一公司的歷史對帳，沒有事前鎖定 Hypogen 預測，不能用來衡量選股或預測績效。原始共識的公開日期與本次取得日期分開記錄。已結束的財季只在對帳程式使用，避免將事後取得的數字放回舊報告。

## 一則可在年報驗證的問題

**若 2026 全年稀釋加權平均股數維持 35.39 億股，第四季能否為全年稀釋 EPS 分子再貢獻 8.051 億美元，讓全年 EPS 達到 0.90 美元？**

- [10 月 19 日的全年共識](https://ir.tesla.com/press-release/earnings-consensus-third-quarter-2026)早於第三季財報。這裡檢查當時的目標，後續市場預期可能已改變。同一來源的 7 月平均值為 1.25 美元，兩批受訪者可能不同。
- [第三季 10-Q](https://www.sec.gov/Archives/edgar/data/1318605/000162828026066775/tsla-20260930.htm)第 5 頁及每股盈餘調節表給出前三季累計營收 786.69 億美元、稀釋 EPS 分子 23.80 億美元、稀釋加權平均股數 35.39 億股。歸屬普通股股東的淨利為 23.78 億美元，與計算每股盈餘的分子有別。
- 按未取整的 0.90 美元門檻計算，全年需要 31.851 億美元的稀釋分子，扣除 23.80 億美元後還需 **8.051 億美元**。全年加權平均股數每增加 100 萬股，門檻提高 90 萬美元。
- 同一快照的全年營收均值為 1,071.30 億美元，扣掉前三季還需 **284.61 億美元**。兩個目標分別查核，不能用營收達標代替 EPS 達標。

年報公布後，以全年稀釋 EPS 分子除以實際全年加權股數檢查 0.90 美元，另記錄財報四捨五入後的 EPS。若比值低於目標，原目標未達。若全年股數或稀釋調整改變，應保留舊假設並用實際股數重算門檻。全年減前三季的分子差可能包含全年調整，不能直接視作第四季淨利。這個例子沒有獨立獲利預測，程式會留空模型與共識的差額。

## 在工作台重播

工作台的「財報轉譯」可匯入 [tesla.json](tesla.json)。研究標的填 Tesla，研究截點須晚於檔案實際取得時間，且在 2026 年底前。匯入會建立子版。也可設定 `RESEARCH_BASELINE_FILE`，讓新報告讀取同公司、同期間且在截點前取得的快照。若要核對歷史結果，以下指令會使用封存數字透過本機測試 API 重播，不需要外部模型。

```bash
python -m research.industry.forecast.consensus.replay
python -m pytest -q tests/test_consensus_feed.py tests/test_earnings_baseline.py tests/test_forecast_translation.py
```

## 建立自己的基準檔

每次擷取在服務外執行，報告生成不會臨時連網。下列第一行嘗試向固定的 Tesla IR 網址下載該季 HTML。若站方限制下載，第二行可改讀已取得的表格。第三行示範批次匯入其他公司的授權共識。

```bash
python -m research_app.consensus_feed --tesla 2026Q3 --book data.json
python -m research_app.consensus_feed --tesla 2026Q3 --table research/industry/forecast/consensus/inputs/2026Q3.tsv --book data.json
python -m research_app.consensus_feed --csv my_consensus.csv --book data.json
```

- 也可用 `--html saved.html` 載入已保存的 IR 網頁。此次驗證環境直接下載收到 HTTP 403。四季數字由公開網頁的表格整理為 TSV，下載與 HTML 解析路徑以模擬回應測試。TSV 的雜湊對應整理後的檔案。
- IR 解析器核對期別、年度、欄位次序及 GAAP 列。金額從百萬美元換算成美元，百分比換算成小數。單季欄和全年欄分開，Q4 表格上的年度為下一年。公告只有日期時採保守可用時間，等到次日 UTC 06:00。另保留網站日期。
- 擷取程式以這次讀取時間標記取得時間，不能倒填成事前快照。若資料尚未到可用時點，會拒絕匯入。同版本重複擷取保留最早的快照，同版本資料衝突時停止寫入。單一程序寫入，更新時以暫存檔替換。只應使用可提供給該報告讀者的資料。
- 既有歷史列及前三季實績會保留。上述命令只擷取共識。前三季實績可按 [範例](inputs/actuals.json) 中的 `interim` 物件放進基準檔的 `rows`，須有來源和真實取得時間。現階段限曆年、九個月累計、同合併口徑，按前三季股數不變反推。只有當營收與 EPS 的提供者、來源和發布時間都一致時，才會一併列出剩餘營收。
- 其他公司批次 CSV 採下列 UTF-8 標頭。期間用 `quarter` 或 `year`，只接受合併報表。會計口徑使用 `US_GAAP`、`IFRS` 或 `adjusted`。指標為 `diluted_eps`、`revenue` 或 `gross_margin`。稀釋 EPS 按原幣每股，營收按原幣元，毛利率用小數。須提供平均值、中位數、估計份數、帶時區的公開時間、提供者及 HTTPS 來源。既有上下限報價仍使用[原匯入格式](../baselines/README.md)。

```csv
issuer,period_end,duration,basis,currency,metric,mean,median,count,published_at,provider,source
```
