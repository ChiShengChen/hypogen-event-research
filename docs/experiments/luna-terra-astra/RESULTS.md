# Hypogen V12 在 Luna、Terra 和 Astra 上的比較

每組 12 題，同題重跑三次。財報六題提供原文證據與頁碼；實驗設計六題要求從八個觀測中選一個。兩個指標分別衡量選擇帶來的預期資訊量、保留集預測的實際改善。數字越大越好。

|方法|財報嚴格／原文精度（各 18 次）|資訊增益|Brier 改善|三次完全一致|有效輸出|單次中位秒數|36 次估算美元|
|---|---:|---:|---:|---:|---:|---:|---:|
|Terra＋V12|9／18|0.2308|0.00553|7/12|36/36|52|0.8272|
|Terra 一般反思|9／18|0.2523|0.00611|10/12|36/36|32|0.4476|
|Luna＋V12|9／16|0.1630|0.00599|5/12|35/36|58|0.1365|
|Luna 一般反思|8／14|0.1414|0.00434|4/12|35/36|27|0.0645|
|Astra 一般反思|9／18|0.2595|0.00975|11/12|36/36|34|2.9850|

三次完全一致指三次有效且財報數值與引用頁相同，或選擇同一觀測。一致不保證正確。重跑不是新增獨立樣本。本輪使用既有題庫。

## 公告回放

兩個小模型各用 V12 生成新題，對手沿用相同公告下已封存的 Astra 反思版首選題。評審為不同工作階段的 Astra，左右對調各評一次。查證員先寫下改判條件，再以公告當日為截止點查找第一手資料。Astra 查證使用前次封存結果。

|模型|案例|兩次偏好|查證模型自評|依事前門檻改判|查證秒數（含事前判斷）|
|---|---|---|---|---|---:|
|Luna|Hillman Solutions|Astra / Luna|False|False|49|
|Luna|Lindsay Corporation|Astra / Astra|False|False|79|
|Luna|AZZ Inc.|Astra / Astra|True|False|51|
|Terra|Hillman Solutions|Astra / Terra|False|False|46|
|Terra|Lindsay Corporation|Astra / Astra|False|False|54|
|Terra|AZZ Inc.|Astra / Astra|False|False|59|

成本包含生成、修正與格式化答案的實測用量，以 OpenAI Standard 短上下文單價換算。主表排除公告評審及外部查證，非帳單金額。並行負載和快取會影響時間與成本。

來源：[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)、[GPT-6.1 Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra)、[GPT-6.2 Astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra)。
