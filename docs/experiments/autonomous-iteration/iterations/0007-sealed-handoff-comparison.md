# 第 7 輪事前登記：P3-07 固定工作包開發比較

日期：2026-12-03（Asia/Taipei）。基底 main：`ba8f2a8f22fbd11667ccccb8f5b585bcd1ba328b`。本段於本輪任何模型輸出前提交並發布；日後結果僅能追加明示的事後段落，不能重寫本段。

唯一變更是對兩臂及匿名評審共同啟用已合併的 P3-06 handoff。目標為補齊既有 Hypogen 與強直接 Astra 的完整新生成 Q／D／R 量測，不新增品質提示或改變 scorer。

沿用六個明示暴露的開發案例、Q6／D4 固定集合、16 目標及 17 來源收據。P3-03 兩次失敗及 P3-05 兩次啟動（一失敗、一接受）保持原狀；新 worker 不表示新案例。資料、reference、門檻與原始歷史均不變。

總上限八次、必要交付八份：兩臂三階段共六份生成，兩輪匿名評審。所有分派／失敗／重試保留於總名額；登記與實際啟動分開記錄。任何必要名額失敗導致不可完成時，停止後續分派；不語義重抽、不調整分母、不重開舊試驗。

兩輪各自須達 ΔQ ≥ 0.5（量尺 0–12）、ΔD ≥ 0.5（量尺 0–8）、ΔR > 0 並通過全部原有 FG／AC 守門。完整但未達標計入既有連續未改善三次之後；不完整另記。正式確認與成功旗標維持 false。

執行前凍結 Git 方法版本、原資料／來源／暴露、helper 原文、共同模板及原生 trial seal；每名工作者啟動前再綁定其 dispatch、request、manifest 與外部 seal。以 `gpt-6.2-astra`、`fork_turns=none`、無 effort override 執行，不使用新增付費 API，未量測的 provider telemetry 保留 null。

詳見[計畫](../../sealed-handoff-comparison/plan.md)、[協議](../../sealed-handoff-comparison/protocol.json)、[公式](../../sealed-handoff-comparison/formulas.md)、[共同模板](../../sealed-handoff-comparison/worker-delivery.md)、[引用](../../sealed-handoff-comparison/references.md)。

## 事後結果追加：完整交付、門檻失敗

以下於全部八份必要交付接受之後新增；上方事前登記原文與五份方法檔保持原 bytes。公開事前 commit：`0a9cea2f45014e63ea2bea518f3d61d3f8b8d835`。

實際八次登記及八次觀測啟動，六份生成、兩份正／反序匿名評審全部接受；失敗、重試及 pending 均零，剩餘啟動額度零。每組工作者完成後才原生 ingest，原始回答與收據均保留。

| 固定主要量 | 正序 Astra／Hypogen／差值 | 反序 Astra／Hypogen／差值 |
| --- | --- | --- |
| Q，六案、滿分 12 | 10.4167／10.1667／−0.25 | 10.1667／10.25／+0.0833 |
| D，四案、滿分 8 | 7.50／7.75／+0.25 | 7.25／7.75／+0.50 |
| R，六案共同任務 | 6/6／6/6／0 | 6/6／6/6／0 |

兩輪 Q 的逐案勝／平／負均為 2／1／3；必需四案 D 為 1／3／0、2／2／0。每輪都新增一案循環條件旗標，並各有一案有效候選覆蓋及初始旗標退步；第一輪另有 F 一案、U 兩案退步。所有主要值完整，但兩輪 Q 與 R 未達門檻，第一輪 D 亦未達門檻；共同 gate=false。

六個暴露開發案例不構成未見確認資料，同模型重複評審不增加獨立樣本數。原生 integrity=true、delivery_complete=true、semantic_verified=false。provider snapshot、calls、tokens、成本、推論延遲及實際推論設定仍未知。

連續完整未改善由三增至四；P3-03／P3-05 的不完整試驗及 P3-06 工程證據保留，沒有重新命名歸零。下一步 P3-08 先將「可獨立觀察的前提」做成可選生成政策，以既有欄位承載，保持強 Astra、舊預設、schema 與 scorer 不變；新增品質效果須另行登記與實跑。R 的樣本天花板仍按原門檻判失敗，不能改成打平即通過。

完整數值與守門：[實跑報告](../../sealed-handoff-comparison/report.md)、[機器可讀結果](../../sealed-handoff-comparison/execution-public.json)。保存與驗證：[validation](../../sealed-handoff-comparison/validation.md)、[persistence](../../sealed-handoff-comparison/persistence.json)。正式確認啟動零，`confirmation_ready=false`、`scoped_success=false`，沒有 production promotion。
