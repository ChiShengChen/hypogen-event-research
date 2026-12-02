# 觀測契約與有界修訂：P2

P1 的固定候選池實驗發現，品質門檻與機制去重改善了交付選擇，但可否證性、研究可用性及對原研究結果的證據支持仍有缺口。P2 對已保存的同一條候選提出有界修訂，明列支持、削弱與未決觀測，以及各種結果能改變的主張。

本輪的原始案例與候選是已使用過的開發材料。此處的實作及小型對照不能代表未見案例泛化、已證實因果關係或全面優於 Astra。

**本輪主比較為負結果：**Hypogen 的 F＋U 原稿平均 2.125/4、直接有界修訂 3.625/4、契約修訂 3.042/4。契約修訂低於直接修訂 0.583 分，差距主要在研究可用性。下列試用範例因此明確選擇 `plain_revision`；`contract_revision` 保留給觀測契約研究與稽核，不宣稱是較佳修訂預設。兩方法仍須語義覆核。

- [實作與對照計畫](plan.md)
- [機器可讀規格](protocol.json)與[驗收評分規格](review-rubric.md)
- [P2 公式與操作規則](formulas.md)
- [文獻及適用範圍](references.md)
- [實際結果](report.md)、[數值摘要](summary-public.json)、[驗證記錄](validation.json)
- [P1 選擇器、18 個完整目標公式與先前結果](../objective-selector/README.md)

## 專案入口

核心位於 `research_app/observation_contracts.py`，可供研究程式以函式呼叫；`research_app/observation_contract_cli.py` 提供明確啟用的命令列流程。CLI 使用已保存報告中的 literal shortlist，輸出獨立 request 與 revision sidecar，不重新計算歷史 shortlist，也不呼叫模型或替換原報告。

同一父候選可以使用兩種方法：

| 方法 | 用途 |
| --- | --- |
| `plain_revision` | 同證據、同父候選、同修訂邊界的直接修訂基線 |
| `contract_revision` | 在相同邊界下，另產生可審核的觀測契約；本輪未證明額外品質增益 |

觀測契約描述研究目標、主張種類、支持範圍、尚未解決的限制、共用觀測口徑及三種結果。未披露或資料不可得保留為 unknown，不能自動撤回主張。合法 JSON 與結構通過不保證觀測具有辨識力，也不證明引文支持修訂句子；這些須由獨立語義驗收檢查。

## 從保存報告準備 request

輸入可使用既有 `/reports/{id}/revisions/{v}` 回傳的報告 JSON，或相同格式的已保存報告。必要欄位為 `target`、`event_text`、`as_of`、`horizon`、`evidence`、`claims` 及 `hypothesis_shortlist.candidates`。從該 shortlist 取得欲修訂的真實候選 ID，並明確提供原研究問題。

下列檔名、候選 ID 與研究問題是使用方式的占位示例，請換成自己的保存報告與原問題：

```bash
python -m research_app.observation_contract_cli prepare \
  --report output/saved-report.json \
  --candidate-id hypothesis-your-saved-id \
  --research-question '這份訂單透過什麼條件影響原研究主體的營收？' \
  --method plain_revision \
  --out output/p2/request.json
```

request 包含完整父候選、封存 context、方法指令、界限、JSON response schema 及雜湊。將這份 request 交給指定的模型或人工流程，按其中 `response_schema` 提供 JSON 回覆，保存為 `output/p2/response.json`。CLI 本身不啟動這個外部步驟，不把模型自述的時間、token 或費用當作已量測紀錄。

若要比較契約版，另用新檔名及 `--method contract_revision`。請顯式指定方法；CLI 為保留封存版本，省略此選項時仍使用 `contract_revision`，這是方法選項，不是本輪結果的採用建議。兩方法都不能新增證據或更換父候選與研究目標。實驗比較應在取得評分之前固定方法、父候選、提示及驗收方式，不能在看見分數後換父候選。

## 驗證回覆並保存修訂

```bash
python -m research_app.observation_contract_cli apply \
  --report output/saved-report.json \
  --request output/p2/request.json \
  --response output/p2/response.json \
  --out output/p2/revision.json
```

apply 會從當前保存報告重建 request，要求父候選、六項 context、研究問題、方法及契約定義與封存版本一致。父句子、證據內容、截止時間或範圍已變動時，請另建 request；不能把舊回覆套到新上下文。

成功輸出的 sidecar 包含 `original_candidate`、`revised_candidate`、patch、變更理由、證據引用、觀測契約及完整性雜湊。修訂卡保留父候選 ID，sidecar 的 `revision-…` ID 區分修訂版本。`validation.semantic_verified` 明確為 `false`：通過結構與引用資格檢查後，仍需要語義覆核。原報告檔案及其 shortlist 不會被覆寫；兩個命令的輸出都使用新檔，檔名已存在即拒絕。

只允許修改 title、mechanism、condition、prediction、invalidation、financial_effect、baseline、public_check 八個文字欄位。target、horizon、來源 metadata、父 ID 與原引用保持不變。實作另限制修訂長度與回覆欄位；有據、同口徑及沒有暗中新主張仍是語義驗收責任。

## 最小驗證

```bash
python -m unittest tests.test_observation_contracts tests.test_observation_contract_cli -v
```

CLI 測試以合成報告檢查：從保存 shortlist 準備 request、外部回覆建立 sidecar、原報告不變、父／證據／scope 漂移拒絕、未知或重複 ID 拒絕、不覆寫既有檔案，以及重複 JSON key／非有限數字拒絕。它們不使用這輪私有評審回覆作為固定答案。

## 封存試驗與離線重播

`benchmarks.observation_contract_trial` 先封存所有修訂請求；全部修訂通過後才建立並封存所有驗收請求。兩階段都必須在各自取得答案前固定，請求、映射、派發與原始回覆均記錄雜湊。它不呼叫模型。

取得另行交付的私有封存包，解開至 repo 根目錄後：

```bash
python -m unittest tests.test_observation_contracts tests.test_observation_contract_cli tests.test_observation_contract_trial -v
python -m benchmarks.observation_contract_trial verify --out output/observation-contract-20261202
python -m benchmarks.observation_contract_trial report --out output/observation-contract-20261202
```

report 重新驗證全部原始回答與派發身分、完整父候選覆蓋及封存內容；accepted 或公開摘要與重算結果不同時拒絕覆寫。重播不呼叫模型，不需要重新取得八份回答。僅有公開 Git 檔案不能重建私有模型回答。

建立新試驗時需使用全新輸出目錄與相應預註冊規格：先 `prepare --source /absolute/path/to/p1-archive --out output/new-p2-trial`；對四份修訂 request 先 `dispatch --request-id ... --agent ...`，收齊後 `ingest-revisions`、`freeze-evaluation`，再派發兩輪驗收、`ingest-evaluation --stage evaluation1`／`evaluation2`，最後 `report`。所有子命令皆須提供相同 `--out`。本輪 protocol 綁定特定 P1 來源雜湊，其他材料必須另行定義新規格，不得覆寫本輪封存。

## 執行與公開邊界

研究用 trial runner 另行保存實際派發與評分紀錄；CLI 的正常執行不代表模型已完成修訂，也不代表評測已通過。已封存 P1 文件及程式保持原版本，本輪另外保存 P2 方法與結果。

公開專案包含程式、測試、方法、公式、文獻、衍生數值及必要雜湊。原始候選、證據、模型 request／response、評審理由及私有映射另交研究者。模型版本快照、provider 呼叫數、token、費用與推論延遲不可觀測時保留未知，不以工作階段數代替。
