# Token Efficiency V2

V2 將多段公告共同的來源欄位只寫一次。模型仍分別起草多方、空方、基準與觀望，個別草稿看不到其他立場的回答。啟動服務前設定 `RESEARCH_TOKEN_EFFICIENCY=v2`。改成 `on` 使用 V1，改成 `off` 使用原版。重啟後可透過 `GET /workbench/config` 查看 `token_efficiency`。

## 四份公告的輸入成本

使用 [ASML 兩份重疊案例、Intel 與 NVIDIA](../../research_app/examples/) 的初始可見資料。以 o200k_base 計算四個草稿提示與 V20 出題提示。各階段獨立建立，出題包不含新生成的覆核意見。Live 計兩則訊息的正文。Codex 計 stdin，schema 檔由 CLI 另行處理。未計入交叉覆核、服務端包裝、工具、推理及輸出。所有版本使用相同的原文和欄位值。

| 階段與介面 | off | V1 | V2 | 相對 off 減少 | 相對 V1 減少 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 四立場草稿 · Live | 33,352 | 28,924 | 26,060 | 21.86% | 9.90% |
| 四立場草稿 · Codex | 24,184 | 22,108 | 19,244 | 20.43% | 12.95% |
| 出題 · Live | 23,171 | 20,434 | 19,718 | 14.90% | 3.50% |
| 出題 · Codex | 15,759 | 14,942 | 14,226 | 9.73% | 4.79% |

例如 NVIDIA 的 V20 Codex 出題，四段證據分屬兩份文件，輸入由 3,182 降為 3,039，再降為 2,851。Intel 的兩段資料分屬兩份來源，V1 與 V2 同為 2,599。單段公告沿用 V1 的精簡 JSON。不同模型的 tokenizer 對字元長度與 token 數的對應會有差異。

## 證據與快取

[封裝程式](../../research_app/token_efficiency.py)只處理模型輸入最上層的 evidence。全體一致的來源欄位放在 shared_by_all_paragraphs，各文件的差異放在 by_document_id。paragraphs 按原序保留每段 ID、段號、原文和其他專屬資料。同一文件的來源欄位有衝突，或封裝沒有減少 JSON 字元數時，沿用原陣列。原始報告、驗證程式與引文索引仍使用逐段資料。[逐案重算](score.py)將出題資料展開後和原資料逐欄比較。

四立場的 stance 放在共同資料末尾。原本的草稿流程已採用這個順序。V2 在 OpenAI 官方 Live 端點使用系統訊息與共同輸入的雜湊作為 [prompt_cache_key](https://developers.openai.com/api/docs/guides/prompt-caching)，第三方端點與 Codex 由各自服務管理快取。模型和服務端條件會影響是否命中。V2 草稿中的重複前綴量為 Live 19,521、Codex 14,409，表中保留全部輸入，沒有扣除假想的命中。

V2 在 Store 建立初始報告時，將服務回傳的用量存為報告 JSON 的 `token_receipts`。每筆含 stage、input_tokens、cached_input_tokens、output_tokens。快取 token 已包含在輸入數內。欄位缺失記為 null，無回應的失敗呼叫可能缺少收據。Codex 每個完成回合各記一筆。重讀相同報告取得原有紀錄，統計時請以報告 ID 去重。範圍限初次建稿，後續追問與直接呼叫 adapter 的額外用量須另計。已用模擬服務驗證兩種收據格式，實際供應商命中率與帳單待量測。

## 引用定位與 Pareto 比較

[模型測試](retrieval.py)給每段加一個數字標籤，輸入完整證據後，要求兩個小模型找出指定連續 24 字元的來源。每段取正中間片段，檢查它在同案中只對應一段。取合法單一數字中 logit 最高者。每個模型每種格式有 23 題，包含兩個重疊的 ASML 輸入。各題用相同次序，推論時只重用當前案例同一格式的 KV 前綴。成本按每題完整原生 token 數加總，包含重用部分。模型使用各自的 chat 模板與凍結 Q4_K_M 權重。

若另一格式正確數至少一樣多、輸入至多一樣長，且其中一項嚴格較好，該格式即被支配。每個模型各自比較。原文比對即可定位全部片段，此測試只量測模型讀取引文的能力。多空假說的獨立性、經濟解釋、反證與完整交易問題品質仍需要重新生成與盲評。

| 模型 | 格式 | 完整輸入 token | 正確定位 | Pareto 前緣 |
| --- | --- | ---: | ---: | --- |
| llama | off | 36,605 | 4/23 | 否 |
| llama | compact-v1 | 32,718 | 6/23 | 否 |
| llama | evidence-v2 | 27,194 | 6/23 | 是 |
| qwen | off | 42,728 | 14/23 | 否 |
| qwen | compact-v1 | 38,841 | 14/23 | 是 |
| qwen | evidence-v2 | 31,859 | 12/23 | 是 |

相較 V1，Qwen 使用 V2 少了 6,982 個 token，兩題由錯轉對、四題由對轉錯，包含 NVIDIA 的記憶體供應段落。Llama 少了 5,524 個 token，三題由錯轉對、三題由對轉錯。每案固定猜第一段可得 4/23，直接比對原文可得 23/23。已知精確引文時應優先使用字串比對。模型在同一份資料的不同表示下可能選到不同段落，因此 V2 採用明確開啟的方式。

[逐案分數與引文 ID 變化](results.json) · [Qwen2.5-Coder 1.5B 原始分數](qwen.jsonl) · [Llama 3.2 1B 原始分數](llama.jsonl)

## 重現流程

在專案根目錄使用 Python 3.12，安裝專案依賴及 tiktoken 0.14.0。重算需要 o200k_base 詞表，首次使用可能下載。以下指令從已封存的模型分數重建報表。

```bash
python -m research.token_efficiency.score > /tmp/hypogen-v2.json
diff -u research/token_efficiency/results.json /tmp/hypogen-v2.json
python -m pytest -q tests/test_token_efficiency.py
```

若要重新進行本機推論，另安裝 [V4 CPU 依賴](../objective_feedback/v4/requirements.txt)。將符合 [權重 SHA-256](../objective_feedback/v4/tasks.py) 的兩個檔案放在 weights/qwen.gguf 和 weights/llama.gguf。指定新的輸出目錄，避免混入舊紀錄。量化模型的浮點結果可能依硬體而異。

```bash
mkdir /tmp/hypogen-v2-fresh
for model in qwen llama; do
  python -m research.token_efficiency.retrieval weights "$model" "/tmp/hypogen-v2-fresh/$model.jsonl"
done
python -m research.token_efficiency.score --folder /tmp/hypogen-v2-fresh
```
