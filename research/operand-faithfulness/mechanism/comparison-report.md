# 同公告的直接作答與舊版 Harness

固定先前評過的 7 家發行人，完成 7/7 家配對。 有效回覆 14/14。兩組看到同一份完整公告區塊，每案各一次 Astra。

| 處理 | 新舊、差額三數全對 | 精確抵消 |
|---|---:|---:|
| 直接 Astra | 7/7 | 0/7 |
| 原樣舊 Harness | 0/7 | 6/7 |
| 只替換前次累計 | 0/7 | 0/7 |
| 只替換最新累計 | 0/7 | 0/7 |
| 替換前後累計 | 7/7 | 0/7 |

有 6 家發行人的同額抵消在替換前後累計後消失（Dynatrace、Informatica、Qualys、Vertex, Inc.、Workiva、Yext）。
預註冊門檻達標，門檻為至少六家配對、至少兩家重現可歸因的精確抵消。

## 逐案有號誤差

每格順序為前次、最新、差額。單位美元。空值代表沒有可比較的輸出。

| 發行人 | 純 Astra | 舊 Harness | 只替換前次 | 只替換最新 | 同時替換 |
|---|---|---|---|---|---|
| Dynatrace | 0 / 0 / 0 | +399,220,000 / +399,220,000 / 0 | 0 / +399,220,000 / +399,220,000 | +399,220,000 / 0 / -399,220,000 | 0 / 0 / 0 |
| GoDaddy | 0 / 0 / 0 | — / — / — | — / — / — | — / — / — | 0 / 0 / 0 |
| Informatica | 0 / 0 / 0 | +388,607,000 / +388,607,000 / 0 | 0 / +388,607,000 / +388,607,000 | +388,607,000 / 0 / -388,607,000 | 0 / 0 / 0 |
| Qualys | 0 / 0 / 0 | +145,805,000 / +145,805,000 / 0 | 0 / +145,805,000 / +145,805,000 | +145,805,000 / 0 / -145,805,000 | 0 / 0 / 0 |
| Vertex, Inc. | 0 / 0 / 0 | +156,781,000 / +156,781,000 / 0 | 0 / +156,781,000 / +156,781,000 | +156,781,000 / 0 / -156,781,000 | 0 / 0 / 0 |
| Workiva | 0 / 0 / 0 | +175,667,000 / +175,667,000 / 0 | 0 / +175,667,000 / +175,667,000 | +175,667,000 / 0 / -175,667,000 | 0 / 0 / 0 |
| Yext | 0 / 0 / 0 | +95,990,000 / +95,990,000 / 0 | 0 / +95,990,000 / +95,990,000 | +95,990,000 / 0 / -95,990,000 | 0 / 0 / 0 |

## 舊版的取值拒絕

- GoDaddy　`reported_in_period` gddy-prior:p0001: 原文的欄位、標題或金額倍率互相衝突。；`prior_reported_in_period` gddy-prior:p0001: 原文的欄位、標題或金額倍率互相衝突。

## 詞元與耗時

| 組別 | 完成 | 輸入詞元 | 輸出詞元 | 累計秒數 |
|---|---:|---:|---:|---:|
| astra | 7/7 | 244,489 | 1,890 | 71.5 |
| harness | 7/7 | 245,303 | 4,438 | 124.6 |

## 原始回覆與覆核

- dt · astra · completed · 9.632 秒。 [原始回覆](results/bridge/calls/dt-astra.json)
- dt · harness · completed · 19.582 秒。 [原始回覆](results/bridge/calls/dt-harness.json)
- gddy · astra · completed · 10.038 秒。 [原始回覆](results/bridge/calls/gddy-astra.json)
- gddy · harness · completed · 17.969 秒。 [原始回覆](results/bridge/calls/gddy-harness.json)
- infa · astra · completed · 9.527 秒。 [原始回覆](results/bridge/calls/infa-astra.json)
- infa · harness · completed · 17.072 秒。 [原始回覆](results/bridge/calls/infa-harness.json)
- qlys · astra · completed · 10.234 秒。 [原始回覆](results/bridge/calls/qlys-astra.json)
- qlys · harness · completed · 17.955 秒。 [原始回覆](results/bridge/calls/qlys-harness.json)
- verx · astra · completed · 10.23 秒。 [原始回覆](results/bridge/calls/verx-astra.json)
- verx · harness · completed · 16.356 秒。 [原始回覆](results/bridge/calls/verx-harness.json)
- wk · astra · completed · 10.232 秒。 [原始回覆](results/bridge/calls/wk-astra.json)
- wk · harness · completed · 18.763 秒。 [原始回覆](results/bridge/calls/wk-harness.json)
- yext · astra · completed · 11.636 秒。 [原始回覆](results/bridge/calls/yext-astra.json)
- yext · harness · completed · 16.855 秒。 [原始回覆](results/bridge/calls/yext-harness.json)

這是固定公告的流程對照。前一輪曾使用這些發行人；本輪改用舊版提示及按頁區塊。 同時替換兩側的結果使用人工正解，用於判斷位置偏差是否足以造成有號誤差。 本批每家只呼叫一次，沒有獨立保留集或分析師盲評。

- [預註冊](bridge-protocol.md) · [完整公告與封存請求](results/bridge/sealed.json)
- [逐欄評分與重播](results/bridge/scores.json) · [執行帳本](results/bridge/execution.json)
