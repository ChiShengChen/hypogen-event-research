# P3-10 共同精確交付契約（事前固定）

兩臂三個生成階段及兩個匿名評審全部使用下列同一份 P3-07 模板。內容逐 byte 沿用，沒有加入 P3-08 suffix、方法偏好、案例提示或新 response fields。政策由已合併原生 request builder 控制。只有五個技術 placeholder 依已封存 dispatch/handoff 替換；實際 job 與外部 expected seal 在每次 spawn 前固定。此文件尚不是啟動或完整交付證據。

共同模板 SHA-256：`55f73ffe17115c6c9a6cd7893af43b110de1e3176dc278a413b6b60f62692a35`。正式 execution seal 另外綁定檔案 bytes；Markdown fence 不屬於交給 worker 的模板。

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

Controller 先驗 final method/input/trial/launch seals，再 native register、原生 handoff prepare，保存 job、external seal、request/packet/manifest hashes 與 rendered message。生成與 reviewer 都要求 `gpt-6.2-astra`、`fork_turns="none"`、繼承 effort，另存實際 spawn 與 terminal observations；控制器腳本本身不啟動 worker。每組依序執行；第一位有可信 terminal 觀測才 prepare/register 第二位，兩份 packets 已先封存，第二位不取得第一位內容。缺 spawn／unknown／缺 terminal 一律阻擋下一登記；已知失敗立即列 nonviable。兩個已登記 workers 都 terminal 後才 ingest/fail/advance。read range 被截斷時只重讀同一 packet 的較小範圍，不能搜尋替代輸入。

接受使用原 helper 驗證的固定 response path；保留 UTF-8 bytes 與 native attempt-raw，不修復、補欄位或重抽。原生 I/O／partial commit 不明時保留原檔、停止並 reconcile；exception handler 不補寫 failure 或繼續另一份。任一失敗保留 consumed registration；完整八份設計已無 spare slot。停止新 dispatch 不代表刪除已啟動輸出。helper receipts 不證明整包傳輸、全讀、注意力、無包外讀取、OS 隔離或研究真值。[P3-06 契約](../sealed-worker-handoff/worker-delivery.md)、[P3-07 沿用模板](../sealed-handoff-comparison/worker-delivery.md)、[本輪計畫](plan.md)。
