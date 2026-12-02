# P3：兩步查證與來源一致更新

本輪把 Hypogen 現有下一問提示與驗證器接到有界查證環境，與乾淨的直接 Astra 對照。兩臂從相同固定主張、初始資料與可用行動開始，最多執行兩次 check／wait，再交付最終判斷。比較重點是查證是否讓判斷更正確，以及第一個問題是否有區辨與更新價值。

**已完成實際先導，事前共同門檻未通過。** 六個生成工作與兩輪匿名評審均完成，無重試。兩輪 R@2 皆為 Hypogen 6/6、直接 Astra 6/6；第一問 D 為 7.8333/8 對 7.6667/8，差 +0.1667 分，來自同一案的一個軸。行動路徑相同，未證明完成率或成本優勢。逐案／逐輪數據與限制見 [report.md](report.md)、[summary-public.json](summary-public.json)及[驗證紀錄](validation.md)。

## 本輪範圍

已固定六個 archival 開發案例、七條主張，使用十二份摘錄收據、十一個原始發布頁，涵蓋 Adobe、Cisco、IBM、Spotify、Netflix 與 AMD。公開 [source-catalog.md](source-catalog.md) 只列來源目錄；原始題目、主張、引文、參考判斷及模型材料仍在私有封存。

這些案例是新加入本試驗的歷史材料，不代表模型訓練時未見，也不是未用於開發的正式確認集。來源發布日期形成歷史可得性的明示代理，實際取得時間另外保存。查證環境提供有限選單，故本輪不測開放網路搜尋完整度。固定主張沒有重新生成，不能把結果解讀為新的整體假說品質 Q、機制新穎性或完整產品流程的優勢。

## 方法與判準

- [plan.md](plan.md)：研究問題、兩臂差異、工作額度、封存順序及先導判準。
- [protocol.json](protocol.json)：機器可讀方法規格；案例內容與精確 hash 由生成前 trial seal 綁定。
- [review-rubric.md](review-rubric.md)：來源範圍、重大錯誤、第一步適當性與四軸問題深度。
- [formulas.md](formulas.md)：六個環境、完整性、完成指標及開發守門公式。
- [references.md](references.md)：既有實作與原始文獻的支持邊界。

直接 Astra 使用合理且完整的中性研究提示。Hypogen 使用既有 `SUGGESTION_PROMPT` 與 `verify_question`；兩臂共享任務、證據權限、`QuestionDraft` 輸出契約及三個推論階段。保留 raw 與 accepted 差異，主評使用真正交付的 accepted 第一問及最終結論。

E3 機械 scorer 只檢查固定狀態與必要且已取得的引用 ID。P3 的來源輔助完成代理量另外要求該輪評審確認全部判斷及來源範圍正確、沒有重大旗標，且機械與評審的錯誤排除計數均為零。**來源輔助的模型評審仍不是獨立人類事實驗證。** 兩輪新上下文、反向順序及精確引文定位不會自動消除共享偏誤。

開發先導要在兩輪各自增加合格案例，逐案守住兩種錯誤排除計數、重大旗標及第一步適當性，並在共同適用案例的第一問深度上不退步。stop 的問題深度為 NA，適當性另評；沒有共同可評問題時不通過。正式「比 Astra 好」仍需[自主迭代驗收](../autonomous-iteration/acceptance.md)的完整條件。

## CLI 工作流程

`benchmarks.verified_check_trial` 只準備、記錄、驗證與重播檔案，**不呼叫模型或外部網路**。輸入需符合 `benchmarks.verified_check_core.validate_dataset` 的私有資料格式；另行提供實際模型回覆。以下以新目錄 `output/p3-trial` 示範，不能覆寫既有封存。

### 1. 固定資料與首階段請求

```bash
python -m benchmarks.verified_check_trial prepare \
  --dataset output/p3-inputs/dataset.json --out output/p3-trial
```

`prepare` 保存完整資料快照、方法／程式 hash、trial seal 及兩臂階段 0 請求。既有輸出目錄會被拒絕；後續方法或資料若改動，應另立新試驗。

### 2. 記錄派發並匯入原始回覆

```bash
python -m benchmarks.verified_check_trial dispatch \
  --out output/p3-trial --id direct_astra-s0 --worker "actual-worker-id"

python -m benchmarks.verified_check_trial ingest \
  --out output/p3-trial --id direct_astra-s0 \
  --response output/p3-answers/direct_astra-s0.json
```

把 `actual-worker-id` 換成實際派發身分；第一個命令只登記工作階段，不會啟動推論。外部 worker 讀取 `requests/direct_astra-s0.json`，依其 schema 回覆並保留 request hash，再執行 `ingest`。另一臂使用 `hypogen-s0`，不讀對方回覆或私有 gold。

| 階段 | 請求 ID | 完成後 |
| --- | --- | --- |
| 第一個行動 | `direct_astra-s0`、`hypogen-s0` | 兩臂都匯入後執行 `advance` |
| 第二個行動 | `direct_astra-s1`、`hypogen-s1` | 兩臂都匯入後再執行 `advance` |
| 最終判斷 | `direct_astra-s2`、`hypogen-s2` | 兩臂完整後封存評審請求 |

```bash
python -m benchmarks.verified_check_trial advance --out output/p3-trial
```

後續請求由已接受的歷史重新建構並封存；`ingest` 逐項驗證順序、hash、可見引用及可選行動，不替模型補寫語義內容。查證回傳資料後，僅該臂取得該份新證據；wait 不自動取得原文。階段 2 必須 stop，沒有第三次查證。

### 3. 匿名評審與結果重播

```bash
python -m benchmarks.verified_check_trial freeze-evaluation --out output/p3-trial

python -m benchmarks.verified_check_trial dispatch \
  --out output/p3-trial --id review-1 --worker "actual-reviewer-id"

python -m benchmarks.verified_check_trial ingest-review \
  --out output/p3-trial --id review-1 \
  --response output/p3-answers/review-1.json
```

使用同樣步驟完成 `review-2`，但派發新的隔離評審工作階段。兩份請求在任何評分前一同封存，第二份反轉呈現順序；評審不得讀取另一輪、方法提示、raw gate 狀態或匿名映射。

```bash
python -m benchmarks.verified_check_trial report --out output/p3-trial
python -m benchmarks.verified_check_trial verify --out output/p3-trial
```

`report` 在完整資料上產生衍生摘要；`verify` 重建生成歷史與匿名評審映射，並核對已有摘要。結果中的 `semantic_verified=false` 保留語義真實性仍需外部裁定的界線。重播舊封存應使用其原實作版本與方法檔，不能用修改過的規格替舊資料重新宣稱成功。

## 額度與失敗紀錄

本輪規劃六個生成工作階段與兩個評審，最多八次啟動，含失敗／重試。格式或運作重試至多兩次且包含在八次內；既定八次已用滿就不能追加。語義不好不重抽，缺件不補零、不刪案、不以舊回答替代。

外部工作階段若未回覆，可記錄實際原因：

```bash
python -m benchmarks.verified_check_trial fail \
  --out output/p3-trial --id direct_astra-s0 --reason "actual operational failure"
```

匯入格式／結構失敗會保存原文並記錄失敗；沒有剩餘額度就保留不完整結果。worker 數不是 provider calls，編排耗時也不是純推論時間；不可觀測的 snapshot、tokens、費用及模型端延遲保持 null。這套研究工具維持 opt-in，沒有變更 production 預設。
