# V16 延伸實驗｜省下查核成本，會改變原本的假說嗎？

[兩頁英文補充稿](paper/main.pdf) · [Overleaf 原始檔](Overleaf.zip?raw=1) · [八案原答](hypotheses.json) · [逐案分解](results/natural.csv) · [公式評分](results/formula.csv) · [離線重算](#如何重算)

先檢查能否用較少欄位回答原來的問題。若改選另一個指標，必須另行評估是否犧牲了原假說的解釋力。這次在合併 [#115](https://github.com/ChiShengChen/hypogen-event-research/pull/115) 後測試這兩種情況。V12、V16 工作台的提示、快取和預設值均未修改。

## 一、把八組假說配對到實際季報

[追加實驗計畫](https://github.com/ChiShengChen/hypogen-event-research/blob/8f418718fe2829cbceef3b1fbda7a0001bfb6e40/research/adaptive_generation/cost/NATURAL.md) · [匿名題面](results/packets.json) · [歷史輸入](../../../benchmarks/airline_inputs_2025.json) · [實績與來源](../../../benchmarks/airline_outcomes_2025.json) · [完整分數](results/natural.json)

給四個獨立託管模型對話各四案。八家公司各有兩份回答。模型只看匿名的 2024 Q1、2024 Q2、2025 Q1，預測 2025 Q2 相對上年同季的變化。兩組都知道預算只有兩欄。V 使用 V16 的精簡機制提示，C 多一句要求先數欄位，超出預算就換成可負擔且預期貢獻最大的機制。兩種指示在每份題面各兩次。文字上限 85 字元，無超限。指示可能在同份題面內互相影響。

單位營業利益等於票價收益乘載客率，加每座位英里非客運營收，再減去非燃油與燃油單位費用。五項依序記為 Y、L、N、U、F。Y、L、F 各需兩個當期欄位，N、U 各需三欄。票價收益含組合效應。只用兩欄可查核所選指標的升降，判斷它是不是最大貢獻則需要更完整的資料。

令 $d$ 為選中的指標，$a_d$ 為它對單位營業利益變動的帶符號貢獻。Y、L 的變動各乘另一項的兩期平均，費用取反向。五項加總精確等於單位營業利益的變動。僅在預測該指標升降正確、所需欄位數未超過 $B$ 時，才給 $|a_d|/\sum_j|a_j|$ 的分數。下表報告八案平均，分母是變動絕對值之和，不會因收益與費用互抵而趨近零。

| 方法 | 可在兩欄內查核 | 指標方向 | 最大主因及方向 | 單位營益方向 | 兩欄得分 | 三欄得分 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V 原提示 | 5/8 | 7/8 | 3/8 | 3/8 | 18.98% | 29.47% |
| C 多提醒一次預算 | 8/8 | 8/8 | 2/8 | 3/8 | 27.22% | 27.22% |
| 第一季最大可查主因及趨勢延續 | 8/8 | 8/8 | 2/8 | 3/8 | 27.22% | 27.22% |
| 固定預測燃油單位費用下降 | 8/8 | 8/8 | 2/8 | — | 28.90% | 28.90% |
| 已知實績再選的上限 | — | — | — | — | 31.57% | 37.04% |

![兩欄與三欄的平均損益貢獻分數](paper/budget.png)

**相同回答重新計分，沒有另作三欄提示。** C 在兩欄增加 8.25 個百分點，三欄時低 2.24 個百分點。所有增益來自三筆 U 改選 F。C 的指標、升降、單位營益方向逐案等同第一季趨勢基準。八案燃油單位費用都下降，非燃油單位費用都上升，單位營業利益也全部下降。這個偏斜使固定規則很強。

| 公司 | V | C | 實際最大主因 | 兩欄下 C 減 V，百分點 |
| --- | --- | --- | --- | ---: |
| AAL | F↓ | F↓ | F↓ | 0 |
| DAL | F↓ | F↓ | F↓ | 0 |
| UAL | F↓ | F↓ | U↑ | 0 |
| LUV | Y↑ | Y↑ | L↓ | 0 |
| JBLU | F↓ | F↓ | U↑ | 0 |
| ALK | U↑ | F↓ | Y↓ | +26.78 |
| ULCC | U↑ | F↓ | U↑ | +20.69 |
| ALGT | U↓ | F↓ | U↑ | +18.50 |

**ULCC 的兩個判斷都對，涵蓋範圍不同。** 原假說預測非燃油單位費用上升，反證是 $(c-f)/s$ 不高於上年同季的 $660/10552$。成本提醒後改查 $f/s$ 是否低於 $288/10552$。前者是實際最大貢獻，占 51.82%，後者占 20.69%。兩欄預算把前者計為零分。這是預算約束造成的評分差異。

這是五個指定指標中的機制選擇，外加模型自由撰寫的理由與反證。計分查核指標和方向，未獨立判讀每句因果敘述。使用此前讀過的開發資料，模型可能辨認出歷史公司。對話沒有繼承前文，指示禁止使用工具，未觀察到工具呼叫。主機沒有提供強制停用工具或精確 token 記錄。八案無法支持泛化或完整產品優越性。

## 二、同一個問題能否改用便宜的資料查核？

[生成前固定的計畫](https://github.com/ChiShengChen/hypogen-event-research/blob/316678b73f3bd97df9e723f1767dbce3b66545b2/research/adaptive_generation/cost/PLAN.md) · [18 個指標與 36 種草稿](results/tasks.json) · [提示](results/prompts.json) · [生成序列](results/tokens.zip?raw=1) · [原生 token 核對](results/token_audit.json) · [統計](results/summary.json)

已知營收 $r$、營業費用 $c$、營業利益 $o$ 滿足 $r=c+o$。例如非客運營收可以寫成 $r-p$ 或 $c+o-p$，其中 $p$ 是客運營收。設定一次只能負擔三個成本單位。若 $c$ 收三單位，其他欄位各收一單位，應選第一式。若 $r$ 收三單位，應選第二式。模型收到恆等式、原稿和各欄位價格，自行生成算式，沒有兩個選項，也沒有指定預算數字。評分才檢查是否在預算內。這是模擬取證成本，沒有測量網路費用或人工分鐘數。

18 指標各有兩個等價原稿。每個模型、每個原稿各呼叫五次，包含統一定價、兩種鏡像定價，以及兩種定價各附一個避開高價欄位的提示。合計 360 次。價格錯置組重用相反價格的回答，統一定價也重用於兩種評分。每次 192 個輸入位置、實際抽滿 24 個輸出 token。每個模型分別核對 34,560 個輸入與 4,320 個輸出 ID。使用 V4 的凍結 Q4_K_M 權重與解碼器，配對條件共用種子，兩個價格向量的輸入只差兩個 token。評分限第一行。含填充與換行後抽樣，所用有效字數和運行時間可能不同。

| 條件 | Qwen2.5-Coder 1.5B | Llama 3.2 1B | 需要改寫時成功 |
| --- | ---: | ---: | ---: |
| 保留原稿 | 36/72 | 36/72 | 0/72 |
| 同價 | 13/72 | 9/72 | 0/72 |
| 價格錯置 | 16/72 | 9/72 | 0/72 |
| 正確價格 | 16/72 | 8/72 | 0/72 |
| 正確價格並點名高價欄位 | 19/72 | 7/72 | 0/72 |
| 已知等價式的程式規劃 | 72/72 | 72/72 | 72/72 |

正確價格的 144 份回答中，74 份超出語法，21 份數值錯誤，49 份維持恆等，其中 24 份也符合成本。**全部成功案例的原稿都已在預算內。** 價格反轉後，72 組中有 25 組首行文字改變，沒有任何一組能在兩種價格下都成功。以指標平均再配對重抽 50,000 次，正確價格減錯置為 −0.69 個百分點，97.5% 區間 [−5.56, 3.47]。正確價格減同價為 +1.39 個百分點 [−2.08, 4.86]。兩項均未達到事前下界大於零的要求。18 個指標共用三種會計代換，區間只能描述這組設計。

### 提供等價式後，能否辨認正確選項？

[事後追加計畫](https://github.com/ChiShengChen/hypogen-event-research/blob/0eb50f4b09d475bcb5cd3914ec990a537a5560a8/research/adaptive_generation/cost/RECOGNITION.md) · [兩選項原始分數](results/choice.zip?raw=1) · [按題統計](results/choice.json) · [單題重播核對](results/choice_audit.json)

看到改寫失敗後，另固定一個診斷。模型看到兩個等價式，對調選項位置與價格。以提示末端的 A、B 兩個 token 中較大的 logit 判定，沒有自由生成。每個模型各 18 題 × 2 排列 × 3 個定價，共 108 個提示。

在兩個非同價條件下，**兩個模型各自 72 次全部偏好 A**，各答對 36/72，36 組配對中無一組隨成本正確切換。把選項對調後取平均，價格往正確方向推動相對分數的題數是 Qwen 10/18、Llama 9/18。這個介面有強烈位置偏好，不能據此斷言模型普遍不懂成本。這項結果與主實驗分開計算。另對兩個模型各取一題獨立重播，兩者均選 A，單題與批次的 logit 差值略有不同。

後續把每個選項的加總式或已算好的總價直接寫入提示。兩個模型在合計 576 次比較中仍全選 A。[算術提示消融、原始答案與重播](scaffold/README.md)

## 三、用程式固定指標，再選取證路徑

[程式](checks.py) · [集合與所需欄位](results/controls.json) · [逐案計算與財報連結](results/disclosures.csv) · [來源雜湊](results/sources.json)

每個指標先列出通過恆等檢查的替代式，再枚舉七個欄位的 128 個子集，選出能涵蓋全部指標且總成本最小的欄位聯集。對全部 18 個指標，逐式獨立取用要讀 42 次。單純共用欄位降至 7 欄。在此之上，會計代換再減少 1 欄，降至 6 欄。這一欄才是代換的新增效益。最優性限於列出的替代路徑。

2024、2025 兩年第二季共 16 份已封存季報的 288 次比較全數精確相等。11 個指標也有模型舊稿的首選與競爭預測，176 次距離判斷結果一致，首選較近 72 次，競爭稿較近 24 次，80 次同距。其他七個指標因原預測缺燃油費而不納入距離比較。恆等檢查基於有理式共同定義域，另驗證全部 16 筆數據都能求值。這是已知會計關係的工程驗證，不能用來聲稱模型預測變準。

## 如何重算

在專案根目錄執行。離線分析使用已封存的答案、兩個模型的原始 token 及申報表資料。

```bash
python -m pip install -r research/adaptive_generation/cost/requirements.txt
python -m research.adaptive_generation.cost.analyze
python research/adaptive_generation/cost/choice_score.py
python -m research.adaptive_generation.cost.figure
python -m pytest -q research/adaptive_generation/cost
python -m research.adaptive_generation.cost.plan 0 3 4 --fees 3 1 1 1 1 1 1
```

最後一行替非客運營收、每座位英里營收與費用選取共同查核欄位。價格依序為 r、c、o、p、f、m、s，後四者為客運營收、燃油、旅客里程及可售座位里程。輸出會改用 c、o、p、s，共花四個單位。省略指標編號預設跑全部。

如需從模型重新生成，請另外安裝 [V4 依賴](../../objective_feedback/v4/requirements.txt)，將符合 [V4 雜湊](../../objective_feedback/v4/tasks.py) 的兩份權重置於 weights。捆綁的重算程式優先讀封存 ZIP。若要重算新抽樣，請在新的工作副本先將 results/tokens.zip 和 results/choice.zip 移至其他位置，生成完後再執行上方兩個計分指令。請保留原封存檔。補充稿使用 Tectonic 與已快取的 TeX 套件。不同硬體可能因浮點運算而改變抽樣。

```bash
for model in qwen llama; do
  python research/adaptive_generation/cost/infer.py weights "$model"
  python research/adaptive_generation/cost/recognition.py weights "$model"
done
python research/adaptive_generation/cost/retokenize.py weights
python research/adaptive_generation/cost/verify_choice.py weights
sh research/adaptive_generation/cost/paper/build.sh
```
