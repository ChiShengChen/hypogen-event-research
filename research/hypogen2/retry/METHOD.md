# 重現補提比較

[研究結果](README.md) · [事前規則](PROTOCOL.md) · [逐題比較](CASES.md)

這裡的命中表示兩組評審都同意主指標抓到事件的關鍵經濟條件，且兩個仍可能成立的成因對同一可查指標有相反預期。沒有使用真實盈餘結果、報酬或交易資料。

## 從原始事件到雙評

1. 以合併後的 `2206d04` 為程式基礎。[00b11b3](https://github.com/ChiShengChen/hypogen-event-research/commit/00b11b3394745cdb0ed4627dbc9655c4f833e4ea) 封存[設計](design.py)、[事件](events.json)、兩種提示與[參考條件雜湊](lock.json)。本批 120 個事件和先前 P4、adaptive、focus 三批沒有重複的事件原文。六組出題者各貢獻 20 題，出題者沒有看到提示或舊題。
2. [f3dbe20](https://github.com/ChiShengChen/hypogen-event-research/commit/f3dbe20bb12417682b8c94abd15e5b0d9fe99aed) 固定[計分](score.py)。六份首稿 w1–w6 各含 20 題。每個工作階段只看到自己的題本。首稿的匿名代碼由 [packets](design.py) 對應回題號。重播時只傳公司、季度和原文，逐次檢查送給模型的資料和提示。
3. [9dba554](https://github.com/ChiShengChen/hypogen-event-research/commit/9dba5542c1638b75d6ad5161be67b5a607d5dd9a) 封存首稿和[補提清單](retry_lock.json)。分成 8、7、7 題，每份產生兩個順序相同的題本。直接重試 d1–d3 與經濟口徑補提 f1–f3 各自獨立作答。不告知首稿失敗原因或其他提案。A 直接重試的是相同 direct 提示，與較早的自適應選題引擎附上缺口再問的策略不同。
4. [事件參考](key.json)在完成全部回答後才與[初評題本雜湊](review_lock.json)一起放進版本庫。[重播程式](routes.py)對所有 120 題檢查 #169 的直接優先模式。每份有效主張投影到引文和 P4 共同欄位，移除額外理由、備案、驗證及路由資訊。兩組各三個獨立工作階段 u1–u3 和 v1–v3 分別評讀一次。共用提案沿用同一對票。各題本重新打散和編碼，仍可能從固定句型猜出方法。
5. 所有出題、作答與評讀都使用同一模型家族的獨立工作階段，靠隔離上下文和讀取指示分工。本輪沒有真人或跨模型驗證。每份題本是批次作答，不能排除同批回答間的影響。按公司成對交換標籤的檢驗假設對間獨立且兩種方法在虛無假設下可以交換。

## 另查因數字退回的首稿

看到退回原因後才加入[診斷](rejected.py)。在主評之外，兩位新評審看相同的 22 份首稿、原始事件、事前條件及未對上的數字，各自核對全部數字與經濟判斷，不看補提結果。這批答案明知是因數字退回，並非對退回狀態盲評。參見[題本雜湊](diagnostic_lock.json)和[逐題評語](diagnostic.json)。

- `literal` 表示所有問題均屬寫法、等值單位或誤切詞。
- `derived` 包含可由題面計算的量、比例單位或非實績的算式常數，且沒有一項缺乏依據。
- `unclear` 表示至少有一項在來源、語意或單位上不清楚，或存在額外假設。

兩位評審都接受數字來源也不能取代對計算式、來源欄位和語意的機械驗證。原本被拒的首稿不會因診斷票而回到產品或主試驗。

## 離線驗算

從專案根目錄執行。環境需能匯入 research_app、tiktoken 和 o200k_base 詞表。除原始資料外不需要呼叫模型。首兩行比對封存結果，有差異就停止。第三行重建逐題 Markdown。

```sh
python -m research.hypogen2.retry.score
python -m research.hypogen2.retry.rejected
python -m research.hypogen2.retry.cases
python -m pytest -q tests/test_equal_retry.py
```

[總表](results.json)內 original 是原有 direct 首稿，shared 是加上共用季度規則的首稿，retry 和 economic 分別是 A 和 B，deployed 是 #169 的 direct_first 選項。這個代號只代表重播現有程式，並未部署網站。[逐案紀錄](cases.jsonl)可用各列的 sheet 和 alias 對回回答，用 votes 中的 sheet 和 id 對回評語。可見 tokens 按逐題提示加換行、精簡題目與精簡回答合計，含匿名代碼。批次共用的執行指示、工具、內部推理、回覆 schema 和評審不計入，不能當作實際 API 帳單。
