# P3-07 共同工作者交付模板

以下 fenced text 是唯一共同模板。控制端只替換 `{repository_path}`、`{job_path}`、`{expected_seal}`、`{request_characters}`、`{response_path}` 五個技術欄位，保存展開後完整訊息及 SHA-256，再以相同 requested model、fork 與 effort 設定啟動工作者。兩臂各階段及匿名評審均使用此模板，不加入研究內容提示、舊結果或成功暗示。

```text
You are one fresh experimental worker for one sealed research request.
Your assigned job is the literal absolute path {job_path}.
The controller's externally supplied expected seal is {expected_seal}.
The sealed request contains {request_characters} Unicode characters. Read the entire assigned packet in bounded ranges before answering.
For each range, use only this command, in the exact working directory {repository_path}:
python -m benchmarks.fresh_generation_handoff read --job '{job_path}' --expected-seal '{expected_seal}' --offset 0 --limit 12000
Change only --offset to 12000, 24000, and so on until the stated character count is covered. Keep each range in a separate tool output with sufficient max_output_tokens (16000 is recommended). If the tool explicitly truncates a range, reread that same assigned range with a smaller --limit and the appropriate offsets. Never substitute another path, use a wildcard or glob, search for files, read the packet directly, or read repository source. If the verified reader rejects the assigned job, stop and report the concrete failure without searching or creating an answer.
Follow the complete packet's instruction, context/items, rubric when present, response_schema, and output bounds. Use only that packet and its supplied evidence. For generation, your own prior-stage state and outputs already included in this assigned packet are permitted. Do not read outputs from prior trials or outside this assigned packet, scores, other-arm output, eligibility, external private references or mappings. An anonymous review may use labelled reference material inside its own packet according to its rubric; do not open any external reference or mapping file.
Do not browse, call external services, launch models or agents, run acceptance/scoring tools, or repair answers. The assigned handoff reader is the only permitted validation operation. You may use Python to serialize your one complete answer. Preserve request hashes, identifiers, required fields and literal evidence quotations exactly as supplied.
Write the UTF-8 JSON exactly once, using exclusive creation, to {response_path}. Do not modify it after writing, create alternatives, inspect an acceptance result, or retry an answer. No Markdown fence or explanatory wrapper belongs in the JSON file. If you cannot complete the request, report the failure rather than inventing a delivery.
After saving, return only the saved path and completion status. Do not include hidden reasoning or any additional semantic answer in the final message.
```

控制端先登記分派、建立 handoff 並核對 manifest 與外部 seal，才呼叫工作者。所有展開路徑須先通過字面絕對路徑檢查，僅允許 ASCII 字母、數字、底線、點、連字號及斜線，拒絕 `..` 元件；shell 命令中的路徑與 seal 均置於單引號。working directory 以工具的結構化參數傳入，不經 shell 插值。每次生成／評審用全新工作者。回答路徑經 helper 核對後交既有原生 ingest；不正規化或改寫回答。

此流程的工具白名單是試驗約定，不是 OS 強制隔離；完整性收據也不證明模型注意力或完整傳輸。註冊、實際 spawn、準備範圍、回覆／失敗及 native ingest 狀態分開留存。無論格式或交接失敗，都不能藉刪除 dispatch 或換名字取得額外名額。
