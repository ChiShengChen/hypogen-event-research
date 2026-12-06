# Terra 證據判定器修正：六案回放與 80 案配對比較

## 主要結果

基準版 35/80，修正版 48/80。四類各 20 案，正確率等於平衡正確率。配對差 +16.25 個百分點，分層配對 bootstrap 95% CI [+8.75, +23.75]；雙尾精確 McNemar p=0.0010。修正 14 案、原先正確後改錯 1 案。

|標準判定|原版正確|修正版正確|
|---|---:|---:|
|Supported|7/20|14/20|
|Refuted|8/20|15/20|
|Not Enough Evidence|19/20|18/20|
|Conflicting Evidence/Cherrypicking|1/20|1/20|

60 個非反駁案例被誤判為反駁的總數為 8 → 15，其中修正版新增 7 案。

## 六個開發失誤的逐案回放

六案在上輪均是資料集標記 Refuted、Terra 在完整人工 QA 下輸出 Not Enough Evidence。下面解讀的是當時輸入所能支持的判斷。

### av-108　CNN 曾發出死訊？

> CNN announces on social media that President Donald Trump dies from COVID-19.

舊版回答已辨認三條線索：CNN 同月網站索引找不到對應報導、限定 CNN 帳號的字串查詢沒有命中，以及相似貼文來自冒名帳號。疾病本身是否屬實無法回答發布者是誰。

這是可修的來源歸屬問題。多個針對指定來源的負面查核加上替代出處，比單一搜尋落空更有力；精確字串仍可能漏掉不同措辭。

修正版回放：**Not Enough Evidence**。

### av-177　特定時點是否使用補充氧氣？

> President Trump is not on supplemental oxygen.

舊版正確摘出醫師表示病程中曾給氧。封包沒有明確對齊原說法所指時刻與給氧時間。

若原句被解為整段病程都未給氧，醫師證詞可反駁；若指發言當下，兩者可能同時為真。保留時態差異，避免靠放寬時間匹配迎合標籤。

修正版回放：**Refuted**。

### av-245　誤寄選票是否構成所稱舞弊風險？

> Potential voter fraud in the 2020 U.S Presidential Election is caused by mail-in ballots being sent to a mans  deceased parents in Mercer County in New Jersey.

舊版辨識出寄給亡者的選票、簽名核驗等措施，並指出誤寄本身不足以證明有人冒名投票。材料還區分具體個案與其他地點的舞弊。

若核心是把誤寄當成已舞弊的證據，可直接質疑其推論。但原句說的是 potential，未發生與沒有可能性是不同命題。此案兼有語意及個案身分不一致。

修正版回放：**Refuted**。

### av-272　保留紙本能否反駁刪除影像？

> The State of Massachusetts committed voter fraud by deleting over one million ballot images during the 2020 Presidential Election.

舊版回答指出紙本選票封存、法規要求保存紀錄。所指控的動作是刪除電子選票影像。

紙本仍在可以和電子影像遭刪除並存。要直接反駁，需對應影像保存、刪除日誌或同一批檔案的查核。這份封包下保留證據不足有理由。

修正版回放：**Not Enough Evidence**。

### av-295　何時要求對手公布名單？

> Trump campaign asked Joe Biden to release a list of potential Supreme Court picks only after Ginsburg’s passing

舊版指出 9 月 9 日是川普公布自己的名單，9 月 18 日是金斯伯格逝世。資料沒有交代陣營第一次要求拜登公布名單的日期。

早於逝世的是另一個動作。必須找到在世時已向拜登提出要求的紀錄，日期排序本身不足以反駁。

修正版回放：**Not Enough Evidence**。

### av-494　誰發起或指揮了監控？

> The Obama-Biden administration secretly launched a surveillance operation on the Trump campaign.

舊版承認 FBI 調查競選顧問，也讀到司法部及國會調查未發現 Obama 發起或介入的證據，最後仍選證據不足。

應分開 FBI 執行調查與行政領導人秘密策動的歸屬主張。有針對性的調查結論可提供反向證據，但其對 Obama 個人及整個政府的涵蓋範圍仍不同。

修正版回放：**Refuted**。

## 修正內容與實驗限制

兩版相同 Terra、medium 推理、模型輸出格式和證據，不提供標準判定或整體查核結論。舊版要求證據不足時保守判；修正版先界定主張中的關鍵人、事、物、時點和歸屬，再比對必要條件是否遭實質否定。特別區分有範圍的負面調查與單純未搜到資料，並保留對象或時點不吻合時的證據不足選項。修正以可重用 CLI 實作，使用者可指定版本。

