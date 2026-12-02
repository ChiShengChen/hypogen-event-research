# 固定候選池的目標函數選擇先導

日期：2026-12-02。這個實驗在封存的八案候選上比較原順序、品質門檻、品質排序及機制去重排序；不重新生成假說，也不修改 production 的展示預設。

- [實作順序與範圍](plan.md)：P0–P4；本輪僅 P0/P1。
- [全部公式](formulas.md)：18 個編號公式，分開標明已實作代理目標與後續研究目標。
- [原始文獻與適用邊界](references.md)：五組 primary references。
- [機器可讀 protocol](protocol.json)及[評分規格](review-rubric.md)。
- [實際結果與限制](report.md)、[數值摘要](summary-public.json)、[驗證記錄](validation.json)。

## 實作

`benchmarks.hypothesis_selector.select_candidates` 接受原候選與完整外部 assessment，回傳 selected IDs、效用、門檻與選擇診斷，不改寫原候選。四個策略為 source_order、gate_source_order、quality_top3、diverse_quality。最後一種以精確枚舉最大化每個機制群的最高品質之和減卡片負擔；最多三條，允許零條。

`benchmarks.objective_selector_trial` 負責封存、匿名評分請求、派發記錄、嚴格 ingestion 與獨立驗收聚合。它不含模型呼叫功能。全部六份選擇／驗收請求在取得任何新標籤前固定；完整候選池與兩輪獨立工作階段評分均保留。選擇標籤不作成果分數。

## 重播

程式與測試只使用 Python 標準函式庫。取得本實驗的精確程式版本，以及另行交付研究者的封存包後，將包解開到 repo 根目錄，使 `output/objective-selector-20261202/` 包含來源快照、seal、requests、responses、dispatch、private maps 與 accepted。

```bash
python -m unittest tests.test_hypothesis_selector tests.test_objective_selector_trial -v
python -m benchmarks.objective_selector_trial verify --out output/objective-selector-20261202
python -m benchmarks.objective_selector_trial report --out output/objective-selector-20261202
```

以上只重算封存結果，不呼叫模型。程式會驗證方法與程式檔案、來源快照、所有 request 與 map 的雜湊，重新驗證答案／派發身分，並拒絕覆寫不同內容的 accepted、selection 或 summary。公開 PR 本身不含原始封存包，因此僅從公開 repo 不能重建模型的原回覆。

若開始新的實驗，另用全新輸出目錄；不要覆寫這一輪的回答、方法或 score。評測包製作需指定原八案的來源封存目錄：

```bash
python -m benchmarks.objective_selector_trial prepare \
  --source /absolute/path/original-quality-depth-archive \
  --out output/new-objective-selector-trial
```

每個 reviewer request 都須先以 `dispatch` 記錄真實工作階段，再由指定模型在全新上下文完成；`ingest --stage selection`、`ingest --stage evaluation1` 與 `ingest --stage evaluation2` 會拒絕缺評或錯誤對應。任一工作失敗應保留失敗紀錄，不得以另一輪的分數補造。

## 解讀

本輪只能識別固定原生成池的選擇效果。兩臂池大小不同，原生成成本未知；新增六個 reviewer 工作也不是六次已知 provider 呼叫。語義評分來自同模型系列的隔離工作階段，方法標籤隱藏不能保證風格無法辨識。既有八案不是未見保留集；沒有新問題、實際查證、EIG、VOI 或成本效率結果。

公開檔案僅包含程式、方法、文獻、衍生數值與雜湊。原始證據、請求、回答、完整評審理由與私有映射另行交付研究者。
