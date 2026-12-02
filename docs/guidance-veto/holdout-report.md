# 否決模式新發行人驗證

**否決在 14 家保留集沒有改動任何作答，與純 Astra 同為 13/14。** 兩組各一次，共 28/28 次模型呼叫完成。否決相對 Astra 的配對為 0 勝、0 負，未達封存的淨增兩案門檻。兩組的差額和方向都拿到 14/14，唯一錯誤在一個獨立的絕對值欄位。[封存規則](holdout-protocol.md) · [逐案摘要](holdout-summary.json)

| 精確評分，每列分母 14 家 | 純 Astra | 否決 | 擷取 |
| --- | ---: | ---: | ---: |
| 前次、最新、差額與方向全對 | 13 | 13 | 6 |
| 差額與方向全對 | 14 | 14 | 7 |
| 不可算的欄位誤調 | 1 | 1 | 0 |
| 可算的欄位誤棄答 | 0 | 0 | 8 |

10 家可算差額的案例，Astra 和否決均為 10/10，擷取 3/10。4 家差額不可算的案例三組各為 3/4，失分原因不同。否決相對擷取為 8 勝、1 負，精確雙尾 p = 0.0391。擷取和直接作答的中位耗時分別為 17.16 與 23.73 秒，否決重用直接回覆。

## 錯在哪裡

- **Advance Auto Parts 的錯在最新隱含金額。** Astra 引用的最新展望明寫 `Net sales from continuing operations Approx. $9,000`，扣除持續營業部門的累計實績後報出 19.01698 億美元。兩欄都缺完整合併口徑，而且展望是近似點。已封存的否決規則沒有辨識這種限制，所以同樣保留該金額。擷取在這案正確保留未決。[來源定位](../../research/operand-faithfulness/full-document/README.md)
- **擷取器的主要缺口是辨識累計欄。** 10 家可算案例中，7 家至少一側的正確累計營收未出現在既有掃描器產出的可配對欄位。這 7 家包含 Yelp、Roblox、Vertex 的 PDF 轉寫及 4 家 HTML 轉寫。實際評分也在這 7 案遇到表頭或列口徑錯誤。[逐案錯誤明細](holdout-summary.json)
- **Ziff Davis 可以只保留最新金額。** 前一份缺單季美元展望，最新可用全年區間中點減前三季合併實績，得 4.52135 億美元。直接作答與否決保留此欄。擷取拒收全年金額區間，因而棄答此欄。[來源定位](../../research/operand-faithfulness/full-document/README.md)

14 家都未用於開發否決規則，公告和逐欄正解來自先前封存的兩套歷史研究。擷取器沿用 PR #1 的 PDF 表格規則，輸入有原始 PDF 與 HTML 的既有轉寫。四個差額不可算案例不足以推估其他口徑的誤調率。這輪計算採無容差的精確比對，與開發集的原評分分開判讀。[轉寫與資料來源](holdout-protocol.md)

## 重現

由兩套已提交的來源檔重建 28 份原文轉寫、14 案和 28 份模型請求。三組共用兩份模型回覆。離線重建報告使用 `output/guidance-veto-holdout/` 內的原始回覆和封存設定。

```bash
python -m benchmarks.guidance_veto_holdout --phase seal
python -m benchmarks.guidance_veto_holdout --phase run
python -m benchmarks.guidance_veto_holdout --phase report
```