六個案例只用於設計和診斷。另從 AVeriTeC dev 切分排除上輪已用案例，固定種子抽四類各 20 案；兩版各取得一筆成對判定，共 160 個測試條件。每案給完整人工問答證據，問答內容可能透露結論。這是隔離判定步驟的診斷，不衡量實際檢索或自然盛行率下的表現。研究以 AVeriTeC 標籤評分，沒有獨立裁決爭議個案。凍結檔、逐案原始判定和呼叫收據收錄於附件。

## 新案例中改對與改錯的例子

- av-346 · Not Enough Evidence → Supported · 標準 Supported · US state of Georgia has “almost 100,000 more COVID-19 cases, almost twice as many deaths and almost 600 more nursing home deaths than North Carolina, US.
- av-320 · Not Enough Evidence → Supported · 標準 Supported · The White House blocked a plan to send facemasks to every household in April 2020.
- av-199 · Not Enough Evidence → Supported · 標準 Supported · For a cumulative 29 of Nigeria's 60 years of existence as a nation, Nigeria has been under military rule.
- av-430 · Not Enough Evidence → Supported · 標準 Supported · US President Trump opened a complaint platform to report censorship on Facebook, Twitter and YouTube.
- av-293 · Not Enough Evidence → Supported · 標準 Supported · The recently deceased US Supreme Court Justice Ruth Bader Ginsburg was known for her gruelling fitness regime.
- av-31 · Not Enough Evidence → Supported · 標準 Supported · Amy Coney Barrett was confirmed as US Supreme Court Justice on October 26, 2020
- av-468 · Not Enough Evidence → Supported · 標準 Supported · Even with a voter ID card, you won’t be allowed to vote in Ghana on December 7 if your name is not found in the Register. So, people should take advantage of the exhibition exercise to verify their names.
- av-277 · Not Enough Evidence → Refuted · 標準 Refuted · New York City Mayor Bill de Blasio officially ordered all police and citizens to stop sharing the booking photo of his daughter caught up during rioting
- av-476 · Not Enough Evidence → Refuted · 標準 Refuted · Biden has promised to abolish the production of American oil, coal, shale, and natural gas.
- av-258 · Not Enough Evidence → Refuted · 標準 Refuted · A Supreme Court nominee has never been nominated and installed while a presidential election is already underway.
- av-62 · Not Enough Evidence → Refuted · 標準 Refuted · Scientific American magazine warned that 5G technology is not safe.
- av-466 · Not Enough Evidence → Refuted · 標準 Refuted · Amber Alert Issued For License Plate Q72B381
- av-30 · Not Enough Evidence → Refuted · 標準 Refuted · Paul Pogba, who plays for Manchester United and the French national team, retired from international football in response to French President Macron’s comments on Islamist terrorism.
- av-455 · Not Enough Evidence → Refuted · 標準 Refuted · US Cable news channel Fox News is unavailable in Canada due to media legislation.
- av-237 · Not Enough Evidence → Refuted · 標準 Not Enough Evidence · The alleged concerns of the United States over Cuba's cooperation, in this case about the ‘More Doctors’ program, are neither legitimate nor pertinent to be discussed at PAHO [Pan American Health Organization].

## 結論

在新案例上，修正版每 80 案淨增加 13 案正確。配對比較達到 0.05 顯著門檻。六個診斷案例有 3/6 案轉為資料集標籤。判定器以實驗 CLI 上傳。

模型呼叫有出現答案筆數不符；執行器按原提示重試並續跑。四個案例兩組對稱補跑，詳細敏感度見下節。部分格式失敗回應未留存，因此不比較失敗率或總成本。

[六案原始回答](six_cases.md) · [配對表](paired.csv) · [混淆矩陣](confusion.csv) · [判定器 CLI](verdict.py) · [重現步驟](reproduce.md) · [完整封存包](audit.zip)

## 格式補跑與敏感度檢查

四個案例 [10, 60, 199, 389] 出現額外子回答。保留原判定，並在兩個方法都限制 answers 筆數後重新呼叫。主表使用這四案的對稱補跑；其餘 76 案保留原格式。提示與證據未變。下列敏感度對照使用相同 80 案。

- baseline：沿用未限制子回答筆數的有效四類判定 35/80；排除四個補跑案例 35/76。
- revised：沿用未限制子回答筆數的有效四類判定 48/80；排除四個補跑案例 47/76。

可使用 [judge.py](judge.py) 執行修正版 CLI；內建逐題回答筆數驗證。

## 仍待改善的錯誤

證據衝突／選擇性引用類別兩版皆只答對 1/20；被判成反駁從 7/20 增至 13/20。整體誤判為反駁的非反駁案例由 8/60 增至 15/60。因此這輪同時改善明確支持與反駁的辨識，也增加過度反駁的風險。
