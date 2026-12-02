# P2b 原目標完整度檢查與有界修訂

P2 的觀測契約試驗顯示：更精確的局部觀測，仍可能不足以推進原研究問題。本輪保留一般有界修訂作對照，測試在固定研究目標下，逐項檢查原稿與修訂稿的貢獻、剩餘缺口及下一步是否有幫助。

**實際四案結果未通過事前共同門檻：**相對一般修訂，目標涵蓋增加 0.0694/2，研究可用性持平，可否證性下降 0.1250/2。兩輪共 72 份評估完成；不能只用目標分數上升宣稱新方法較好。詳見[完整結果](report.md)、[公開數值摘要](summary-public.json)與[驗證紀錄](validation.json)；方法及判準在取得回覆前固定，見 [plan.md](plan.md) 與 [formulas.md](formulas.md)。

此功能是可選用的研究工具。`plain_revision` 是一般修訂對照；`goal_revision` 是實驗方法。CLI 要求明確指定方法，沒有自動採用、模型呼叫、API 或 UI 切換。機械檢查通過，只代表輸入、引用、欄位、篇幅、目標項目與文字定位符合結構約束，不代表內容正確或已完成語義驗收。

## 用於已儲存報告

輸入報告必須已有 `hypothesis_shortlist.candidates`，以及原 `target`、`event_text`、`as_of`、`horizon`、`evidence`、`claims`。工具使用儲存的 literal candidate，不重新執行候選生成或排序。`--candidate-id` 必須是該份報告已有的唯一 ID。

### 1. 先固定原研究目標

建立目標規格 JSON，列出 2–6 個項目。研究題目使用原問題全文；每個 `question_quote` 必須是原問題的非空逐字片段，ID 與片段各自不可重複。`research_target` 與 `horizon` 要和報告完全一致。兩種方法共用同一份事先固定的規格；不能根據評分結果事後改寫目標。

以下是虛構範例，實際使用時換成原報告與原研究問題：

```json
{
  "version": 1,
  "research_question": "How could this equipment order affect issuer revenue? Separate delivery from revenue recognition.",
  "research_target": "Example Equipment",
  "horizon": "2025-12-31",
  "requirements": [
    {"id": "G1", "question_quote": "affect issuer revenue"},
    {"id": "G2", "question_quote": "Separate delivery from revenue recognition"}
  ]
}
```

逐字對應能避免憑空新增文字目標，但不能證明拆解完整或解釋正確。單張候選可以只負責原題的一部分；剩餘缺口要如實保留，不能為了填滿目標項目而擴張主張。

### 2. 產生請求

```bash
python -m research_app.goal_completeness_cli prepare \
  --report output/saved-report.json \
  --candidate-id hypothesis-fixture-equipment \
  --goal-spec output/p2b/goals.json \
  --method plain_revision \
  --out output/p2b/plain-request.json
```

要測試目標完整度方法，改用 `--method goal_revision`，並指定新的輸出檔名。兩種方法保有相同父候選、來源資格與共同 card 篇幅上限。

請將完整 request 交給修訂模型，依其中 `response_schema` 產生回覆。外層回覆是 `request_sha256`、`revision`、`goal_check`；`revision` 內層遵循 `base_request` 的 P2 回覆規格，使用內層雜湊，且 `contract` 為 null。一般修訂的 `goal_check` 為 null；目標方法則逐項提供前後狀態、缺口、下一步及修訂 card 的實際引文。兩層雜湊不能混用。

### 3. 驗證與另存修訂

```bash
python -m research_app.goal_completeness_cli apply \
  --report output/saved-report.json \
  --request output/p2b/plain-request.json \
  --response output/p2b/plain-response.json \
  --out output/p2b/plain-revision.json
```

`apply` 會從目前儲存報告重建整份請求。父候選、來源內容、期間、對象、目標、指令或上限若已改變，回覆會被拒絕；需建立新請求。輸出以 exclusive-create 寫入，既有報告、請求、回覆或修訂檔不能被覆寫。

新修訂保留原稿、修訂稿、實際改動欄位、原 ID 與新的修訂 ID。`semantic_verified` 保持 false；逐字引文只證明該文字存在於修訂 card，不證明它足以回答對應問題。

## 診斷試驗與重播

本輪延續 P2 固定四案與父候選，重新產生一般修訂與目標方法修訂，再以本輪相同量尺重評全部版本。兩方法都看得到相同目標片段；不能把這輪分數直接減去 P2 的舊分數。它是針對已知缺口的開發試驗，不能視為未見保留集，也不測實際查證、到期預測或等成本優越。

建立新封存目錄時，需提供既有 P2 封存資料與按案例排列的目標規格 JSON：

```bash
python -m benchmarks.goal_completeness_trial prepare \
  --source output/observation-contract-20261202 \
  --goals output/goal-completeness-inputs-20261202/goal-specs.json \
  --out output/goal-completeness-20261202
```

來源與目標規格的雜湊必須和事先固定的 protocol 相同，輸出目錄必須尚不存在。這只是產生與封存請求；後續回覆仍需由外部 worker 明確提供。

試驗 runner 使用事先固定的目標規格、兩階段封存、匿名評審與不可覆寫紀錄。從已交付的試驗封存包解封後，於相同封存程式版本執行：

```bash
python -m benchmarks.goal_completeness_trial verify \
  --out output/goal-completeness-20261202
python -m benchmarks.goal_completeness_trial report \
  --out output/goal-completeness-20261202
```

上述命令只驗證封存內容及重算已有回覆，不會呼叫模型。方法、公式、評分細節與實際結果由同資料夾的試驗文件記錄。原候選、證據、完整回覆、逐條評審理由及私有映射不放入公開 Git。
