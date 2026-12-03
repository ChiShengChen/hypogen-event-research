# 第 7 輪事前登記：P3-07 固定工作包開發比較

日期：2026-12-03（Asia/Taipei）。基底 main：`ba8f2a8f22fbd11667ccccb8f5b585bcd1ba328b`。本段於本輪任何模型輸出前提交並發布；日後結果僅能追加明示的事後段落，不能重寫本段。

唯一變更是對兩臂及匿名評審共同啟用已合併的 P3-06 handoff。目標為補齊既有 Hypogen 與強直接 Astra 的完整新生成 Q／D／R 量測，不新增品質提示或改變 scorer。

沿用六個明示暴露的開發案例、Q6／D4 固定集合、16 目標及 17 來源收據。P3-03 兩次失敗及 P3-05 兩次啟動（一失敗、一接受）保持原狀；新 worker 不表示新案例。資料、reference、門檻與原始歷史均不變。

總上限八次、必要交付八份：兩臂三階段共六份生成，兩輪匿名評審。所有分派／失敗／重試保留於總名額；登記與實際啟動分開記錄。任何必要名額失敗導致不可完成時，停止後續分派；不語義重抽、不調整分母、不重開舊試驗。

兩輪各自須達 ΔQ ≥ 0.5（量尺 0–12）、ΔD ≥ 0.5（量尺 0–8）、ΔR > 0 並通過全部原有 FG／AC 守門。完整但未達標計入既有連續未改善三次之後；不完整另記。正式確認與成功旗標維持 false。

執行前凍結 Git 方法版本、原資料／來源／暴露、helper 原文、共同模板及原生 trial seal；每名工作者啟動前再綁定其 dispatch、request、manifest 與外部 seal。以 `gpt-6.2-astra`、`fork_turns=none`、無 effort override 執行，不使用新增付費 API，未量測的 provider telemetry 保留 null。

詳見[計畫](../../sealed-handoff-comparison/plan.md)、[協議](../../sealed-handoff-comparison/protocol.json)、[公式](../../sealed-handoff-comparison/formulas.md)、[共同模板](../../sealed-handoff-comparison/worker-delivery.md)、[引用](../../sealed-handoff-comparison/references.md)。
