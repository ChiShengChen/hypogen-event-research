# 跨季追蹤

一份研報做完以後，可以把它當時的預估留在原位。下一季財報進來時，Hypogen 會逐項比較預估與實績，依新公布的下一季指引重算尚未結束的財季，並核對事前寫下的條件。每次追蹤都另有截止時間與快照編號，原稿與其簽核紀錄保持不變。

## 在工作台重播 ASML

依[分析師研報](analyst-notes.md)啟動離線工作台。在 [ASML 盈利預測](http://127.0.0.1:8000/?example=asml-earnings) 選「生成離線分析師研報」，展開「跨季追蹤」，在「追蹤模式」選「ASML 雙季示範」。依序切換「回放時點」，每次只會收到當時可用的數值。可下載該時點的 HTML、JSON 或在瀏覽器列印。

| 截止日（UTC 日末） | 新增資訊 | 2025 Q1 營收（百萬歐元） |
| --- | --- | --- |
| 2024-10-15 | Q3 研報封存 | 原估 6,000 |
| 2025-01-29 | Q4 公告給出下季營收 7,500 至 8,000、毛利率 52% 至 53% | 採中點修正為 7,750，尚無實績 |
| 2025-04-16 | Q1 實績與原估、修正值對照 | 實績 7,742，原估低估 1,742，修正後高估 8 |

資料來自原有 [Q3 案例](../research_app/examples/asml-earnings.json)、[Q3 公告](https://www.sec.gov/Archives/edgar/data/937966/000093796624000022/pressreleasequarterlyresul.htm)、[Q4 公告](https://www.sec.gov/Archives/edgar/data/937966/000093796625000003/pressreleasequarterlyresul.htm)及 [Q1 公告](https://www.investor.asml.com/news-releases/news-release-details/q1-2025-financial-results)。[兩份後續資料](../research_app/examples/coverage/asml.json)是人工整理的結構化摘要，採用公告日末作為回放時間。原估採用專案歷史案例的模型假設。

Q3 的新訂單下降，Q4 回升，符合原稿複合反證條件中的一項。要判斷是否應撤回需求持續轉弱的假說，仍需查在手訂單與驗收。可比較修正前後誤差的只有一季，修正使用了較晚的公司指引。這次驗證的是資訊可用時間與計算流程，不能推論相同資料下的模型優勢或事前績效。

## 追蹤自己的公司

1. 在附有盈利計畫與基準情境的研報中開啟跨季追蹤，選「實際追蹤」或「歷史回放」。可在看到結果前登記支持或反證門檻，工作台一次登記一項，API 一批最多八項。每份稿件每種模式只接受一批。
2. 在「匯入下一份財報」填寫單季 JSON，或由既有資料流程送入公司層級的 API。工作台的輸入框只放單一公告物件。可複製範例陣列中的一個物件調整。
3. 核對公告原文、表格位置、財季、營收單位和時間後送出。相同公司、幣別、會計基礎和模式的研報共用一份同季公告。完全相同的輸入可以重送，衝突值會拒收。此版本只納入首次公告，不支援覆寫或重編。
4. 在「同公司歷次研報」開啟其他版本，或指定截止日期核對過去的判斷。匯入當下會回傳更新結果，其他已開啟的頁面可按「更新追蹤」。

系統以匯入作為觸發點，沒有背景爬蟲或外部排程。讀取與重算均在本機執行，不需要模型。只接受已轉錄的結構化資料，網址不會被自動下載或用於驗證原文。匯入者應確認申報資料來源與轉錄正確性。服務沿用工作台的本機信任範圍，不應將可寫入的介面直接公開。

## 資料和時間規則

| 模式 | 原稿起點 | 公告可用時間 |
| --- | --- | --- |
| live | 原稿資料截止與稿件建立時間中較晚者 | 取得與實際匯入時間中較晚者 |
| historical_replay | 原稿資料截止 | 轉錄的取得時間，供事後回放 |
| example | ASML 範例原稿資料截止 | 範例公告日末，只讀，不寫入實際紀錄 |

- 只接受發行人名稱相同（略過大小寫及前後空白）、同幣別、同會計基礎的合併單季資料。公告必須晚於原稿起點，且發布不早於財季結束，取得不早於發布。若標的同名，資料端應以穩定的唯一識別碼命名。
- 只在取得指引時下一季尚未結束，且仍早於該季實績公告時修正。原稿必須已有該季基準預估。以公司營收及毛利率指引中點更新，沿用該季原估的營業費用、稅、業外及稀釋股數。指引不足或有歧義時保留原估。
- 實際追蹤的手動條件須在該季結束前登記。匯入任何目標季度實績後不可追補條件。自動解析僅涵蓋有來源的「新訂單回升」條件，其他文字條件由使用者指定門檻或人工覆核。未披露的數值保持未決。門檻僅產生訊號，不會自動批准研報。
- 誤差為實績減預估。原情境範圍取三種情境的最小與最大值。基本 EPS 不與稀釋 EPS 配對。未提供相關口徑的實績時不計分。

設營收與毛利率分別為 R 和 m，下標 a 表示實績，f 表示某一版預估。營收對毛利的影響為 (Rₐ − R𝒻) × m𝒻，毛利率影響為 Rₐ × (mₐ − m𝒻)。兩者加上「公布毛利 − Rₐ × mₐ」可對回毛利差額，保留揭露精度與四捨五入影響。淨利差扣除毛利差後的餘額統列為其他淨影響。個別費用、稅或業外原因仍需其他證據。

## 串接資料流程

`POST /analyst-coverage/releases` 接受 `{"mode":"live","release":{...}}`。不必提供稿件 ID。系統選取公告前最近一份口徑與季度符合的稿件，回傳 `receipt`、`eligible_notes` 和 `coverage`。同一次公告只保存一次。沒有符合的原稿時回傳 422。

| 欄位 | 定義 |
| --- | --- |
| issuer、period_end、currency、basis | 與原報告一致的公司、財季末、三碼幣別及 US_GAAP、IFRS 或 adjusted |
| duration、scope、scale | 固定 quarter、consolidated。金額可用 units 或 millions |
| source_url、locator | HTTPS 原始公告網址與表格、行列或段落位置 |
| published_at、obtained_at | 含時區的 ISO 8601 時間 |
| actual | revenue 必填。可另給 gross_margin_pct、gross_profit、net_income、operating_income、net_bookings、diluted_eps、basic_eps |
| guidance | 選填。下一個財季的 period_end、revenue 與 gross_margin_pct，後兩者各填下限和上限的陣列 |

金額倍率不套用於每股數字及百分比。毛利率 51.7% 的輸入為 51.7。試算回傳金額採原幣單位，HTML 以百萬原幣呈現。請以十進位字串傳送數字。

對單份稿件，使用 `/reports/{id}/revisions/{v}/analyst-notes/{memo_id}/coverage`。

| 方法與相對路徑 | 行為 |
| --- | --- |
| GET | 指定 mode 與選填的 as_of，回傳完整時點快照 |
| GET /exports/html | 以相同 mode 與 as_of 產生列印版 |
| GET /history | 取得指定截止時間前同公司同口徑的研報，最多 50 份 |
| POST /releases | 限定該份原稿，傳入 mode 與 release |
| POST /checks | 登記該份稿件的條件，金額門檻一律用原幣單位 |

登記格式範例使用歷史模式。

```json
{
  "mode": "historical_replay",
  "signals": [
    {"angle": 1, "period_end": "2024-12-31", "metric": "revenue", "op": "gt", "threshold": "9000000000", "implication": "support"}
  ]
}
```

MCP 使用 `analyst_coverage_receive` 自動配對，或以 `analyst_coverage_register`、`analyst_coverage_import` 指定原稿。使用 `analyst_coverage_get`、`analyst_coverage_export` 讀取或保存某個時點。寫入重試時沿用同一個 request_id，取得最新狀態請重新讀取。

驗證可執行 `python -m pytest -q tests/test_analyst_coverage.py`。
