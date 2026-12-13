# 審稿修補（Nr4）對原生答案：Terra 與 Astra 對照表

狀態：**開發階段結果，2026-12-13，不是確認性測試。** 正式流程仍是 #61。完整的方法、限制與各版本的經過見 [REVISE.md](REVISE.md)（英文）。

- **Nr4 是什麼**：拿模型的原生答案（N）當草稿，用同一個模型多呼叫一次。這次呼叫先依固定的九項缺陷清單審稿，再只修補有缺陷的欄位。
- **比的是什麼**：同一個模型的 Nr4 卡片對它自己的原生卡片，由 `gpt-5.6-sol` 盲評。每對投兩票、位置對調；兩票投同一邊才算勝，其餘算平手。分數是（勝 + 0.5 × 平）÷ 事件數，0.5 代表沒有差別。
- **題目與卡片原文**：題目的原文在本頁下方，每個事件的公告摘錄與兩個模型的卡片原文在 [REVISE-TABLE-CARDS.md](REVISE-TABLE-CARDS.md)。

## 結果

<!-- SUMMARY:START -->
| 模型 | 事件集 | 事件數 | Nr4 勝 / 平 / 負 | 分數（95% 區間） | 無來源數字（原生 → Nr4） | 字數中位（原生 → Nr4） | 審稿呼叫耗時中位 | 重試 | 退回草稿 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Terra | dev72 | 24 | 23 / 1 / 0 | 0.979（0.938–1.000） | 6 → 0 | 618 → 912 | 27 秒 | 0 | 0 |
| Astra | dev72 | 24 | 20 / 3 / 1 | 0.896（0.792–0.979） | 10 → 0 | 664 → 923 | 26 秒 | 10 | 0 |
| Terra | dev | 12 | 10 / 2 / 0 | 0.917（0.792–1.000） | 2 → 0 | 706 → 1068 | 28 秒 | 0 | 0 |
<!-- SUMMARY:END -->

- **事件集**：`dev72` 是 #72 的 24 個事件，公告日在 2024 年 7 月到 9 月。`dev` 是新一批的 12 個開發事件，公告日在 2026 年 10 月到 12 月。Astra 只跑了 `dev72`。
- **無來源數字**：稽核規則在卡片裡找到、對不到公告摘錄來源的數字個數，整個事件集合計。
- **重試與退回草稿**：審稿呼叫重做一次的卡片數，以及兩次都失敗、改用原生卡片的張數。Astra 的 10 次重試都是呼叫逾時（360 秒），不是內容被退回。
- **成本**：每次審稿呼叫 Terra 約 US$0.011，Astra 約 US$0.14，各約等於該模型一次原生呼叫的費用。

### 怎麼讀

- **兩個模型的 Nr4 都勝過自己的原生答案。** 同樣 24 個事件，Terra 是 23 勝 1 平 0 負，Astra 是 20 勝 3 平 1 負。
- **Astra 的幅度小一些，因為它的原生卡片缺陷本來就少。** 審稿列出「預測太容易成立」的，Astra 有 9 張，Terra 有 20 張；列出「沒有今天就能做的查核」的，Astra 13 張，Terra 23 張。Astra 有 1 張（N16）審稿沒列任何缺陷，卡片原封不動，算平手。
- **無來源數字都清掉了。** 原生卡片裡 Terra 有 6 個、Astra 有 10 個，修補後都是 0。
- **Astra 唯一輸的一件，公告摘錄沒有實質內容。** N07 的摘錄只有申報格式與前瞻性聲明。原生答案說先讀正文與附件，Nr4 卻自行假設了一項付款義務，評審兩票都投原生。
- **沒有比的**：這裡是各模型對自己的原生答案。Terra 的 Nr4 卡片沒有直接對 Astra 的原生卡片評過。

### 限制

- **評審偏好，不是事後結果。** 缺陷清單是讀了評審理由後寫的，所以分數反映的是評審偏好這種結構，不等於研究品質提升了這麼多。
- **這 24 個事件是開發用資料。** 公告在 2024 年，落在模型的訓練資料範圍內。Nr4 的規則是看過 Terra 在這批事件上的結果後調的；Astra 沒有另外調整，直接套用同一份指令。
- **Astra 的 0.90 可能偏高。** 有 10 張卡因呼叫逾時重試，而程式把「逾時」當成退回原因放進了重試的輸入，等於多一句「上次被退回，這次必須修正」。這 10 張平均比一次完成的卡片長約 120 字，而且 10 張全勝。只看一次完成的 14 張，是 10 勝 3 平 1 負，分數 0.82。這是程式的疏失，下一版只會把內容被退回的原因放進重試。
- **只有一位評審**（`gpt-5.6-sol`），沒有用 Opus 交叉評審。

## 題目原文

