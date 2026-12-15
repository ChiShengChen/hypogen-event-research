# V3｜各立場需要讀相同的公告段落嗎？

啟動服務時設定 `RESEARCH_TOKEN_EFFICIENCY=v3`，工作台設定會顯示 `stance-v3`。以下範例搭配 V20。預設值是 off，V1 用 on，V2 用 v2。

```bash
RESEARCH_MODE=codex RESEARCH_HYPOTHESIS_VERSION=v20 RESEARCH_TOKEN_EFFICIENCY=v3 \
  python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
```

## 何時篩選

[選擇器](../../../research_app/stance_evidence.py)在 V17–V20 的獨立草稿階段使用中英文關鍵字。只接受原流程已篩過截止時間的非模擬揭露。沒有合格文件的純文字流程不會觸發四立場草稿。V12 和 V16 使用 V2 格式。每個設定各有獨立的快取身分。

1. 保留符合金額、百分比、數量與限制條款規則的完整段落。事件提到供應鏈、許可、競爭或時點時，另保留符合相應主題的資料。
2. 依命中詞數分別找出基準、本立場與競爭立場的代表段落。多空互為對照，基準與觀望互為對照。再納入一段額外的本立場線索。若不足半數則按相關度補足，受保護段落可超過半數。同分依輸入順序處理。
3. 四段以內、缺本方或競爭訊號、缺基準和數量線索，或加入提示後 JSON 字元數沒有淨節省時，使用完整證據。字元數只用來快速判斷，不保證實際 token 必然減少。
4. [生成與覆核](../../../research_app/competing.py)會告知模型只看到部分證據，拒收引用未提供段落的草稿。交叉覆核、後續出題都可讀全部原先可見的證據。選擇器不額外呼叫模型或搜尋。各立場的選入、略過、保護理由及回退原因保存在 `competition.stance_evidence`。初始報告的用量沿用 [V2 收據](../README.md)。

## 草稿成本和共用前綴

以下針對 ASML 兩案、Intel 和 NVIDIA 共四個輸入，以程式實際建立各立場提示。每個介面共 16 筆，使用 o200k_base，Live 計訊息正文，Codex 計 stdin。只計起草提示，其他階段、服務端包裝、搜尋、推理與輸出均未計入。兩份 ASML 資料重疊，Intel 和 NVIDIA 都因段落短而使用完整資料。

| 模式 | Live 輸入 | Live 重複前綴 | Codex 輸入 | Codex 重複前綴 |
| --- | ---: | ---: | ---: | ---: |
| off | 33,352 | 24,990 | 24,184 | 18,114 |
| V2 | 26,060 | 19,521 | 19,244 | 14,409 |
| V3 | 24,655 | 15,839 | 17,839 | 10,727 |
| 四立場共用 V3 段落聯集（離線對照） | 25,844 | 19,359 | 19,028 | 14,247 |

V3 的可見輸入相對 off 降低 Live 26.08%、Codex 26.24%。相對 V2，兩個介面都少了 1,405 個 token。每次呼叫與同一事件先前各次呼叫逐一比較，取最長相同前綴。這個理想重用上限在兩個介面都減少 3,682 個 token。

令每個重複 token 平均節省的正常費率比例為 d。假設兩種模式適用相同比例，V3 比 V2 少付的等效輸入 token 是 1,405 − 3,682d。當 d 超過 38.16%，V2 的等效成本更低。實際命中還受到路由鍵、前綴門檻、包裝和服務端行為影響，此處沒有向付費端點發請求。

## 證據保留

以 ASML Q3 為例，多方和觀望保留 Intel 採購，空方保留競爭者資料，基準組省略這兩段。各組都保留接單、指引、供應瓶頸和曝光時間的資料。[封存草稿](../../../docs/guidance-table/scenario-draft.json)四立場所引用的段落都在對應組內。

兩個 ASML 輸入各選五段作事後診斷。Q3 使用接單、指引、供應商、公告與行事曆，財報案使用接單、指引、上次預估、歷史比較和長期區間。跨四立場共 40 個重複檢查，V3 保留 40 個，同段數取開頭保留 30 個、取末尾保留 27 個。逆轉段落順序後仍保留 40 個，但八組中有四組的其他選入段落改變。這是已看過案例的檢查，不足以估計陌生事件的召回率。規則仍可能漏掉隱含反證、特殊單位或同義改寫。

## 引用定位壓力測試

沿用 [V2 的 23 段摘錄](../README.md)，對每個立場都查完整的 23 題。保留原始數字標籤，若該段已省略，直接記為錯誤。其餘題目在可見標籤中取 logit 最大者。這個設計既可能因遺漏失分，也可能因候選變少而得分。它測試任意段落能否被找回，未直接量測新生成交易假說的品質。

Intel 與 NVIDIA 的面板完全相同，重用 V2 原始分數。兩份 ASML 輸入各有三組不同的縮減面板，多方與觀望共用相同面板。每個模型新跑 40 筆，合計 80 筆。按立場展開後每個模型有 92 個計分位置，其中 14 個位置的目標被省略。這些位置共用題目與分數，不應視為獨立樣本。

| 模型 | V2 每組 | V3 多方 | 基準 | 空方 | 觀望 | 四組合計 V2 → V3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-Coder 1.5B | 12/23 | 11/23 | 10/23 | 11/23 | 11/23 | 48 → 43 |
| Llama 3.2 1B | 6/23 | 4/23 | 6/23 | 8/23 | 4/23 | 24 → 22 |

Qwen 因省略段落丟失六個原先答對的位置，另三個在可見時答錯，新增四個答對。Llama 對應為三、二、三。兩個模型的總正確數均下降。V3 留作選用設定，建議以 V2 作為完整證據對照，待新事件的生成盲評及實際 token 收據確認效益。

## 重算

[成本、選段、錯誤分解](results.json) · [Qwen 分數](qwen.jsonl) · [Llama 分數](llama.jsonl) · [推論程式](probe.py) · [評分程式](score.py)

使用專案依賴、Python 3.12 和 tiktoken 0.14.0，在專案根目錄執行。首次下載 o200k_base 詞表需要網路。離線重算使用原有的 V2 JSONL 和本目錄的 V3 分數。

```bash
python -m research.token_efficiency.v3.score > /tmp/hypogen-v3.json
diff -u research/token_efficiency/v3/results.json /tmp/hypogen-v3.json
python -m pytest -q tests/test_stance_evidence.py tests/test_token_efficiency.py
```

若需重新計算縮減面板的 logits，依 [V2](../README.md) 準備相同的 llama-cpp-python 及 GGUF 權重。新分數可能因硬體和浮點差異改變。

```bash
mkdir /tmp/hypogen-v3-fresh
for model in qwen llama; do
  python -m research.token_efficiency.v3.probe weights "$model" "/tmp/hypogen-v3-fresh/$model.jsonl"
done
python -m research.token_efficiency.v3.score --folder /tmp/hypogen-v3-fresh
```
