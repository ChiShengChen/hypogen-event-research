# P3-06 共同精確交付契約

這是工程設計紀錄與未來共同模板，不是已啟動比較的證據。適用範圍為明確 v2 trial 的 `direct_astra-s0` 至 `direct_astra-s2`、`hypogen-s0` 至 `hypogen-s2`、`review-1`、`review-2`。生成與評審使用同一模板；原請求中的 instruction、context／items、rubric、response schema 及原有字數上限決定實際研究工作。

## 控制端先完成的工作

先封存未來比較協議、實際 helper source、本文模板及 manifest 契約；再使用原生 runner 建立全新 v2 trial。每次指定一個 request ID 與全新 worker identity，先登記 pending dispatch，再準備 job。下例的路徑與身分都是示意值，實跑必須換成 controller 已知的字面值；不以搜尋、glob 或「最新目錄」推導。

```bash
python -m benchmarks.fresh_generation_trial dispatch \
  --out /absolute/current-trial \
  --id direct_astra-s0 \
  --worker unique-worker-identity

python -m benchmarks.fresh_generation_handoff prepare \
  --trial /absolute/current-trial \
  --id direct_astra-s0
```

控制端保存 `prepare` 回傳的 `job`、`expected_seal`、`request_id`、`request_characters`、`recommended_chunk_characters` 與 `response_path`。這不是向 worker 提供 trial 全部內容的授權。worker 執行環境的 working directory 指向封存的實作 checkout，讓 `python -m benchmarks.fresh_generation_handoff` 解析至該版本；不讓 worker 自己搜尋 repo。

下面模板只替換 job、expected seal、字元數與 response 路徑。`{job_path_shell_quoted}` 須由控制端正確 shell quoting，或改由 argv 陣列傳入相同字面參數；不能用 wildcard、環境推測或未引用的路徑串接。expected seal 是控制端獨立提供的 64 位小寫十六進位字串，不能從 job 內的 manifest 重新讀取作為預期值。兩臂與兩評審的模板本文相同，不加入歷史答案、分數、方法偏好或案例提示。

## 固定 worker 模板

```text
You are one fresh experimental worker for one sealed research request.

Exact job directory: {job_path}
External expected manifest seal: {expected_manifest_seal}
Request length in Unicode characters: {request_characters}
Fixed response file: {response_path}

Read the assigned request only through this exact delivery helper invocation:
python -m benchmarks.fresh_generation_handoff read --job {job_path_shell_quoted} --expected-seal {expected_manifest_seal} --offset 0 --limit 12000

Keep the literal job path and external seal unchanged in every invocation. Read subsequent ranges of the same packet by changing only --offset and --limit. Offsets are zero-based Unicode character positions; each range excludes its end. The default limit is 12000 characters, and no call may exceed 24000. Use bounded calls that fit the tool output budget until all {request_characters} characters have been presented. If a tool truncates output, request a smaller or overlapping range of this same job through the helper. Do not treat a receipt or a successful prefix read as evidence that you received the whole packet.

Never glob, search, select a latest directory, replace a missing request, open request.json or manifest.json directly, derive a new expected seal, or use another job. If validation fails, stop and report the failure. Do not bypass the helper, alter files or hashes, or create an alternative request or answer.

Follow the supplied request's instruction, context/items, rubric when present, response_schema, identifiers, literal quotations and output bounds. Use only the request and its evidence. Do not read other data, source archives, repository implementation, historical responses, scores, private reference files, eligibility labels or mappings. Reviewers may use only the labelled references already inside their anonymous request under its original evidence rules.

The authorized delivery helper internally verifies the frozen trial. You may run that specified reader command; do not separately run acceptance, schema-validation, scoring, repair or other inspection tools. Do not browse, call external services, or launch other models or agents. You may use Python solely to serialize your one answer to the supplied request as UTF-8 JSON.

Write the complete JSON exactly once to {response_path}, using exclusive creation (for example, Python open(path, "x", encoding="utf-8", newline="")). Do not overwrite an existing file, modify the response after writing it, write an alternative answer, or retry after an acceptance result. Do not include a Markdown fence or explanatory wrapper. If you cannot complete the request, report the concrete failure instead of fabricating an answer.

After saving, return only the fixed saved path and completion status. Do not include hidden reasoning or an additional semantic answer in the final message.
```

要求 worker 讀完各個 range 是共同操作規則；helper 的收據不能證明他實際讀完、理解或注意全部內容。透過同一 reader 重讀較小範圍是同一工作者的輸入交付，不是新的候選生成、接受後修訂或獨立樣本。

## 控制端接收與失敗處理

控制端使用已保存的同一 job／external seal 呼叫 `response_path`，再把該回傳路徑交給原生 ingest。controller 不選擇 worker 另行回報的任意路徑，不搜尋替代輸出，不修正語義或 schema：

```python
from benchmarks import fresh_generation_handoff as handoff
from benchmarks import fresh_generation_trial as trial

source = handoff.response_path(launch["job"], launch["expected_seal"])
if request_id in trial.ROUND_IDS:
    result = trial.ingest_review(trial_root, request_id, source)
else:
    result = trial.ingest_generation(trial_root, request_id, source)
```

`response_path` 驗證 live job 與普通檔案，沒有讀取或改寫回答；它不驗證回答內容、不強制已讀所有範圍，也不能證明模型只寫過一次。原生 ingest 保留原始 UTF-8 文字及其 hash，依既有規則接受或記錄失敗。獨占建立與不再修改是 worker 契約，不能被描述成未實作的檔案鎖或 OS 權限隔離。

prepare、reader、輸出缺件或 ingest 失敗都留下具體狀態；不刪除已登記分派、不換 worker 重用同一 job、不改 request hash、不安靜重試。若某個失敗在原生 ingest 前發生，控制端以原生 `record_failure` 記錄該 pending dispatch；native ingest 已記錄失敗時不重複記錄。既有 job 及所有失敗保留。新分派只能在另行登記的比較預算仍可完整交付時進行，並使用新 worker 與新 job。

reader 驗證失敗退出碼為 2，stdout 不含 packet 內容，stderr 為固定 `Handoff rejected; no request content emitted.`。輸出傳輸錯誤退出碼為 1，訊息為 `Verified output transport did not complete.`；它可能已送出部分內容。不要把兩者混為一個保證。任何失敗都不能用直接開檔或舊包 fallback 消除。

## 不能由此契約推論的事

收據只支持「helper 準備了哪個已驗證 range」。它不支持傳輸完成、模型全讀、注意力、研究正確性、獨立真值、沒有包外讀取、惡意併發改檔防護或 sandbox。hash 與外部 seal 是受信任 controller 提供下的完整性綁定，不是 worker 行為的密碼學證明。歷史 trial replay 仍走原 runner；job 的絕對路徑不可搬移來冒充新交付。