每個事件的題目由三部分組成：一句任務、公告摘錄，以及作答指令。下面是原文，未經翻譯或改寫。

**任務（每個事件一句，只換公司名稱）**

<!-- QUESTION:START -->
> 依當日公告，選出未來 180 天最值得用一小時查證、能改變對 〔公司名稱〕 營運判斷的首選假說。
<!-- QUESTION:END -->

研究期間是公告日起 180 天。模型只看得到公告日當天為止的公告摘錄，不能使用工具。

**原生答案（N）的作答指令**

<!-- NATIVE_PROMPT:START -->
> 請直接回答研究任務，用繁體中文交付你最推薦、最值得研究的一項可驗證營運假說。只用提供的截止日資料。填入相應欄位；沒有依據的欄位可留空。
<!-- NATIVE_PROMPT:END -->

模型依這個指令填寫七個欄位：機制、條件與替代解釋、預測、否證條件、財務影響、基準、公開查核。

**審稿修補（Nr4）的指令**

輸入是同一份任務與公告摘錄，加上原生卡片（`draft`）和稽核規則找到的無來源數字（`flagged_numbers`）。

<details><summary>展開 Nr4 指令全文</summary>

<!-- REVISE_PROMPT:START -->
> 你是研究審稿人。draft 是研究員就此事件寫的首選假說，evidence 是截止日可見的原始證據。先審稿，再只修補有缺陷的地方，用繁體中文交回定稿。refused 若存在，是你上一份定稿被退回的原因，這次必須修正。
> 一、審稿。在 issues 列出 draft 確實存在的缺陷，每項給 code 與一句說明；沒有缺陷就留空陣列。
> - vague_mechanism：沒有寫出事件經由哪個具體營運環節（客戶、產品、專案、合約條款或資金用途）傳到營收、成本、現金或資本結構，或只是複述公告條款。
> - unsupported_leap：機制的關鍵一步在 evidence 中沒有任何依據。
> - no_rival：沒有寫出最主要的替代解釋，或沒有說明哪項觀察能區分兩者。
> - trivial_prediction：prediction 在替代解釋下同樣會成立、靠例行申報幾乎必然成立、列出多項而任一項即算成立，或門檻沒有定義（例如「重大」「可辨識」）。
> - self_report_only：必須等公司自己承認因果，才能判定 prediction 或 invalidation。
> - wrong_metric：指標不適合這類公司或事件，例如對投資公司用營運現金流衡量配息能力。
> - period_mismatch：要核對的資料不會在研究期間內公布，或期間對不上。
> - check_not_today：public_check 沒有今天就能做、而且結果可能改變判斷的步驟；只列未來文件，或今天能查的資料與核心主張無關。
> - unsupported_number：出現 evidence 沒有、也無法由 evidence 推算的數字或事實。flagged_numbers 是程式在 draft 中對不到 evidence 來源的數字，每一項都屬於這類，必須列入。
> 二、修補。
> 1. 沒有被列為缺陷的欄位照抄 draft 原文。不要為求保險把具體說法改成籠統說法，也不要刪掉 draft 已有的具體營運環節、門檻、日期或算式。
> 2. no_rival：在 condition 補上主要替代解釋，以及哪項公開觀察能區分兩者。
> 3. trivial_prediction、self_report_only：把 prediction 改成首選假說成立時在研究期間內會出現、替代解釋下不會出現的結果；invalidation 寫相反而且同樣可以核對的結果。門檻只能用與主張有直接經濟關係的數字、日期或基準，不可借用無關的數字。evidence 沒有合用的門檻時，保留 draft 的具體預測，改為指明要比較的指標、基準期間和方向。不可把預測改得比證據所能支持的更激進，也不可改成「目前無法設定預測」。
> 4. check_not_today：public_check 第一步寫今天就能查的既有公開文件（例如最近一期 10-Q 或 10-K、公告附件、主管機關公開紀錄），指明要取的數字或條款，以及查到什麼會改變判斷；不可只是重讀 evidence 已提供的內容。研究期間的後續追蹤列在其後。
> 5. vague_mechanism、unsupported_leap、wrong_metric、period_mismatch：改成有 evidence 依據、對這類公司最直接的營運環節、指標與期間；沒有依據的推論標明待查。
> 6. 不得新增 evidence 沒有的數字或事件；推算要寫出算式。flagged_numbers 的每個數字擇一處理：換成 evidence 的數字；用 evidence 的數字寫出算式，例如「5,000 萬美元 × 8% ＝ 400 萬美元」；或刪除。假設性的例子改用 evidence 中的實際金額。這些數字所在的欄位視為有缺陷，可以改寫。
> 7. 定稿各欄位要互相一致：改了 mechanism，condition、prediction、invalidation 與 financial_effect 就要對應同一個機制。
> 8. prediction 與 invalidation 用到的每個指標，都必須能從這類公司實際會申報或公布的文件取得（定期報告、8-K、公開說明書、主管機關紀錄、新聞稿）。不可要求通常不公開的資料，例如單筆資金的實際去向、同一批客戶、門市、人員或投資人的前後變化、管理層的時間分配。需要這類資料才能判定時，改用公開文件中最接近的指標，並在 condition 說明它還會受哪些因素影響。
<!-- REVISE_PROMPT:END -->

