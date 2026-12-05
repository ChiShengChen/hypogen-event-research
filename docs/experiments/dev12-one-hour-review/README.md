# 一小時企業研究選題實驗：12 案開發集

在同一份企業事件公告下，哪個第一順位假說值得研究員花一小時優先查證？本次開發實驗比較原生 Hypogen V12 與 Astra 一般反思，並測試一次只改候選排序的修訂。

## 真人評分與決定

| 第一順位的選法 | Hypogen 勝 | 平手 | Astra 一般反思勝 | 淨勝率 |
|---|---:|---:|---:|---:|
| V12 原排序 | 2 | 4 | 6 | −33.3% |
| 重排序 | 3 | 6 | 3 | 0% |

淨勝率為（Hypogen 勝場 − Astra 一般反思勝場）÷ 12。重排序後，五個事件換了第一順位並重新投票，結果為一勝、三平、一負。其餘七案的兩張題卡都相同，沿用原票，為兩勝、三平、兩負。

重評前訂下的門檻是開發集勝場多於負場才進正式評估。新版三勝三負，本輪結束，保留 V12 基準，60 案正式測試未啟動。

## 設計與限制

開發集涵蓋財報、產品或定價、供應或產能、監管或競爭，各三案。每個方法讀取相同的事件當日公告摘要。真人以手機閱讀精簡版題卡，每案從兩個首選假說擇一，也可投平手。

重排序固定每案原有的三條 Hypogen 候選和 Astra 對照。每條候選最多四分，依據文字是否提到公開紀錄與觀察指標、公開紀錄與歷史參照、明確比較，以及預測和推翻條件共用的指標。同分時沿用原來順序。這些文字特徵無法判定資料當日是否已取得，也沒有實測查核工時。

另有同一模型家族的獨立評審閱讀完整欄位，只評原排序，在主比較的 12 案均選 Astra 一般反思。真人在重評前已看過上一輪解盲；兩輪差異屬於同一開發集上的描述性結果。

## 排序器與彙總資料

- [各評審、各方法的勝／平／負（CSV）](aggregate-results.csv)
- [實驗使用的離線排序器（Python）](one_hour_rerank.py)

排序器讀取 UTF-8 JSON。最外層用事件 ID 作為鍵，每個事件放一至三條按原順位排列的候選，每條包含 `mechanism`、`condition`、`prediction`、`invalidation` 四個文字欄位。執行後會輸出各候選的指標與分數，以及從零起算的首選索引。請在 repo 根目錄執行。

```sh
python3 docs/experiments/dev12-one-hour-review/one_hour_rerank.py candidates.json
```

原生 V12 基準 commit 為 `9a5bf888fbb6d3304237927e3f7fb66273532068`。本目錄的排序器 SHA-256 為 `d0c519aa452e895636ee3e34e455ab801a533e3c84f80b900f3e2685f1cf0f05`。

## 逐案原票與完整封存檔

- [兩輪逐案結果](results.md) 列出每個事件的新舊結果、重新評分或沿用的票源，以及重評題目的 A/B 對照。
- [第一輪逐案原票與 A/B 解盲表（CSV）](baseline-results.csv) 可直接在 GitHub 閱讀。[第一輪規約](baseline-protocol.md)
- [第二輪真人原票](rerank/human-locked.json)、[A/B 解盲對照](rerank/key.json)、[手機評分卡](rerank/ballot-mobile.md) 和 [排序修改規約](rerank/protocol.md) 可逐題核對。對照表的值是各案 Hypogen 所在的一側。
- [第一輪完整生成與盲評封存檔](Hypogen_dev12_sealed_replay.zip) 收錄事件輸入、候選、呈現給評審的原文、模型原票及檔案雜湊。[第一輪解盲封存檔](Hypogen_dev12_unblinded.zip) 收錄真人與模型原票、兩份 A/B 對照和逐案分數。

### 從原票重算

在 repo 根目錄以 Python 3.10 以上執行。程式會驗證封存檔內的雜湊、逐案原票與 A/B 對照，並用相同排序器重選候選，輸出兩輪真人成績和第一輪三組模型比較。

```sh
python3 docs/experiments/dev12-one-hour-review/replay.py
```

| 封存檔 | SHA-256 |
|---|---|
| `Hypogen_dev12_sealed_replay.zip` | `4c70aa30b737638682d08bcba756e124d5bebd8380d105599112a1fea4347133` |
| `Hypogen_dev12_unblinded.zip` | `436a2872d6ea041c5e08cd6555a6ebdcac486e21253df21597e1faea897ed7f8` |
