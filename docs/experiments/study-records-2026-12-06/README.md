# Hypogen 研究紀錄總索引
截至 2026-12-06 的八組實驗。報告中的「命中」取決於該輪封存的證據、門檻與覆核方式。同一批公司跨輪重播時仍按同一批樣本解讀。

| 實驗 | 比較內容與解讀 | 研究紀錄 |
|---|---|---|
| V12 公告配對先導 | 三則公告左右對調；Astra 反思與 V12 的查證命中分別為 2/3 與 0/3。 | [實驗計畫](../paired-v12-announcement-pilot/protocol.md) · [逐案結論](../paired-v12-announcement-pilot/RESULTS.md) · [匿名題卡](../paired-v12-announcement-pilot/Hypogen_V12_Blind_Ballot.html) · [封存包](../paired-v12-announcement-pilot/Hypogen_V12_Paired_Audit.zip) |
| FinSearchComp T3 | 12 道財報題；主表與財年口徑敏感性一併保留。 | [報告與封存包](../finsearchcomp-v12-pilot/) |
| 五套公開 benchmark | 36 組配對，涵蓋實驗選擇、規則發現、分析設計與財報問答。 | [報告](../five-public-benchmarks/Hypogen_Five_Benchmark_Report.md) · [逐案與評分程式](../five-public-benchmarks/Hypogen_Five_Benchmark_Audit.zip) |
| Luna、Terra、Astra | 12 題 × 三輪 × 五組，共 180 次；另含公告回放。比較同題重跑穩定性、品質和生成成本。 | [結果表](../luna-terra-astra/RESULTS.md) · [方法](../luna-terra-astra/README.md) · [重算包](../luna-terra-astra/Hypogen_V12_Luna_Terra_Astra.zip) |
| Terra 當日查證改版 | 三則開發公告；改版 2/3 命中，Hillman 的查證員自評與獨立覆核分開保存。 | [完整筆記](../terra-decision-check/Hypogen_Terra_Decision_Check.md) · [PDF](../terra-decision-check/Hypogen_Terra_Decision_Check.pdf) · [實驗包](../terra-decision-check/Hypogen_Terra_Decision_Check.zip) |
| 12 家公司公告五組配對 | 60 張題卡；Terra＋V12＋當日查證為 5/12，Astra 一般反思為 6/12。 | [報告、論文表格與逐案資料](../paired-earnings-12-issuers/) · [PR #40](https://github.com/ChiShengChen/hypogen-event-research/pull/40) |
| 生成與選題診斷 | 12 家開發公司、83 張卡、96 次排序；候選覆蓋與首選命中分列。 | [事前計畫](../generation-selection/PROTOCOL.md) · [研究結論](../generation-selection/RESULTS.md) · [表格與封存包](../generation-selection/) · [PR #41](https://github.com/ChiShengChen/hypogen-event-research/pull/41) |
| 競爭解釋選題 | 140 家公司的固定證據試驗、24 家公開檢索子集、5 個開發舊案重播，以及期別方向修補。 | [事前計畫](../competing-explanations/PROTOCOL.md) · [完整結論](../competing-explanations/RESULTS.md) · [程式、數據與封存包](../competing-explanations/) · [PR #42](https://github.com/ChiShengChen/hypogen-event-research/pull/42) |

**目前決定為暫緩升級。** 140 案事前主要終點，結構化排序為 87/140、一般反思為 57/140；額外要求營業利益方向正確時，分別為 11/140 與 9/140。期別標示修補已通過迴歸測試，修補後的模型品質仍待獨立驗證。上述結果為機器評估，人工盲評結果尚待取得。

[檔案 SHA-256 清單](SHA256SUMS) 涵蓋表列八個資料夾。可在儲存庫根目錄執行下列命令核對。封存包保留實驗資料、結果與回條；大型第三方來源依原始下載位置與雜湊定位，受限網頁依各包的來源索引追溯。

```bash
sha256sum -c docs/experiments/study-records-2026-12-06/SHA256SUMS
```

專案先前的[實驗目錄](../)、[數學工作流程](../../hypogen-math-workflow.md)與[研究合訂本](../../Research_Portfolio_Full.md)亦保留原入口。
