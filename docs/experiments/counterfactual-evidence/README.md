# 反事實假說生成與查核

2026-12-14 · 研究分支 · [架構圖、方程式與事前設計](DESIGN.md) · [程式回歸結果](synthetic/events.csv) · [模型盲評與原票](blind-2026-12-14/README.md) · [測試](../../../tests/test_counterfactual.py)

**核心問題**　如果只能查一份文件，哪一項未知量最可能改變對營運的判斷？這個版本支援出售資產後的持續成本、融資置換、供貨合約三種局部模型。

## Nr4 在流程中做什麼？

[原版 Nr4](../economic-mechanism-generation/REVISE-TABLE.md) 是第四版「先審稿，再修補」的實驗代號。第一次用原生模型起草，第二次用同一底模依[九項缺陷清單](../../../research/economic_eval_revise.py#L46-L80)覆核。第 4 版沿用數字來源檢查，另要求預測及失效條件使用公開可查的指標。[原始對照結果](../economic-mechanism-generation/CONFIRM-NR4-RESULTS.md)量到的是評審偏好。

新方法在審稿之前計算翻轉門檻、選定查核項目、更新財務範圍。可單獨使用計算器，也可以讓模型根據這些紀錄產生假說。正式流程 #61 與歷史 Nr4 保持原樣。

| 程式 | 功能 |
|---|---|
| [counterfactual.py](../../../research/counterfactual.py) | 金額用 Decimal，逐一擾動變數，算條件式損益兩平點、區間、互資訊、查核效用及貝氏更新。 |
| [counterfactual_run.py](../../../research/counterfactual_run.py) | 讀入原有 Event 或有結構的 Case，保存選題紀錄，只讀一份選中的查核檔。另有完整公告拆檔及模型入口。 |
| [counterfactual_benchmark.py](../../../research/counterfactual_benchmark.py) | 離線回歸測試、隱藏標準答案的固定文件題目、外部答案評分。 |
| [counterfactual_compare.py](../../../research/counterfactual_compare.py) | 固定文件、同一底模的四組提示比較，保留每次呼叫與配對差異。 |

## 離線重跑

在儲存庫根目錄依 requirements.txt 安裝套件。下列指令不會呼叫模型。

```bash
D=docs/experiments/counterfactual-evidence
for name in disposal N24; do
  python -m research.counterfactual_run plan --case "$D/examples/$name.json" --out "output/cf/$name"
  python -m research.counterfactual_run resolve --out "output/cf/$name" --evidence "$D/examples/evidence"
done
python -m research.counterfactual_benchmark --out output/cf/synthetic
python -m research.counterfactual_benchmark --blind --out output/cf/blind
python -m pytest -q tests/test_counterfactual.py tests/test_stance_playbook.py
```

| 案例 | 查核前 | 取得證據後 |
|---|---|---|
| [合成出售案例](examples/disposal.json) | 持續營業利益增量介於 −210 與 +210 美元。其餘變數固定在中點，單價門檻為 10。 | [單價 11](examples/evidence/check-p.json)，配套支出仍介於 90 與 110。完整區間變為 −110 至 −90 美元。 |
| [Pactiv N24，歷史回查](examples/N24.json) | 賣方、附件、對手方的同日摘要，明列減損預估及供應計畫。採日末時間代理。 | 缺交付量、採購價及可免除成本等資料。保留關係式，方向未定，不生成估算金額。 |

合成案例的兩個查核都有 0.2781 bit 的事前資訊量，外購單價與配套成本的擾動分別為 400 和 20 美元，重要性經 200 美元正規化後為 1 和 0.1。可得性均為 0.9，每次花一個單位，故優先查單價。依範例假設，正向機制的機率從 0.5 降到 0.2。這組參數只為示範，無實證校準。財務方向由金額區間獨立判定。

### 資料和時間邊界

1. **起始資料。** Case 包含 Event、公司、期間、單位、基準、變數範圍和查核選項。金額用相同幣別和尺度，票息率使用 0.05 這類小數。輸入的 reference 指向「文件 ID:段落 ID」，缺引用會標為情境假設。無可靠界線可省略變數，這時 queries 留空，僅輸出符號模型。所有輸入均須非負。每一變數在各式都是一次項，獨立區間的極值可由所有端點組合算出。若價格和量有約束，結果可能偏寬。
2. **選題。** plan 封存 case.json 與 plan.json。每個 query 的 split 是觀察值的事前分界，兩個 high_if_* 是正負機制下超過該分界的條件機率。事前參數由研究者提供。費用超出預算、零資訊量或零重要性的問題不選。所有機率均是以兩個對立機制為條件，帳面持平另列。
3. **查核。** resolve 重算並核對封存紀錄，再讀取查核目錄下選中的「查核 ID.json」。使用既有 Document 的公布和取得時間，兩者皆不得晚於事件截止點。檢查公司、期間、單位、變數、來源、段落及字面數值。查無紀錄、代理量、期限外資料及矛盾的已知界線都不能改寫原財務範圍。新區間跨越 split 時仍可縮小財務範圍，保留原機率。
4. **覆核。** resolution.json 保留計算、七欄卡與採用的文件，結果有變更時需改用新目錄。以上核對無法自行證實引文的語義、利率單位換算或因果歸屬。文件內的標準化數字、口徑和直接證據標註需由研究者確認。完整紀錄的雜湊可查意外變更，正式盲測仍需事前對外固定版本。

### 匯入完整文件與開放式生成

unpack 接受 SEC 完整 submission 文字檔及原專案 Event JSON，保留第一份以外的文字附件。支援 8-K、6-K、其修訂版及 EX- 開頭的 HTML 或文字附件，未處理 PDF、圖片或網路抓取。meta.json 要提供 id、source、published_at、obtained_at，時間須帶時區。

```bash
python -m research.counterfactual_run unpack --event event.json --meta meta.json \
  --submission filing.txt --out output/cf/full-event.json
```

以下兩個入口會使用原專案的模型服務。discover 由一份 Event 提出兩個競爭機制、待查變數、查核文件與逐字引用，無足夠資料可保留判斷。研究者若有數字可補齊生成的 case.json 副本，並在新目錄執行 plan 或 generate。generate 用已設定的 Case，先產生初稿再讀取所選證據，最後套用 Nr4 審稿與數字覆核。輸入模型的文獻和預算需另行審核。模型輸出不會覆寫程式算出的方向。

```bash
python -m research.counterfactual_run discover --event output/cf/full-event.json \
  --backbone Terra --out output/cf/discovered
python -m research.counterfactual_run generate --case reviewed-case.json \
  --evidence evidence --backbone Terra --out output/cf/generated
```

## 回歸測試與模型比較的解讀

[本次離線結果](synthetic/summary.json)涵蓋三種公式各八組，合計 24 組。原始、翻轉關鍵證據、改變一次性雜訊、缺少關鍵證據四種輸入各 24／24 通過。每組的選項、範圍、方向與對照均由程式構造。此檢查不衡量開放生成、模型勝率或真實財務預測。

固定文件測試可把 tasks.jsonl 逐題分開給其他系統作答。輸入 --answers 的 JSON 以題目 ID 為鍵，以 positive、negative、flat 或 unknown 為值，漏答計錯。勿將可推知答案的測試原始碼、成對題目與輸出表提供給模型。

```bash
python -m research.counterfactual_benchmark --answers answers.json --out output/cf/imported
python -m research.counterfactual_compare --backbone Terra --out output/cf/comparison --max-calls 0
```

比較入口預設只重播，空目錄回傳 incomplete。明確調高 --max-calls 才可使用模型，數值限制本次新增呼叫次數。每一底模完整跑完需要 96 × 4 = 384 次成功呼叫。使用相同目錄可接續，每一題單獨執行，打亂題序，三種覆核輪替先後。N 為直接回答，Ng 為一般覆核，Nr4 採用原缺陷提示，CF 加入經濟關係式與反事實提示。後三組共用 N 的初稿，均多一次推論。所有組別看到相同文件，模型需自行算出方向。四組均為合成題適配版本。該比較隔離提示差異，未測試選文件，也未限制各組實際 token 數相同。各階段用量分開列，計算端到端成本時須加回共用初稿。

所有答案到齊才輸出 report.json，主表按原始案例的四題全對率計算配對差異。因 24 組只來自三個公式，bootstrap 區間僅供開發診斷。[12 月 14 日的實測](blind-2026-12-14/README.md)收錄 Terra 在 96 道合成題的 384 筆回答。另有 12 家公司、48 張假說卡及 144 張換位選票，以 Sol 和 Astra 評估公告假說的查證價值。公告組採 Nr4 加上反事實提示，合成組則單獨評估反事實提示。實際產品評估需另在未見公司進行獨立選題、等資源對照與真人盲評。
