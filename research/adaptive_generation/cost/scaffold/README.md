# 已知兩個等價假說時，模型能否選出查核費用較低的一個？

[事前固定的規約](PLAN.md) · [結果](results.json) · [原始 token 與 logits](logits.zip?raw=1) · [重播稽核](audit.json) · [前一輪研究](../README.md)

兩個模型在 576 次二選一比較中全選 A。提供各欄費用的加總式或已算好的總價，都沒有讓模型跟著費用反轉切換答案。前一輪的自由改寫在 72 個超預算原稿上零成功，本輪定位出即使外部提供等價式與已完成的算術，這個 A／B 介面仍可能卡在選擇階段。

例如，非客運營收可以寫成 `r-p` 或 `c+o-p`。若營業費用欄 `c` 收費 3，其餘每欄收費 1，兩式的取證費用為 2 和 5。若改成營收欄 `r` 收費 3，兩式的費用改為 4 和 3。經濟指標和公式都相同，應選的式子隨欄位費用翻轉。

## 配對結果

使用原來的 18 題與兩個凍結的 GGUF 權重。每題交叉兩種費用、兩種順序、四種提示，每模型共 288 筆。各筆都有 192 個原生輸入位置，直接比較 A 和 B 的最終 logits，沒有取樣文字。穩健答對一題需要在兩種費用及兩種順序共四筆都答對。所有列以原始費用表判定正誤。

| 提供的資訊 | Qwen 1.5B 正確 | Qwen 穩健 | Llama 1B 正確 | Llama 穩健 |
| --- | ---: | ---: | ---: | ---: |
| 公式與原始費用表 | 36/72 | 0/18 | 36/72 | 0/18 |
| 另列各欄費用的加總式 | 36/72 | 0/18 | 36/72 | 0/18 |
| 另列已算好的總價 | 36/72 | 0/18 | 36/72 | 0/18 |
| 總價故意對調 | 36/72 | 0/18 | 36/72 | 0/18 |
| 程式直接比較兩式的實際費用 | 72/72 | 18/18 | 72/72 | 18/18 |

總價對調組把 A 和 B 的總價互換，欄位費用表仍正確。每個模型各有 36/72 筆剛好選到錯置總價較低的選項。兩組總價都出現相同的全 A 模式。

| 提供的資訊 | Qwen 選 A | Qwen 交換順序後平均分數正確 | Llama 選 A | Llama 交換順序後平均分數正確 |
| --- | ---: | ---: | ---: | ---: |
| 公式與原始費用表 | 72/72 | 18/36 | 72/72 | 14/36 |
| 另列各欄費用的加總式 | 72/72 | 15/36 | 72/72 | 17/36 |
| 另列已算好的總價 | 72/72 | 18/36 | 72/72 | 17/36 |
| 總價故意對調 | 72/72 | 19/36 | 72/72 | 19/36 |

平均分數是同一價格下，先將兩次 logit 差都換回「原式減展開式」，再取平均。這項分析需要兩個順序的輸出，成本是單次選擇的兩倍。提供正確總價時，平均分數後的正確數為 Qwen 18/36、Llama 17/36。平手數另見 [逐條件結果](results.json)。

## 研究邊界

提供加總式或總價改變了提示資訊與計算分工。18 題都沿用原來的三種會計代換，這是小型模型在固定介面上的診斷，無法估計新機制或大模型的效果。錯置總價也改變了資訊是否自洽。若應用端已掌握候選等價性、欄位集合與價格，可用程式精確比較費用，並將這個比較留作模型策略的基準。配對結果無法決定原始機制是否更值得研究。

## 重現

在專案根目錄執行。離線重算只需 Python 3.12。

```bash
python research/adaptive_generation/cost/scaffold/run.py --output /tmp/hypogen-scaffold-results.json
cmp /tmp/hypogen-scaffold-results.json research/adaptive_generation/cost/scaffold/results.json
python -m pytest -q research/adaptive_generation/cost
```

模型稽核逐筆重建 288 個提示及 token 序列，另將第一題的 16 個條件各自獨立重播。重播播出的 A/B 選擇與批次結果相比，Qwen 有 0/16、Llama 有 0/16 筆差異。復用前一輪的 72 個原始提示時，原生 token 序列逐筆相同，A/B 選擇差異為 Qwen 0/72、Llama 0/72。要重新推論，安裝 [V4 依賴](../../../objective_feedback/v4/requirements.txt)，將符合 [原始權重雜湊](../../../objective_feedback/v4/tasks.py) 的檔案放在 `weights/`。以下指令把各模型原答寫入各自的 ZIP，可將兩個 JSON 放進同一個 ZIP 再用 `--archive` 重算。

```bash
for model in qwen llama; do
  python research/adaptive_generation/cost/scaffold/run.py \
    --weights weights --model "$model" --archive "/tmp/hypogen-scaffold-$model.zip"
done
python research/adaptive_generation/cost/scaffold/verify.py weights
```
