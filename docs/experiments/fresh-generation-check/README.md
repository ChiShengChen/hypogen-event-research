# P3-02：新假說生成、第一問與兩步查證

**狀態：程式與事前方法已完成；真實資料準備及模型比較仍待執行。** 本輪沒有新的 Astra 分數，沒有新增實驗模型工作。合成 fixtures 只驗證軟體，不算研究案例、評審或品質提升證據。

上一輪 [P3-01](../verified-check-value/report.md) 固定七條主張，六案的查證完成率兩臂均為 6/6，尚未測新生成的假說品質。本模組讓兩臂先生成自己的假說與第一問，再進行最多兩個查證／等待行動；同時使用生成前固定的共同研究任務評估最終完成率。

## 閱讀入口

- [工程結果與限制](report.md)、[驗證紀錄](validation.md)、[可接續狀態](readiness.json)。
- [計畫](plan.md)、[機器可讀協議](protocol.json)、[評審規約](review-rubric.md)。
- [八個公式 FG-1–FG-8](formulas.md)、[原始參考文獻與支持邊界](references.md)。
- [固定來源框架與選案規則](source-selection.md)：真實索引快照、240 筆篩選紀錄與六案尚未備齊。

## 模組與責任

| 模組 | 行為 |
| --- | --- |
| [fresh_generation_core.py](../../../benchmarks/fresh_generation_core.py) | 共用三階段 schema、既有 Hypogen 分支規則、不可改寫的初始候選、兩步查證與任務參照可達性 |
| [fresh_generation_selection.py](../../../benchmarks/fresh_generation_selection.py) | SEC 固定索引前綴、完整篩選紀錄、已暴露發行人／事件排除表、六案與初始證據的綁定 |
| [fresh_generation_review.py](../../../benchmarks/fresh_generation_review.py) | 全階段盲化評審、當時可見證據引用、固定案例分母、分項錯誤守門及描述性先導條件 |
| [fresh_generation_trial.py](../../../benchmarks/fresh_generation_trial.py) | 寫入一次的封存、分派與失敗紀錄、接受回覆、離線重播、摘要及完整性檢查 |

直接 Astra 使用完整中性任務；Hypogen 使用既有 `TREE_PROMPT`、`SUGGESTION_PROMPT`、發布規則與問題驗證器。兩臂具有相同來源、輸出格式、字數、候選及行動上限。這是既有分支流程的適配，並非完整 production V12 的端到端比較，也沒有新增品質最佳化提示。

## 本機使用

執行器只整理已取得的資料與回覆，**不會自行呼叫模型或網路**。實驗工作必須另以既有授權工具派發，將真實工作 ID 與回覆交給執行器。下面是操作範本，路徑與工作 ID 必須替換為實際私有材料。

資料先備齊後，在已提交且封存檔案乾淨的 checkout 準備真實試驗：

```bash
python -m benchmarks.fresh_generation_trial prepare \
  --dataset /private/fresh-cases.json \
  --selection-manifest /private/selection.json \
  --index-snapshot /private/sec-master.idx \
  --exclusion-manifest /private/prior-exposure.json \
  --out /private/fresh-trial
```

只有明確合成的軟體測試資料可使用 `--fixture`；這會讓 requested model 為 null，實驗工作數為 0，live pilot 與正式成功永遠為 false。真實模式會先核對六案、固定 Q／D 適用集合、來源與選案 hash，以及全部必要參照證據能否在兩步內取得。

每臂各階段先登記實際工作，再接收原始 UTF-8 JSON：

```bash
python -m benchmarks.fresh_generation_trial dispatch \
  --out /private/fresh-trial --id direct_astra-s0 --worker ACTUAL_WORKER_ID
python -m benchmarks.fresh_generation_trial ingest \
  --out /private/fresh-trial --id direct_astra-s0 --response /private/astra-s0.json
```

對 `hypogen-s0` 同樣處理；兩臂都完成後 `advance`，依序完成 s1、s2。若運作失敗，使用 `fail --id ... --reason ...` 保留失敗；格式錯誤由 ingest 保存原文與失敗收據。重試消耗同一個八次總上限，不能用新名稱重置預算或挑選較好答案。

六個生成工作完整後，`freeze-evaluation` 同時封存兩份匿名評審請求與私有映射。各輪先 `dispatch --id review-1|review-2`，再 `ingest-review --id ... --response ...`；最後：

```bash
python -m benchmarks.fresh_generation_trial report --out /private/fresh-trial
python -m benchmarks.fresh_generation_trial verify --out /private/fresh-trial
```

`verify` 也能檢查尚未完成的封存，但會分別回報 `delivery_complete=false` 與待完成數。`integrity_verified=true` 只代表現有資料、程式與收據可一致重播；`semantic_verified` 保持 false，不代表來源或模型答案已被獨立證實。

## 下一步

依 [選案規約](source-selection.md)準備 SEC 2025 Q1 索引的前 240 筆 8-K、既有研究暴露排除表及完整篩選紀錄；三個預定類型各取前兩個合格且互不重複的案例，固定來源、共同任務參照及 Q／D 適用理由後再凍結試驗。材料不足時保持 pending，不能按 Astra 的失敗挑案、擴大窗口或用合成分數代替。

本模組不改 production 預設。正式成功仍依[自主驗收規約](../autonomous-iteration/acceptance.md)，不能由六案同模型評審或軟體測試宣告全面優於 Astra。
