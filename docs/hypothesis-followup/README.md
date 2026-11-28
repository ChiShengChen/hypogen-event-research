# 自動追問先導

要驗證的假設是，在相同模型和查證預算下，先寫出各個競爭解釋對同一觀察的預測，能提高一次查證就排除一個合理解釋的比例。

## 方法

- 用[累計期間評測](../guidance-ytd/README.md)封存的 12 家發行人。每家有兩期真實公告。研究目標是用下一次公告區分合併美元口徑的末季隱含中點修正、期中實績差異與資料缺口。前三季已公布的數字與原展望分屬不同時點。對照使用原先封存的算式正解。
- 第一份公告的可得時點作為出題截點。三組用同一份第一期公告全文轉寫、研究目標與候選解釋。第二期公告與正解只給覆核。每組每家各用一次 `gpt-6.2-astra`、medium、120 秒、停用搜尋。三組依序比較自由提問、加入父問題與引文要求，以及再加入不同解釋的預期觀察與判斷更新。
- 一家發行人只有一次匿名 `gpt-6.2-sol` 覆核。三組的順序在六種排列間輪替。覆核只看提問和行動，停止時另看原因。立即查證只用第一期公告，等待可用下一期。只有判為能推進判斷、且可逐字核對引文的結果才計成功。另記錯誤排除與合理停止。至多 36 次出題、12 次覆核，至少 10 家完整三組覆核才比較各組表現。
- 這是便利樣本的回放，公告可得時間沿用原封存的日末代理。評測以指引和實績的可核對差異為限。覆核是模型模擬，評分用程式另核對引文字面和時點。

## 先導結果

36 次出題和 12 次覆核全部完成。原競爭解釋版本相對 QUD 有 0 勝、5 負。YETI、Home Depot、Target、Deckers 四案提早讀首份公告就能辨識舊基準缺件，但它們被派去等第二份公告，後一期無法補回舊預估。Workday 則問到封存範圍外的法說會。

工作台的版本因此把核對已可查的必要前提放在等待之前。同批新增 12 次修正版出題與 12 次匿名覆核，全部完成。修正版在上述五案都先查首份公告、並通過覆核。兩輪各組的錯誤排除為零，均未選擇停止。

| 一次查證能推進判斷 | 自由提問 | QUD | 競爭解釋 |
| --- | ---: | ---: | ---: |
| 原始先導 | 11/12 | 12/12 | 7/12 |
| 加入必要前提後，同批重新覆核 | 9/12 | 10/12 | 12/12 |

回歸沿用前兩組的原問題，它們在重新覆核時分數也有變動。修正版出題中位耗時 22.8 秒，兩個基準分別為 10.9 和 11.8 秒。後續用 16 家不同發行人複驗，加入只要求先查必要前提的對照，以及要求合理停止的案例。[跨發行人結果](holdout-report.md) · [預註冊](holdout-protocol.md)

## 重現

使用既有的 `output/guidance-ytd/cases.json` 及 `output/guidance-ytd/filings/`。封存後保留兩期公告區塊、送出請求、原始回覆、用量和逐案評分。報告可離線重建。

```bash
python -m benchmarks.hypothesis_questions_pilot --phase seal
python -m benchmarks.hypothesis_questions_pilot --phase run
python -m benchmarks.hypothesis_questions_pilot --phase report
python -m benchmarks.hypothesis_questions_prerequisites
```

原版先導的逐案結果位於 `output/hypothesis-questions-pilot/summary.json`。事後回歸沿用自由提問和 QUD 的已封存出題，只新增修正版生成和三組匿名覆核，結果位於 `output/hypothesis-questions-prerequisites/summary.json`。

研究方法參考 [QUDeval](https://aclanthology.org/2023.emnlp-main.325/)、[CREPE](https://aclanthology.org/2023.acl-long.583/) 和 [Contrastive Discovery](https://arxiv.org/abs/2611.14514)。
