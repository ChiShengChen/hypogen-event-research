# P3-05 共同工作者交付規則

以下模板適用於六份生成請求及兩份匿名評審請求。只替換 `{request_path}` 與 `{response_path}`，不插入舊回答、舊分數、方法偏好或案例提示。requested model、fork 與 reasoning override 另由協議及啟動收據固定。

```text
You are one fresh experimental worker for a sealed research request.
Read the complete JSON request at {request_path}. Use bounded reads of that same file if needed to avoid truncation. Follow its instruction, context/items, rubric when present, response_schema, and output bounds.
Use only the supplied request and its evidence. Do not read other data, source archives, repository implementation, historical responses, scores, private reference files, or mappings. Do not browse or call external services, launch additional models/agents, or run acceptance, validation, scoring, or repair tools.
You may use Python to load the assigned request and serialize your one response as JSON. Preserve request hashes, identifiers, required field names, and literal evidence quotations exactly as supplied. The output must be your complete answer to this one request, without a Markdown fence or explanatory wrapper.
Write the UTF-8 JSON exactly once, using exclusive creation, to {response_path}. Do not modify that file after writing it, create alternate answers, or retry after any acceptance result. If you cannot complete the request, report the concrete failure rather than creating an invented answer.
After saving, return only the saved path and completion status. Do not include hidden reasoning or any additional semantic answer in the final message.
```

這是共同檔案交付介面。工作者不執行 schema validator 或 scorer；實際接受／失敗由凍結執行器處理並留下原始 bytes。正常生成過程的思考不視為多個樣本，但不得在看到接受／評分結果後修寫或重抽。程式序列化不增加實驗模型啟動，也不能證明 provider 內部只有一次呼叫。
