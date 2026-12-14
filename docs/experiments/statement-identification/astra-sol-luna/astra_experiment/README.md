# Hypogen × Astra · FY2025 Q2 · 2026-12-14

八家公司歷史重測。直接開啟 Hypogen_Astra_20261214.html，可展開每家公司的兩種原稿和評審理由。所有方向相對逐業務外推的參照值。這些公司先前已參與提示開發，本次結果只能用於探索。

## 離線重算

請在空白資料夾解壓縮後驗證原始檔案。重算使用公開倉庫指定版本和本包的 astra_experiment 目錄。為保留原始腳本雜湊，使用 LF 換行。實驗使用 Python 3.12。

```sh
sha256sum -c SHA256SUMS
git clone https://github.com/ChiShengChen/hypogen-event-research.git source
git -C source checkout --detach 2686ab11c511067af74740b59331e910e63010a6
cp -R astra_experiment source/
cd source
python -m pip install -r requirements.txt
python -m astra_experiment.verify
python -m astra_experiment.report
python -m pytest -q tests/test_identification.py tests/test_statement_scenarios.py
```

重算與產生報告不需模型憑證。verify 使用快取，允許的新呼叫數固定為 0。比對原案的封存檔、模型標籤、提示雜湊、答案、評票及財報檔，並獨立覆算嚴格通過和財報指標。若資料缺失或不一致會報錯。SHA256SUMS 用於檢查檔案一致性，無外部時間戳或數位簽章。

## 設計

- direct 為同一底模直接完成結構化任務，contrast 為加入 PR #89 的聯合劇本提示。兩組拿到相同的財報線索、算術表、欄位要求，一次生成四個立場。每家公司各一份。沒有重抽或人工改寫。
- 新增 64 次呼叫，含 Astra 生成 16 份、Sol 評 Astra 16 票、Luna 評 Astra 16 票、Luna 評 Terra 16 票。從 PR #89 的 joint 封存檔沿用 Terra 生成 16 份及 Sol 評 Terra 16 票。兩位評審分開投票，左右各一次，以公司為推論單位。
- 主要指標為通過結構檢查且兩位評審兩個順序都認可獨立性與證據連結的組數。每個方法分母為 8 家公司乘 4 個立場。整體偏好是另一次判讀。各評審的兩個順序若無法選出同一個方法，計為平手。
- first_hit 只看財報實際所在區間的預排第一條是否符合兩業務的方向，不要求整組嚴格通過。joint_credit 同時要求最高機率的營收區間正確。第二條符合的事後觀察不列為命中。較粗的方向判定不能驗證數額或因果關係。
- 盲評提示不揭露方法或答案來源。既有案例已公開，無法排除模型記憶或評審從措辭猜測方法。報告中的個別金額核對在評分後進行，並未改寫分數。

## 資料

- records/plan.json 含模型、逐案輸入、提示、結構、順序與規則。records/seal.json 記錄計畫及回答的標準化雜湊。
- records/ledger.jsonl 僅列出這次新增的 64 次呼叫。records/calls 包含 96 筆模型回覆、使用量與提示雜湊。answers.json、votes.json 是相同回覆的彙整。
- records/summary.json 包含兩個底模的指標與公司配對重抽統計。outcomes.json 記錄財報出處、參照值與結果。
- records/Astra 與 records/Terra 的 ballots.csv 有左右順序、評語與解盲結果。pairs.csv、paths.csv、checked.json 為逐組及逐條判定。events.csv 和 events.json 為公司層級結果。
- run.py 產生與重播，score.py 套用原計分函式，verify.py 執行核對，report.py 生成本次 HTML。