</details>

**評審的題目**

<!-- JUDGE_PROMPT:START -->
> 你是獨立盲評研究員。若只有一小時可追查，哪個首選假說更值得研究？只依輸入判斷事件到現金流或營運的具體機制、與替代解釋的可區別性、當日可開始執行且可能改判的查核。尚未證實的假設可接受，但扣除虛構事實、不相符期間或無法核對的指標。同等可用時投平手。不要因篇幅、格式或擺放位置加分。勿猜作者。
<!-- JUDGE_PROMPT:END -->

評審看到的是兩張卡片，標成 A 和 B，不知道哪張出自哪個做法。

## 逐件結果（dev72 的 24 個事件）

點編號可以看該事件的公告摘錄與四張卡片原文。

<!-- EVENTS:START -->
| 編號 | 公司 | 公告日 | 類別 | 公告 | Terra：Nr4 對原生 | Astra：Nr4 對原生 |
|---|---|---|---|---|---|---|
| [N01](REVISE-TABLE-CARDS.md#n01) | SOLENO THERAPEUTICS INC | 2024-07-19 | agreements | [8-K](https://www.sec.gov/Archives/edgar/data/1484565/000119312524181717/d817873d8k.htm) | Nr4 勝 | Nr4 勝 |
| [N02](REVISE-TABLE-CARDS.md#n02) | Repay Holdings Corp | 2024-07-02 | other disclosures | [8-K](https://www.sec.gov/Archives/edgar/data/1720592/000095017024080665/rpay-20240702.htm) | Nr4 勝 | Nr4 勝 |
| [N03](REVISE-TABLE-CARDS.md#n03) | Alpine Income Property Trust, Inc. | 2024-07-18 | other disclosures | [8-K](https://www.sec.gov/Archives/edgar/data/1786117/000155837024009896/pine-20240718x8k.htm) | Nr4 勝 | Nr4 勝 |
| [N04](REVISE-TABLE-CARDS.md#n04) | NEWS CORP | 2024-09-11 | other disclosures | [8-K](https://www.sec.gov/Archives/edgar/data/1564708/000156470824000468/nws-20240910.htm) | Nr4 勝 | Nr4 勝 |
| [N05](REVISE-TABLE-CARDS.md#n05) | COCA COLA CO | 2024-08-09 | other disclosures | [8-K](https://www.sec.gov/Archives/edgar/data/21344/000155278124000465/e24341_ko-8k.htm) | Nr4 勝 | 平手（兩票：Nr4、原生） |
| [N06](REVISE-TABLE-CARDS.md#n06) | Federal Home Loan Bank of Dallas | 2024-09-27 | financing | [8-K](https://www.sec.gov/Archives/edgar/data/1331757/000133175724000179/fhlbd-20240923.htm) | Nr4 勝 | Nr4 勝 |
| [N07](REVISE-TABLE-CARDS.md#n07) | MIND TECHNOLOGY, INC | 2024-07-22 | other disclosures | [8-K](https://www.sec.gov/Archives/edgar/data/926423/000143774924023134/mind20240719_8k.htm) | Nr4 勝 | 原生勝 |
| [N08](REVISE-TABLE-CARDS.md#n08) | NISOURCE INC. | 2024-09-09 | other disclosures | [8-K](https://www.sec.gov/Archives/edgar/data/1111711/000119312524215887/d849655d8k.htm) | Nr4 勝 | Nr4 勝 |
| [N09](REVISE-TABLE-CARDS.md#n09) | Knightscope, Inc. | 2024-08-07 | agreements | [8-K](https://www.sec.gov/Archives/edgar/data/1600983/000110465924086770/tm2421114d1_8k.htm) | Nr4 勝 | Nr4 勝 |
| [N10](REVISE-TABLE-CARDS.md#n10) | Under Armour, Inc. | 2024-09-06 | leadership | [8-K](https://www.sec.gov/Archives/edgar/data/1336917/000133691724000146/ua-20240904.htm) | 平手（兩票：Nr4、原生） | Nr4 勝 |
| [N11](REVISE-TABLE-CARDS.md#n11) | FUELCELL ENERGY INC | 2024-08-02 | agreements | [8-K](https://www.sec.gov/Archives/edgar/data/886128/000155837024010733/fcel-20240802x8k.htm) | Nr4 勝 | Nr4 勝 |
| [N12](REVISE-TABLE-CARDS.md#n12) | Cartesian Growth Corp II | 2024-07-16 | financing | [8-K](https://www.sec.gov/Archives/edgar/data/1889112/000110465924079930/tm2419447d1_8k.htm) | Nr4 勝 | Nr4 勝 |
| [N13](REVISE-TABLE-CARDS.md#n13) | Gain Therapeutics, Inc. | 2024-09-06 | agreements | [8-K](https://www.sec.gov/Archives/edgar/data/1819411/000110465924097781/tm2423330d2_8k.htm) | Nr4 勝 | 平手（兩票：原生、Nr4） |
| [N14](REVISE-TABLE-CARDS.md#n14) | VSE CORP | 2024-08-20 | leadership | [8-K](https://www.sec.gov/Archives/edgar/data/102752/000010275224000077/vsec-20240820.htm) | Nr4 勝 | Nr4 勝 |
| [N15](REVISE-TABLE-CARDS.md#n15) | Brixmor Property Group Inc. | 2024-07-30 | leadership | [8-K](https://www.sec.gov/Archives/edgar/data/1581068/000158106824000035/brx-20240724.htm) | Nr4 勝 | Nr4 勝 |
| [N16](REVISE-TABLE-CARDS.md#n16) | GLADSTONE CAPITAL CORP | 2024-08-22 | leadership | [8-K](https://www.sec.gov/Archives/edgar/data/1143513/000119312524205389/d227586d8k.htm) | Nr4 勝 | 平手（審稿未列缺陷，卡片未改，不投票） |
| [N17](REVISE-TABLE-CARDS.md#n17) | COMTECH TELECOMMUNICATIONS CORP /DE/ | 2024-09-16 | leadership | [8-K](https://www.sec.gov/Archives/edgar/data/23197/000002319724000092/cmtl-20240912.htm) | Nr4 勝 | Nr4 勝 |
| [N18](REVISE-TABLE-CARDS.md#n18) | European Wax Center, Inc. | 2024-08-06 | leadership | [8-K](https://www.sec.gov/Archives/edgar/data/1856236/000095017024091190/ewcz-20240801.htm) | Nr4 勝 | Nr4 勝 |
| [N19](REVISE-TABLE-CARDS.md#n19) | Perfect Moment Ltd. | 2024-08-29 | financing | [8-K](https://www.sec.gov/Archives/edgar/data/1849221/000149315224034368/form8-k.htm) | Nr4 勝 | Nr4 勝 |
| [N20](REVISE-TABLE-CARDS.md#n20) | PureCycle Technologies, Inc. | 2024-09-13 | agreements | [8-K](https://www.sec.gov/Archives/edgar/data/1830033/000095017024106348/pct-20240911.htm) | Nr4 勝 | Nr4 勝 |
| [N21](REVISE-TABLE-CARDS.md#n21) | Solidion Technology Inc. | 2024-09-16 | agreements | [8-K](https://www.sec.gov/Archives/edgar/data/1881551/000121390024078844/ea0214593-8k_solidion.htm) | Nr4 勝 | Nr4 勝 |
| [N22](REVISE-TABLE-CARDS.md#n22) | Blue Owl Credit Income Corp. | 2024-07-24 | financing | [8-K](https://www.sec.gov/Archives/edgar/data/1812554/000181255424000038/orcic-20240723.htm) | Nr4 勝 | Nr4 勝 |
| [N23](REVISE-TABLE-CARDS.md#n23) | Federal Home Loan Bank of Topeka | 2024-07-30 | financing | [8-K](https://www.sec.gov/Archives/edgar/data/1325878/000132587824000173/fhlbt-20240724.htm) | Nr4 勝 | Nr4 勝 |
| [N24](REVISE-TABLE-CARDS.md#n24) | Pactiv Evergreen Inc. | 2024-07-12 | transactions | [8-K](https://www.sec.gov/Archives/edgar/data/1527508/000095017024083268/ptve-20240712.htm) | Nr4 勝 | Nr4 勝 |
<!-- EVENTS:END -->

## 重現方式

```bash
python -m research.economic_eval_revise_v4 generate --study dev72 --backbones Terra,Astra --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v4
python -m research.economic_eval_revise_v4 judge --study dev72 --backbones Terra,Astra --pair Nr4vN --judge sol --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v4
python -m research.economic_eval_revise_v4 report --study dev72 --backbones Terra,Astra --pair Nr4vN --judge sol --output <output> --source <output>/dev72-revise-v2-control --out <output>/dev72-revise-v4
python -m research.economic_eval_revise_table --study dev72 --backbones Terra,Astra --run <output>/dev72-revise-v4 --also dev=<output>/dev-revise-v4
```

Astra 的原生卡片取自 #72 的紀錄（`<output>/dev72`），先複製進 `<output>/dev72-revise-v4/cards/` 再執行第一行。
