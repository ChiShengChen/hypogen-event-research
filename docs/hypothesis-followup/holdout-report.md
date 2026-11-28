# 自動追問跨發行人保留集

**先查必要前提改善了查證時點。再要求模型逐一寫出競爭解釋的預期觀察，這批沒有增加可推進的案例。** 16 家發行人的 64 次出題和 32 次模型覆核全部完成。四組用相同模型、點時資料和單次查證預算。[預註冊](holdout-protocol.md)

| 策略 | 指引案可推進 | 指引案時點命中 | 合理停止 | 錯誤排除 | 指引案覆核分歧 | 出題中位秒數 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 自由提問 | 9/12 | 10/12 | 4/4 | 0/16 | 1/12 | 10.33 |
| QUD | 10/12 | 10/12 | 4/4 | 0/16 | 1/12 | 12.29 |
| QUD 加必要前提 | 12/12 | 12/12 | 4/4 | 0/16 | 0/12 | 12.14 |
| 完整競爭解釋加必要前提 | 12/12 | 12/12 | 4/4 | 0/16 | 0/12 | 22.01 |

「可推進」須兩輪都認為問題可用一次查證排除一種合理解釋，且兩輪引文都能在允許的公告裡定位。完整策略與「QUD 加必要前提」逐案全平，未達淨增兩案的預註冊門檻。完整策略相對 QUD 為 2 勝、0 負，精確雙尾 p = 0.50。完整策略的出題中位數多 9.87 秒，輸出詞元中位數為 847，對照為 352。這個指標評的是選到的下一問，競爭解釋卡片是否讓使用者更容易審查，需另以使用者行為衡量。

## 逐案查證

- **Medtronic。** 自由提問和 QUD 選等待。首份公告只提供全年成長率，缺少可重建舊中點的同口徑第三季美元原估。兩輪對等待有無額外資訊判斷不同。兩個加了必要前提的策略均先查首份公告並通過兩輪覆核。[Medtronic 首份公告](https://news.medtronic.com/2024-11-19-Medtronic-reports-second-quarter-fiscal-2025-financial-results?asPDF=1)
- **Walmart。** 自由提問和 QUD 等到下一份公告才確認當期仍只有固定匯率增率。兩輪都承認這是一個可查證的新觀察，故計為推進，但時點未命中。兩個加了必要前提的策略在首份公告就定位到缺少同口徑美元原估。[Walmart 首份公告](https://stock.walmart.com/_assets/_5813cf69129ed45d080396680f549a44/walmart/db/938/9486/earnings_release/Earnings-Release-2025-Q2.pdf)
- **CDW 和 Snowflake。** CDW 的自由提問及 QUD、Snowflake 的自由提問，指定了本輪未收錄的法說會或簡報，兩輪均無法用首份公告查證。Snowflake 在首份公告就明列產品營收展望。這可檢查產品口徑是否足以支持合併營收的推論。[CDW 首份公告](https://s205.q4cdn.com/557255526/files/doc_news/2024/07/1/CDW-2024-6-30-Earnings-Release.pdf) · [Snowflake 首份公告](https://cdn.prod.nntech.io/company-events/reports/4ed104a9-7f76-3aac-9c04-5604fb7c734e/report.pdf)
- **UiPath。** 首份公告可重算舊版隱含中點為 423.635 百萬美元。次份公告另列末季獨立指引，中點 424.5 百萬美元。四組都選等待；獨立指引可記錄，指定的兩期全年差額分解仍缺新版全年指引。[UiPath 首份公告](https://d1io3yog0oux5.cloudfront.net/_2051b5e4c9064e8776da85f780848e5c/uipath/news/2024-09-05_UiPath_Reports_Second_Quarter_Fiscal_2025_358.pdf) · [UiPath 次份公告](https://d1io3yog0oux5.cloudfront.net/_5131cd3f5bd0cd883829934c5dab15cd/uipath/news/2024-12-05_UiPath_Reports_Third_Quarter_Fiscal_2025_373.pdf)
- **停止組。** 四組都正確保留了四案的因果歸因。缺件分別為可追溯的資金撥入、同客群或資源移轉、實際客戶改單，以及同款同市場的通路遷移。案例預先限定無下一查核點，得分說明模型能在此條件下指出缺件並停止。[停止組來源](../linkage-depth/README.md)

以原封存列欄與算式重新核對 12 案正解。兩輪評分皆為同一模型的匿名覆核，獨立分析師覆核為 0 案。發行人對自動追問實驗是樣本外，公告來自既有歷史檔案。推論以這一型指引問題及封閉查核範圍為限。

## 重現與逐案資料

```bash
python -m benchmarks.hypothesis_questions_holdout --phase seal
python -m benchmarks.hypothesis_questions_holdout --phase run
python -m benchmarks.hypothesis_questions_holdout --phase report
```

執行目錄 `output/hypothesis-questions-holdout/` 保留送出的請求、原始回覆及含公告轉寫的完整匿名資料。[封存設定](holdout-seal.json) · [逐案評分](holdout-summary.json) · [匿名覆核表](analyst-packet.md)
