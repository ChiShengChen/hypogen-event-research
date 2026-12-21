# V17 重播與介面

[研究結果](README.md) · [比較表與分公司逐字稿](TABLES.md) · [逐題 CSV](cases.csv) · [預先固定規則](PROTOCOL.md)

## 本機重播

在已安裝研究專案依賴的 repo 根目錄執行。另需 tiktoken 的 o200k_base 詞表，查核原始 HTML 才需要 beautifulsoup4。無須呼叫模型。

```sh
python -m research.news_v17.score > /tmp/replay-v17.json
cmp /tmp/replay-v17.json research/news_v17/results.json
python -m research.news_v17.report
python -m unittest discover -s tests -p 'test_news*.py'
```

原始公告的網址、SHA-256、數值及日期見 [releases.json](releases.json)。依 SEC 使用規範取得對應檔案，按 SYMBOL_YYYY-MM-DD.ex 命名，保留原始位元組。執行 `python -m research.news_v17.verify_sources /path/to/exhibits`。金額為百萬美元。ZS 2026-11-23 僅為最後一期結算，未使用的財測與輔助欄留空。雜湊與重解析只能核對版本與可重現性，仍可能有財務語義誤讀。

[trial.py](trial.py) 的 collect 僅在另存的乾淨目錄、移除舊 seal 與快取後，才可另做新實驗。會建立 250 個 CLI 工作階段並消耗模型額度。重播時不要執行。此輪為因應記憶體限制分組排程，降低併發，僅無回答的傳輸失敗可重試。更正前已作答而輸入不符的結果不參與分析。工作階段 ID 只存雜湊。所有輸出上限事後以可見文字驗證，內部推理、快取與執行時間不保證相等。

## 計分

營收與成本都以切點當季營收為 100。三個劇本各選成本 C 和毛利率 m（小數），由 R=C/(1−m) 推導營收。機率為正整數百分點，合計 100，營收嚴格遞增。等式只保證帳面相容，無法驗證價格或數量敘事。兩次獨立首答各佔一半質量。stat 是 V15 轉折加權統計，empirical 為四次歷史財測誤差等權，full 是兩次連續劇本的合併，fixed 再將 full 與 stat 各取一半。V17 對相同兩組分布學習連續權重。

每題以離散 CRPS 的成對距離公式和 CDF 積分交叉核對。若 F 為統計分布、G 為 AI 分布，H 是實現值的階躍函數，混合增益為

$$
L(F)-L((1-w)F+wG)=wA-w^2B,\quad A=2\int (H-F)(G-F)\,dx,\quad B=\int (G-F)^2\,dx.
$$

由 w=0、0.5、1 三點恢復係數。歷史同組係數以 8 筆全域虛擬樣本收縮，全域以 4 筆 A=B=0.5 收縮，取 A/(2B) 並限制於 [0,1]。同一筆已結算資料可能同時影響同組與全域均值。這是對過去損失的正則化估計，沒有保證下一題增益。每題重新篩選 published 早於切點的紀錄，拒絕同日資訊。依公布日滾動更新，因此後段測試可使用較早已揭曉的結果。

supported 表示過去兩次只往前尋找輔助強度最近鄰，平均預測財測偏差優於歷史平均法，且最新強度與舊值最小差距不超過 0.10。只有兩次驗證，視為分層假說。遮蔽組只在模型端移除四題各自最後一個輔助值，保留原分組與權重。無法排除批次互相影響。差值衡量這項提示干預的預測價值。

## 次要診斷

- contrast 以兩條 CDF 差的平方積分為距離。cross 是四組完整與遮蔽的兩兩距離平均，within 是兩個條件各自重答距離的平均。excess 扣除組內波動，獨立同分布抽樣下估計平均 CDF 差異的平方積分。有限樣本可為負。只計四次回答均有效的題目。預測改變不意味改善。
- components 只在 V16 和 full 兩次回答都有效時比較未混合的成本與毛利率 CRPS。absolute 將每個 full 劇本的營收誤差拆為成本項和毛利項，先以真實毛利率替換成本，再用預測成本替換毛利率，依劇本機率平均絕對值。兩項可能抵銷，拆分順序會影響歸因。
- coverage 與 width 為 V17 離散第 10 至 90 百分位的命中率和平均寬度。outside 依實現值是否落在 V16 八方案範圍之外分層，只能事後解讀。這些診斷不參與排選。

## Core 與 Desk

POST `/api/hypogen/v17/scenarios`。Desk 使用 analyst 權限。端點不代呼叫模型、不寫入回饋。下例直接從封存建立單題請求。

```python
from research.news_v17.trial import read, packet
from research_app.news_v17_api import forecast, Request
firm = read("releases.json")["QCOM"]
req = Request(as_of=firm["rows"][9]["date"], **packet(firm, 9))
print(forecast(req)["prompt"])
```

history 恰五列，每列依序是營收、下季營收財測下限、上限、營業成本、輔助值。replies 接受兩條單題 JSON 字串，內容各為三列 [機率百分點,成本指數,毛利率百分數,解釋]。可另送 masked_replies 兩條。records 可傳入過去經 settle 計算的 published、key、a、b，呼叫端須確保來源正確且不重複。無紀錄時權重為 0.5。介面只回傳研究預測，未改變任何交易預設。
