# 新聞預期差與股鏡回放

本功能獨立於預設假說生成和前瞻登錄。配對 [股鏡研究分支](https://github.com/ChiShengChen/tw-stock-radar/tree/research/news-gap-v1/docs/news-gap.md)。先在股鏡打開 news-gap.html 選一篇調查，匯出輸入，再用分析師身分於 Desk「新增預測 → 新聞預期差」匯入並重算。舊工作區需由管理員確認 settings.json 中該租戶允許 news.cnyes.com，重啟 Desk 後才生效。

研究服務及 Desk 都提供 `POST /api/hypogen/v1/news-gap`，後者需要分析師 Bearer 憑證。輸入僅含 code、fy、prior、eps、n、source、published、received、as_of、closes。限同年度正值 EPS，至少三人，明確時區。closes 的七筆 day、issuer、taiex 分別為發表前六次收盤、收件日後第一個交易日收盤。股鏡依加權指數日曆配對。直接呼叫 API 時使用者需確認中間無缺日、來源內容與行情正確。API 不讀取網址。傳入結果欄位會被拒絕。

## 假說與反證

以股價除以指數的比值 R 表示相對價格。假設相對本益比不變，五個交易日前的前值乘以 R 的累積變化倍數，得到價格隱含 EPS 代理值。前值取自本篇報導，無法確定它正好是五日前可交易的市場共識。

- 修正 = log(新中位數 / 舊中位數)
- 事前走勢 = log(發布前最後 R / 五個交易日前 R)
- 事件反應 = log(觀察日 R / 發布前最後 R)
- 預期差 = 修正 − 事前走勢 − 事件反應

兩個絕對值（修正與預期差）均達 0.0035 且同號才沿修正方向給假說。其他情況觀望。這是固定的研究門檻，未校準成預期報酬。相對估值變動、同時發生其他事件、調查落後價格都可能推翻解釋。驗證標的是下一開盤至第五日收盤的相對方向。

股鏡可選用 V20 對原文及差距提出競爭解釋。模型輸出不參與回測，當前規則也不聲稱已經找出因果效果。測試用 `python -m unittest discover -s tests -p test_news_gap.py`。

## V2 方向衝突與估值敏感度

研究服務和 Desk 的 `POST /api/hypogen/v2/news-gap` 沿用 V1 輸入，Desk 同樣檢查分析師角色及來源網域。baseline 完整保留 V1。新欄位無須事後價格。Desk 顯示查核問題，股鏡 --v20 將它帶入研究請求。

- agreement 比較 EPS 修正與事件相對價格反應，1 同向、−1 反向、0 有一項無方向。
- event_gap 移除前五日相對走勢。stable_sign 指兩種差距方向一致且非零，不保證超過門檻。
- relative_pe_change = exp(−gap) − 1，表示假設整個差距由相對估值變化解釋，所需要的變動比例。這是價格和 EPS 的恆等式，無法識別變動原因。
- reaction_direction 僅提供對照。反向時先核對調查日期、其他公告與同業，不會自動翻轉交易方向。

[股鏡分組檢驗](https://github.com/ChiShengChen/tw-stock-radar/blob/research/news-gap-v1/docs/news-gap.md) 沿用同一批資料，未重新選門檻。

## V3　暫判市場反應機制

研究服務及 Desk 皆提供 `POST /api/hypogen/v3/news-gap`，沿用 V1 輸入、Desk 分析師權限和來源限制。V1 和 V2 原端點保留。Desk 在「新增預測 → 新聞預期差」用 V3 重算，顯示暫判、研究方向、反證問題和 V1 對照。股鏡 CLI 的 v3 是新結論，report 仍是 V1。--v20 可另送出研究問題，歷史回測不呼叫模型。

程式只讀截至判斷時點的 EPS 修正 R、前五日相對走勢 P 和事件反應 E。均為對數變化。修正低於 35 bp 時直接保留未判定，否則依序處理。

| 工作假說 | 可觀察條件 | 研究方向 | 下一步查核 |
|---|---|---|---|
| 分析師落後 | P 與 R 同向且已涵蓋修正，事件反應弱於 P | 觀望 | 原始估值發布時間 |
| 估值重估 | E 至少 35 bp 且與 R 反向 | 順勢 | 同業相對倍數與其他公告 |
| 反應不足 | E 至少 35 bp，與 R 同向且幅度小至少 35 bp | 順勢 | 後續調查有無撤回修正 |
| 過度反應 | E 與 R 同向且幅度大至少 35 bp | 逆勢 | 遠期指引能否解釋變動 |

其餘未判定。回應含 mechanism、action、direction、reason、check 與完整 V2 diagnostic。判斷是可推翻的規則假說，無法用方向命中率證明機制正確。無交易執行。詳見[股鏡固定規則](https://github.com/ChiShengChen/tw-stock-radar/blob/86d8629ebb83ae4d9d2b1625b36e98b8860c73c6/docs/news-v3-protocol.md)。

## V4　競爭機制評分及直接 Astra 對照

`POST /api/hypogen/v4/news-gap` 在原有 news 物件外加入 volatility、flow、flow_through、peer_pe、peers、peer_through。volatility 為截至事前收盤的 20 日個股減指數日對數報酬樣本標準差。flow 是判斷日前五個交易日三大法人淨買股數除以總成交股數。peer_pe 為其他同業以判斷日收盤及新聞發布前 90 日內最後同年度 EPS 調查計算的本益比中位數，至少兩家。比例用小數。輸入應由股鏡依可得日建構，伺服器無法獨立查核來源。分析師角色及來源限制沿用 V3。

規則見 [news_v4.py](../research_app/news_v4.py)。V3 暫判給兩票。反應超過或等於一倍日波動，過度反應加兩票。法人與價格反向、相對溢價與漲跌方向一致時各加一票。反之依修正方向給反應不足或重估加分。事前同向幅度已達修正時加一票給落後市場。同分或變化不足時觀望。票數是啟發式線索，沒有校準成機率。

[106 筆直接 Astra 對照](https://github.com/ChiShengChen/tw-stock-radar/tree/research/news-mechanisms-v3/research/news_v4)以匿名資料測試。五日扣成本平均直接組 −0.155%，輔助組 −0.768%。輔助沒有顯示穩定優勢。Desk 顯示規則結果，兩組封存模型回答在股鏡，不會因試算另外呼叫 CLI。

## V5　原生判斷與獨立仲裁

研究服務和 Desk 使用 `POST /api/hypogen/v5/news-gap`，輸入含 context（V4）、raw（原生方向 −1、0、1）、history（已結算參照）。Desk 採原有分析師身分及來源檢查，股鏡研究頁可匯出單筆輸入。只比對仲裁結果，不再次呼叫 CLI。傳入的歷史參照須由使用者確認真實性；API 排除重複編號、同公司和未於發布日前結算的紀錄，但不連網認證。權重與條件見[仲裁函式](../research_app/news_v5.py)。

一致、歷史不足、保留、撤銷、新增與翻轉分別為 agree、cold、keep、veto、add、flip。歷史分數是截尾並收縮的相對報酬估計，不能解讀成機率。V5 使用同一份原生回答，未給該模型看 V4 提示。54 筆新樣本中只出現五次撤銷，無實證支持啟用。詳見[評測](https://github.com/ChiShengChen/tw-stock-radar/tree/research/news-mechanisms-v3/research/news_v5)。

## V6 全文與歷史對讀

分析員可將股鏡 `python -m stocklens.news_story` 的本機 JSON 匯入 Desk 新聞頁。程式讀取其中的 request，亦可直接向 `POST /api/hypogen/v6/news` 傳送 request，使用分析員 Bearer 憑證。此步只驗證、整理並回傳遮蔽後的研究材料，不會呼叫外部模型或送單。請把輸入輸出視為私人新聞資料。

- current 包含 key、code、published（含時區）、text。previous 最多三則，只取較早且同公司最近兩則。
- market 由股鏡按交易日曆建立。runup 是事前五日相對指數的對數變化，reaction 截至發布日期後首個交易日收盤。peer_runup、peer_reaction 同理。volatility 是事前二十日相對對數日變化的樣本標準差。均使用小數。可提供正值 eps 與 known。
- API 檢查基本時間順序。行情真實性、前五日以前的共識、年度、報告家數及時效由股鏡檢查，自行提供 market 需另行核對。
- 回傳三種相對估值假設下的獲利變化門檻、前文 ID、候選路徑和材料摘要雜湊。公司映射固定，無法由此確認交易對手。僅在股鏡明確選用 --cli 時才將遮蔽文本送給模型。遮蔽不保證匿名。

[股鏡 V6 方法、逐案回測與限制](https://github.com/ChiShengChen/tw-stock-radar/tree/research/news-semantic-v6/research/news_v6)

## V7 開放問題與跨公司試算

`POST /api/hypogen/v7/open` 接受 question 和 universe。前者可以只有問題或新聞全文，不用填公司代碼。後者是資料服務提供的同期 AnalystRequest 陣列，2 到 60 家，不允許重複公司和混用研究截止日。Desk 沿用分析員權限、來源白名單與請求大小上限。先對整批驗證才運算。資料由股鏡的歷史面板或使用者自己的同口徑來源提供，API 不查網路、不下單。

[股鏡使用方式、原答與回測](https://github.com/ChiShengChen/tw-stock-radar/tree/research/open-news-v7/research/news_v7)。將股鏡 --request-only 的 JSON 匯入 Desk，點「分析問題與預期差」。Desk 展示每家公司的數字與查證條件。自然語言選擇與解釋由股鏡明確指定 --cli 後執行。未啟用模型時，API 對相同財報算出相同的基準試算，問題文字本身不會憑空改變財務參數。

- 既有 analyst_core.analyze 串接 V1 多情境、V2 成本與量價拆解、V3 單季點估、證據查詢與 Desk 檢查。point、v2、previous 的順序為營收百萬元、毛利率百分數、營業利益百萬元、EPS 元。維持原有決策狀態。V1 同營收反例採 V1 自身的費用與稅後假設，不能視為 V3 只改毛利率的等式。
- causal_research.bridge 分解前季至預估季的營利差，research_loop.seeds 建立量、價、成本、組合及費用的可推翻解釋。這是對預估的競爭性詮釋，缺數量與單價時無法分離兩者。
- reasoning_lab.reason 枚舉營收、成本率和費用組合，找反例與下一個資訊需求。hypothesis_generation.discriminator 和 question 給出區分試算的中點及等權分割。沒有把未公告季報當作可回答的問題。
- 額外 challenge 採 R4 compositions，以台幣歷史月營收重建兩年同期倍率，使用 Analyst 點估作中心。先剔除低於已公告合計的路徑，再比較過去末月比例全距內的競爭假說。範圍與個數不代表信賴區間或機率。此項是封卷後新增的獨立稽核，未向這輪 CLI 提供，也沒有更改首選。
- 這裡重用既有研究函式，未套用限定美國申報日期的完整 research_loop.investigate 或以美元公司訓練的選模權重。完整提問、外部取證與確認合約仍需要額外來源。

## V8　由事件推到下季財報

在股鏡的新聞研究頁選 V8，切換情境後匯出。在 Desk 以分析師身分開啟「新增預測」的新聞區，匯入 JSON 並按分析。也可用 `python -m stocklens.news_v8 '新台幣升值 5%，誰會受益？' --request-only` 取得同樣格式。Hypogen Core 和 Desk 都提供 `POST /api/hypogen/v8/event`。試算不送審，不修改前瞻登錄。Desk 維持工作區的 HTTPS 來源限制，既有工作區不會自動變更設定。

**每個假說都要交代** 哪個事件發生、企業在交易或供應鏈中的角色、哪項營運變數受影響、何時入帳、哪一項財報數字會變多少，以及哪個觀察能推翻推論。每個候選的 `thesis` 可直接閱讀。另保留競爭解釋、查證方式、來源、參數、計算過程與可逐期比對的數值。

- 請求包含問題、事件解釋、因子代碼、帶正負號的百分比變動、時間路徑及有來源的公司資料。下一季由截止日計算。2026 年 12 月的目標為 2027Q1，最近已結束的季度為 2026Q3。當季不填實績。
- `actual` 是最近已結束季的財報，`baseline` 是目標季未發生事件的估計，`event` 是同季發生事件的估計。只將後兩者相減得到事件增量。金額以新台幣百萬元計，毛利率以百分比計，其差額用百分點表示。`test.midpoint` 只判斷實際值更靠近哪個情境，無法單獨識別因果。
- 支援存貨遞延、歷史敏感度、揭露的敏感度、部門認列與其他有量化依據的科目。`line` 可自訂科目和單位，提供至少四季歷史、已知的因子變幅與科目變化量、日期及來源，使用近四季中位數和線性反應。測試包含應收帳款。可透過 `when_up` 與 `when_down` 說明同一企業在不同方向下的傳導機制。
- 來源與數值需由資料提供者核實。引擎檢查季度、歷史連續性、已提供的發表日期與重疊數值，無法驗證 URL 內文、財報當時的修訂版或所有資料的首次公開時間。若最近一季未公告，勿以預測值填入歷史。歷史回歸會標示刪除單筆後的方向不穩和區間外推。
- 核心及 Desk 不會連網或執行模型。選用搜尋和完整示例見 [股鏡 V8](https://github.com/ChiShengChen/tw-stock-radar/tree/research/evidence-search-v8/research/news_v8)。預設工作區新增這份示例使用的八個公開來源網域，不會更動既有工作區。僅供研究。

## V9　自主找公司與核對財報

[股鏡 V9](https://github.com/ChiShengChen/tw-stock-radar/tree/research/autonomous-finance-v9/research/news_v9) 從未指定公司的新聞問題搜尋候選，核對代碼、業務、來源與季度。Hypogen Core 與 Desk 共用 `POST /api/hypogen/v9/event`，輸入為股鏡的研究 JSON。Desk 的分析師可在「新增預測」的新聞區匯入。核心只重算數字，不執行搜尋或讀取附帶網址。Desk 新建示範工作區的 `v9_domains` 僅補充 V9 研究來源，舊工作區預設為空，沿用原有網域政策。

- `question`、`factor`、`segment`、`mechanism` 描述事件、變數、受影響業務和途徑。帶方向的變動率 `change` 必須與問題中單一明示的百分比吻合。缺少幅度時仍查證公司和業務，可單列 1% 敏感度。
- `candidates` 最多兩家公司，提供各自的角色、路徑、相反解釋、查證條件和 `books`。每批讀值帶有當次工具實際搜尋到並用於引證的 `observed` 網址。匯入資料屬使用者提供的證據。核心可檢查欄位、日期及引用關係，僅憑 JSON 無法判斷網址內容真偽。
- 使用目標季去年同期作無事件基準。合併收入、營業成本、細項都要通過不同網站的核對，允許的相對差距依序為 0.2%、0.4% 和 2%。估計範圍採可用資料的外包區間，若來源互相矛盾則不給點估計。網站以網域近似分組，重刊同一份原始文件可能過關。
- 僅有母公司個體細項絕對金額時，可推算該細項，禁止把個體占比套到合併分母。上下層營收占比可以相乘，數值只提供界限時保留區間。模型其他文字不參與算術。
- `conditional` 表示可對照數值，`interval` 表示只有上下界，`needs_evidence` 保留待查原因。各卡的 `transmission` 分別列出零、四分之一、一半、四分之三與完整傳導。金額單位為新台幣百萬元。各情境的差額均與同季無事件基準比較。沒有估計市場共識、預測勝率或股價報酬。

前瞻登錄與 V8 介面保持不變。用 `python -m unittest discover -s tests -p 'test_news*.py'` 重跑新聞研究測試。

## V10　把事件增量與市場原有分歧拆開

核心與內嵌 Desk 共用 `POST /api/hypogen/v10/outlook`。從[股鏡研究頁與實驗](https://github.com/ChiShengChen/tw-stock-radar/tree/research/autonomous-outlook-v10/research/news_v10)匯出輸入，或將該目錄 open-1.json 的 request 物件直接送進 API。Desk 採分析師權限，既有工作區可在 settings.json 設定 v10_domains 的租戶名單。新建 pilot 自帶案例網域，權限不擴及其他路由。核心只處理輸入，查網與撰稿均由股鏡選擇性執行。

- 金額單位為新台幣百萬元。目標為截至日後的下一曆季，使用至少連續 24 個已結束月份。資料供應者必須確認實際可得時間。前端以億元顯示。
- 無事件基準使用去年同季對應季節性。取最近三個月與六個月對數年增率中位數的平均作動能，再以歷史同提前期的季年增率估持續係數。嶺迴歸把係數往 0.5 縮，範圍 0 至 1。歷史誤差逐期只用該期已結束資料，分母為當次預估。短樣本回看次數見 history_n。
- 未指定幅度時，取同方向至少三個歷史觀測值的中位數。區間只顯示類比最小與最大，不代表信賴區間。直接曝險以收入比重、數量或售價其他條件不變推估。手機案例另比對同期間產量與供應商季營收年增，逐一刪除後斜率有正負翻轉就不報金額，斜率上限採可驗證的業務占比。這是壓力情境，不能辨識因果。
- 若缺間接受惠業務的淨曝險，僅報集團營收淨增 1% 的門檻、可能抵銷的因素與待觀察的訂單或合約。採購省下的費用不可直接算營收。
- expectation 分開報同季外部預估、事前分歧與事件的額外影響。兩者之和才是情境與公開預估之差。若假設外部尚未計價，可另檢視 consensus_plus_news_m。結構差異旗標代表原估與外部差距超過過往典型誤差，或無誤差紀錄。market 則是假設股價營收比不變的相對價格反推，股價亦可能因利率或估值改變。
- 不改動已登錄的前瞻預測、既有策略或委託。驗證指令為 `python -m unittest discover -s tests -p 'test_news*.py'`。

## V11　營收劇本與機率

研究核心及本機 Desk 都接受 `POST /api/hypogen/v11/scenarios`。Desk 限分析師使用，僅重算前端提供的數字，不上傳提示詞或呼叫外部模型。從[股鏡 V11](https://github.com/ChiShengChen/tw-stock-radar/tree/research/probabilistic-news-v11/research/news_v11)匯出任一預測即可重算。

history 按時間從舊到新排列，每季為核心業務營收、其餘營收、當季公告的下一季營收指引中點。所有數字用最近一期總營收正規化為 100。最少五期。scenarios 每列依序為正整數機率百分點、核心指數、其他指數、主要機制、可反駁的文字假說。可帶一個單點或三個離散情境，機率合計必須等於 100。

兩條業務線各自延續最近四次季變動中位數的一半。用公司指引減掉非核心預估，可得達標所需核心業務水準。再以過去指引偏差中位數的一半調整，作為模型可質疑的參照。係數是事先指定的啟發式選擇。股鏡 CLI 自主產生劇本及權重，核心負責核算期望、超過指引機率與 CRPS。分布是三個加權代表點，沒有替各情境假設連續密度。相同機制的權重在評估多樣性時合併。文字邊界與機制仍需人工核實。

原有前瞻登錄、預設策略和 V10 的證據搜尋均不變。

## V12 — 分業務劇本研究

Core 與 Desk 共用 `POST /api/hypogen/v12/scenarios`。Desk 需 analyst 權限。股鏡匯出的 JSON 可直接匯入 Desk。模型端由股鏡 CLI 產生敘事，API 接收給定的情境，重建候選、查證、校準和營收分布，不會自行呼叫模型。

`filings` 依實際公告日遞增，5 至 80 筆單一公司季報。欄位為 date、sales、dc、cost、opex、profit、net、inventory、receivables、guide，均用同一幣別百萬元。dc 為資料中心收入，guide 是公司下季營收指引中點。成本、費用和營業利益須加總為營收。`scenarios` 各列依總額排序，含整數機率百分點、兩項分業務指數、機制及理由。本季營收為 100。`past` 只接受本次之前各公告日的原始劇本，結果由相鄰兩份季報推算。呼叫者須保存當時版本，API 無法證明提供的歷史劇本為事前產生。

`prepare` 直接調用舊候選生成、財報項目損失、反例辨識、資訊價值及損益模型。歷史情境取代需要特定資料庫的已訓練權重。每次最多選一欄已知資產負債表資料，沒有外部搜尋。歷史指引偏差四分位距跨過 2、5、10 個百分點時增加劇本數，從 2 到 5。這些是研究假設。不得把指引差解讀成市場定價差或把業務方向命中當作因果驗證。
