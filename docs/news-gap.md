# 新聞預期差與股鏡回放

本功能獨立於預設假說生成和前瞻登錄。配對 [股鏡研究分支](https://github.com/ChiShengChen/tw-stock-radar/tree/research/news-gap-v1/docs/news-gap.md)。先在股鏡打開 news-gap.html 選一篇調查，匯出輸入，再用分析師身分於 Desk「新增預測 → 新聞預期差」匯入並重算。舊工作區需由管理員確認 settings.json 中該租戶允許 news.cnyes.com，重啟 Desk 後才生效。

研究服務及 Desk 都提供 `POST /api/hypogen/v1/news-gap`，後者需要分析師 Bearer 憑證。輸入僅含 code、fy、prior、eps、n、source、published、received、as_of、closes。限同年度正值 EPS，至少三人，明確時區。closes 的七筆 day、issuer、taiex 分別為發表前六次收盤、收件日後第一個交易日收盤。股鏡依加權指數日曆配對。直接呼叫 API 時使用者需確認中間無缺日、來源內容與行情正確。API 不讀取網址。傳入結果欄位會被拒絕。

## 假說與反證

以股價除以指數的比值 R 表示相對價格。假設相對本益比不變，五個交易日前的前值乘以 R 的累積變化倍數，得到價格隱含 EPS 代理值。前值取自本篇報導，無法確定它正好是五日前可交易的市場共識。

- 修正 = log(新中位數 / 舊中位數)
- 事前走勢 = log(發布前最後 R / 五個交易日前 R)
- 事件反應 = log(觀察日 R / 發布前最後 R)
- 預期差 = 修正 − 事前走勢 − 事件反應

兩個絕對值（修正與預期差）均達 0.0035 且同號才沿修正方向給假說。其他情況觀望。這是固定的研究門檻，未校準成預期報酬。相對估值變動、同時發生其他事件、調查落後價格都可能推翻解釋。驗證標的是下一開盤至第五日收盤的相對方向。

股鏡可選用 V20 對原文及差距提出競爭解釋。模型輸出不參與回測，當前規則也不聲稱已經找出因果效果。測試用 `python -m unittest discover -s tests -p test_news_gap.py`。
