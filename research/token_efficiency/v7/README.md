# V7 從歷史引文定位結果學習選證與停止

**V7 暫不建議取代 V6。** 在三個新虛構事件上，每案額外上限 128 token 時，最短段落優先的效用最高。V7 自動停止比 V6 少用 254 個額外 token，Qwen 少找對 2 次，Llama 持平。以預設成本換算，省下的輸入不足以抵銷漏掉的命中。

## 啟用實驗

```sh
python -m pip install -r research/token_efficiency/v6/requirements.txt
python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
export RESEARCH_TOKEN_EFFICIENCY=v7
export RESEARCH_TOKEN_EXTRA_BUDGET=128
export RESEARCH_TOKEN_COST_PER_100=0.1
```

功能預設關閉。V7 從 V4 選好的證據開始，沿用 [V6 的每案共用額度](../v6/README.md)。128 表示四立場起草合計能多用的可見輸入 token。覆核仍讀取全部合格揭露，生成輸出和實際帳單不受這個上限限制。V7 儲存固定權重，不在使用者請求期間訓練或新增模型呼叫。若找不到分詞器、超過 64 段或額度為零，就保留 V4。

0.1 是每 100 個額外 token 要求的最低預估引文命中增量，可設為非負有限數。這個數值用於研究，不是價格。設為 0 仍會在預估增量不再為正時停止。快取識別包含權重雜湊、成本與額度。查閱 `competition.routing.allocation` 的 `steps`、`spent`、`remaining` 和 `stop`。因預估淨值非正停止時，`rejected` 列出最後一個未採用的候選。

## 學習目標與停止規則

[訓練程式](train.py) 從 V2–V5 已封存的兩個 ASML 案中找出只差一段的證據組合，去除重複立場後共 16 組。每組的標籤為補回前後正確引文數之差，取 Qwen 和 Llama 的平均。缺席目標算錯，補回後原本答對卻改錯的題目也會扣分。兩案共用部分揭露，不能把這 16 組視為獨立事件。

以 ridge regression 擬合段落相對位置、目前段落覆蓋率、相對平均長度的對數、與已選段落的最大字元重合比例。L2 係數為 1，截距不受懲罰。用 [凍結權重](../../../research_app/retrieval_weights.py) 估計每個立場補回一段的命中變化。特徵沒有使用目標答案、評測分數或事件名稱。

每輪從預算內的候選中選擇預估淨值除以額外 token 最高者。淨值為預估命中增量減去額外 token 乘上每百 token 成本再除以 100。排序分母至少為 1。若最佳淨值非正就停止，否則只重算剛改變的立場。這個貪婪算法可能錯過兩段同時出現才有用的情況。不同立場若持有相同證據，模型給出的預估也相同。

## 新案例的獨立測試

[鐵路、零售、發電](probe.py) 三案是另行構造的虛構事件，沒有用來擬合權重。為單獨測試分配與停止，每案各立場固定以同四段起步，另兩段可選，窮舉四種組合。這個實驗直接呼叫分配器，沒有評估 V4 初選。每種組合實跑 [Qwen2.5-Coder 1.5B](qwen.jsonl) 和 [Llama 3.2 1B](llama.jsonl)，以 24 字摘錄選出原段落編號。每個模型取得 60 筆新 logits。每個策略每模型計 3 案 × 4 立場 × 6 目標 = 72 次，重複證據組合重用輸出，不能當成 72 個獨立樣本。

每案上限 128 時，額外輸入是三案合計。最短優先為所有候選指定同一正收益，依實際可見增量選擇。強制繼續組沿用 V7 排序，即使淨值非正也會加到無法繼續。效用等於兩個模型的平均命中數減去額外 token 除以 1,000。效用尺度與預設成本相同。

|策略|額外輸入|Qwen / 72|Llama / 72|效用|
|---|---:|---:|---:|---:|
|立即停止|0|20|16|18.000|
|最短優先|333|26|19|22.167|
|V6|340|24|18|20.660|
|V7 強制繼續|360|23|18|20.140|
|V7 自動停止|86|22|18|19.914|

V7 在鐵路和發電案都立即停止，只在零售案給兩個立場補回同一段市佔揭露，各用 43 個 token。對照強制繼續，主動停止節省 274 個 token，Qwen 少命中 1 次，Llama 持平，效用下降 0.226。最短優先比強制繼續更省且兩個模型都答對更多，顯示在這組資料上，排序本身也有改善空間。

上限提高到 256 和 512 時，V7 都只用 172 個額外 token，效用停在 21.828。相同上限下最短優先分別達 27.796 和 32.996。增加額度無法自行修正低估的證據價值。

[逐案分數與停止紀錄](results.json) 也列出 64、256、512 三種上限。只用三個虛構事件無法確定跨產業效果，尤其段落位置和長度可能只反映特定模型對編號的偏好。這裡測量摘錄定位，沒有測量最終假說是否更有洞見、財報預估是否更準，或真人是否偏好這些假說。

## 含訓練案的整合回放

另以原有四案跑完整 V20 初選與分配，零快取折扣、遺漏代價 32。以 Live 與 Codex 實際可見起草文字重算，檢查每案相對 V4 增量符合 128 的共同上限。兩個短案保留全文。ASML 兩案參與訓練，以下只用於[整合檢查](replay.json)。

|版本|Live 輸入|Codex 輸入|Qwen / 92|Llama / 92|
|---|---:|---:|---:|---:|
|V4|24,655|17,839|43|22|
|V6|24,835|18,019|44|24|
|V7|24,890|18,074|44|27|

## 重算

專案根目錄安裝專案依賴與上述 tiktoken。重訓另用 NumPy 2.3.5。下列命令使用封存分數，不需要模型權重。

```sh
python -m research.token_efficiency.v7.train | diff -u research_app/retrieval_weights.py -
python -m research.token_efficiency.v7.score | diff -u research/token_efficiency/v7/results.json -
python -m research.token_efficiency.v7.replay | diff -u research/token_efficiency/v7/replay.json -
python -m pytest -q tests/test_allocation.py tests/test_stance_evidence.py
```

如需重跑新案例的推論，在乾淨工作目錄先移開 V7 兩份 JSONL，再以 llama-cpp-python 0.3.38 執行 `python -m research.token_efficiency.v7.probe /path/to/weights`。[模型來源與雜湊](../../objective_feedback/v4/tasks.py) 沿用既有設定，權重檔命名為 `qwen.gguf` 與 `llama.gguf`。
