# Hypogen · 事件驅動交易假說研究系統

## 研究整合與驗證（2027-01-02）

[12 案短卡盲評](research/hypogen2/native_shortcard_20270102/)（#266）對原生 Astra 為 0 勝、7 負、1 平，另 4 案新方法未產出卡片。不能據此主張優於原生。原生長稿查核（#263、#265）、否定數字判讀（#264）、研究補記及實驗（#210、#211、#229、#233）均已納入 main。

本輪補齊短卡實驗的執行識別與重啟檢查。短卡目錄 19 項、指定查核與實驗測試 93 項通過。[原始離線重播](research/evidence_repair/README.md) 已固定封存時的會計用語，通過 18 項測試。286 張草稿的重播紀錄與封存一致，保留原結果及線上用語。

**一家公司接到更多訂單，這一季就會多賺錢嗎？** Hypogen 從公告提出幾種可以用資料區分的解釋，標出各自的證據、財務影響，以及什麼結果會改變判斷。研究員可以沿假說樹追問，或只改一個財務假設，查看損益差了多少。

**[長篇假說：貼上公告，自動查資料、寫稿、存檔](docs/briefs.md)** · 網頁在 `/workbench/briefs`。寫一份只呼叫模型一次，可以開任何公開網站，點來源編號就能核對。寫完會記下以後要看的數字，到期自動查結果，對照當初說得對不對。同一段指示在 12 個新事件的盲測中，全部勝過原本的多步流程。盲測的寫手與評審是 Claude，用 Codex 寫的品質還沒測。

**[原生直接稿盤點與查核修正](research/hypogen2/native_direct_audit/README.md)** · 補上原生呼叫的完成狀態、用量與搜尋對帳紀錄；沒有紀錄就標明未知。原句的數值區間若被整理成單側門檻，或明確單位尺度對不上，保留為待確認。2026-12-28 原生預檢受執行環境唯讀限制，十二案品質盤點尚未完成；封存案例回歸與新原生實驗分開報告。

**[R11 自主實驗設計與來源失準](research/hypogen2/reasoning_r11/README.md)** · 同預算兩次測量，直接 Astra 能判定 27/64 個方向，輔助組 26/64。追加 960 家模擬企業，兩步規劃比逐步貪婪選擇多判定 7.71 個百分點。另有 57 家真實企業結果。

**[R9 隱藏機制與矛盾證據](research/hypogen2/reasoning_r9/README.md)** · 48 題雙胞測試與追加 24 題通路核算，兩組分別同為 41 與 19 題命中。16 家財報盲評中，輔助組提出更多可推翻的檢驗，15 家有效預測的平均誤差較大。

**[R8 跨來源查證與主動提問](research/hypogen2/reasoning_r8/README.md)** · 85 家公司回放，32 家獨立盲評。輔助組的跨來源判讀多 4 分，第二季營收成長預測的平均絕對誤差多 0.69 個百分點。維持研究選項。

**[R10 從實驗找主因與推翻假說](research/hypogen2/reasoning_r10/README.md)** · 40 家模擬企業，直接 Astra 主因命中 36 家，輔助組 40 家。程式提示已足以判斷主因。部署獲利方向分別命中 35 家和 34 家。另做移除提示與模型失配測試。

**[六家公司、61 個公司季的原文查核回放](research/hypogen2/evidence_replay/README.md)** · 嚴格按取得日，三組誤差相同。按公告日讀取指引區間後，單季 EPS 平均絕對誤差從 0.9474 元降到 0.7020 元。約 91% 的降幅來自已附文件，補查效果對個別案例敏感。

**[公告原文查核與自動補查](docs/analyst-evidence.md)** · 在 Desk 核對公司、期間和數值，查看每次補查如何改變單季 EPS。支援離線證據包與可重播試算。

**[Core 1.3 與 Desk V16–V18](research/hypogen2/desk_v18/README.md)** · 同一批 200 筆，V16 直接估價命中 49.5%，V17 分開估 EPS 與本益比命中 52%，與 V15 持平。V18 另測公告後五日相對表現，已知時刻僅 7 筆。三項保留研究用途。

**[Core 1.5 與 Desk V22](research/hypogen2/desk_v22/README.md)** · 預測十二個月相對上市股及同業中位數的報酬。490 筆同業回放的平均絕對誤差比零超額低 0.006 個百分點，尚無穩定改善。另列 EPS 成長與股鏡 V26 的排序對照。

**[Core 1.4 與 Desk V19–V21](research/hypogen2/desk_v21/README.md)** · 原有方向的 200 筆，V20 命中 123 筆，只用市場資料命中 121 筆。全部 540 筆的 V20 命中率與全猜跌相同。V21 顯示逐月排除後的穩定性和不判斷原因。維持研究用途。

**[Core 1.2 與 Desk V13–V15](research/hypogen2/desk_v15/README.md)** · V13 比 V12 的兩次上限少查 190 次，限查一次的 EPS 平均誤差仍最低。V14 追蹤跨公司訂單、供應與轉單情境。V15 在 540 筆中有 200 筆判定方向，獲利門檻命中 71.5%，股價方向命中 52%。[本機操作](research_app/desk/README.md)

**[Core 1.1 與 Desk V10–V12 回放](research/hypogen2/desk_v12/README.md)** · V10 在 540 筆價格中有 143 筆給方向，整體誤差 48.56%，持平 48.54%。V11 拆解獲利假說。V12 在 396 筆已結案件中限查一次的單季 EPS 誤差為 0.4922 元，限查兩次為 0.4972 元。新結果只供研究。

**[Hypogen Core v1.5 共用財報 API](docs/analyst-core-v1.md)** · Desk 與股鏡共用財務假說、單季 EPS 和逐步查證。可從 Desk 草稿匯出試算資料，在股鏡核對相同假設。

**[分析師研究台 V9 · 四季 EPS 與十二個月估值](research/hypogen2/desk_v9/README.md)** · [本機啟動與合成範例](research_app/desk/README.md)。321 家、915 個起點，補查後 738 筆四季 EPS 可比。540 筆同案價格比較，以 V4 首季搭配歷史倍數的誤差為 72.39%，V9 為 57.40%，股價持平為 48.54%。五個起始季均未勝過持平。保留為情境試算，正式單季預測及前瞻登錄不變。

**[分析師研究台 V8 · 本機啟動](research_app/desk/README.md)** · [V5／V6 季報查核與 EPS](research/hypogen2/desk_v56/README.md) · [V7 盈虧轉折](research/hypogen2/desk_v7/README.md) · [V8 證據選查](research/hypogen2/desk_v8/README.md)。V8 在 396 筆已結歷史案件的 EPS 平均絕對誤差由 0.5036 降至 0.4924 元，改善只來自 D 組，誤報增加 2 次。研究試算不改正式預測或前瞻登錄。

**[分析師研究台 V4 · 財報核對](research/hypogen2/analyst_v4/README.md)** · [匯入 CSV 與雙人覆核](research_app/desk/README.md)。修正正隆五季損益，補查歸母淨利和加權平均股數。可比較 EPS 由 46 增至 89／180 案。兩月條件下，原 46 案誤差由 0.642 增至 0.661 元，獨立篩查命中修正為 7／25。V3 舊結果僅供比對。

**[分析師研究台 V3 · 更正前的歷史結果](research/hypogen2/analyst_v3/README.md)** · 分開試算、送審、核准和對帳，保留來源、量價反例及每一步的 EPS 變化。[啟動與復原手冊](research_app/desk/README.md)。新增 30 家 180 個歷史公司季，兩個月資料下只有 46 案可比 EPS，誤差從 0.661 降到 0.642 元。獨立篩查在 25 次翻轉中抓到 8 次，另有 7 次誤報，仍需人工覆核。

**[分析師 V2 · 量價與獲利轉折](research/hypogen2/analyst_v2/README.md)** · 在相同的營收與股數下推估下一季毛利率、EPS，提出量價首選及反例。新增 57 個歷史公司季，查兩個月營收後，毛利率平均絕對誤差從 V1 的 11.41 降到 4.74 個百分點，EPS 從 1.464 降到 0.991 元。8 次盈虧翻轉抓到 3 次，另有 3 次誤報。工作台可切換資料量、比較公司與拆解漏判。

**[分析師數字假說](research/hypogen2/analyst_numbers/README.md)** · 從季初法說和歷史損益生成四季 EPS 與十二個月情境估值。四家公司回放中，加查兩筆月營收讓營收誤差從 12.32% 降至 1.32%，但僅一家 EPS 變準。工作台可拆解量價、找出轉盈門檻，再核對原估與實績。

**[營收因素與前瞻驗證](research/hypogen2/forward/README.md)** · 工作台能從表格找出營收的組成，輸入實測後重算替代解釋。42 個歷史月份中總額方向命中 37 次，兩個因素同時猜對 23 次。全部看增則各答對 38 次、30 次。已另外封存七家公司八個前瞻目標，等待公告。

**[台股營收查證](research/hypogen2/tw_earnings/README.md)** · 在工作台讀台積電、聯電、南亞科與聯發科的法說，逐步查月營收、改選假說，再核對次季公告。48 個歷史公司季中固定查第二月的金額誤差較低。另 12 個後續公司季中，按分歧加查 5 筆的誤差為 2.78%，同筆數隨機加查為 3.20%。小樣本仍不足以認定策略穩定勝出。

**[跨季追蹤研報的預估與反證](docs/analyst-coverage.md)** · 每次匯入財報，按公司找到原稿，比較實績，拆解毛利和淨利差異，再用下一季指引更新預估。工作台的 ASML 歷史案例可依序查看原稿、首次修正和下一季實績。只有一季能比較修正前後的誤差。

**[生成分析師研報](docs/analyst-notes.md)** · 打開已存報告，選「分析師研報」，即可把事件、財報或供應鏈研究整理成可查來源的草稿，下載 HTML 或 JSON。ASML 歷史案例示範如何區分營收與訂單走勢，列出公司指引差額、兩季盈利情境及反證問題。預設離線整理，可另選模型撰稿。

**[只剩一式時，先找反例](research/hypogen2/recheck/README.md)** · 三列題取得精確回覆後，系統會自動檢查其他可能解釋。有歧義就重搜並列出一張能區分兩式的試單。另取得一次模擬回覆後，舊錯案 26 案改對 25 案，新錯案 8 案改對 5 案。預覽不扣點，沒有新證據就保留原首選待查。[吊車租單示例](research/hypogen2/recheck/README.md#吊車租單) · [驗收進度](research/hypogen2/recheck/README.md#研究版驗收邊界)

**[組合生成與首選排序](research/hypogen2/composition/README.md)** · 同一欄位可同時決定門檻和請款金額。32 份新合成公告中，固定原問題後的首選命中由 67/128 提高至 77/128。只給欄位與兩張結清單時由 50/128 提高至 69/128。工作台可以展開原版結果、排序依據和對照明細。

**[同額的兩種算法，哪一筆明細能分辨？](research/hypogen2/rival/README.md)** · 早期版本從相容清單挑出另一種解讀，展示兩式算出不同金額的例子。新題前兩式涵蓋從 66/96 增至 75/96，首選仍為 55/96。擴大生成沒有多解一題，保留為選項。[先改問題的實驗](research/hypogen2/anticipate/README.md)在另一批新題退步，未套用到工作台。

**[自主生成結算假說](research/hypogen2/synthesis/README.md)** · 沒有原算式也可以輸入欄位與結清明細，取得兩種可能的算法及可區分它們的例子。在 24 份新合成公告中，保留原重建再補空位，前兩式命中從 36/96 提高到 47/96。簡單補位也達 46/96。

**[一題三列能讓漏掉的算法現形嗎？](research/hypogen2/probe/README.md)** · 16 份新合成公告的 64 個缺解情境中，漏判從 18 案降至 10 案。少問 32 次，多用 32 列明細，差異尚未達顯著。工作台可在「檢查漏掉的條款」下選用，預設仍分步追問。

**[三個假說都被推翻，能找回漏掉的條款嗎？](research/hypogen2/rebuild/README.md)** · 16 份新合成公告、64 個缺解情境中，本機前兩式命中 15 次，舊版 8 次。額外比較自由補提時，40 次已發現的矛盾有 35 次命中。尚有 24 次根本未發現矛盾。[試用加工補貼範例](research/hypogen2/rebuild/README.md#在工作台試一次)

**[清單漏了正解，第一問該怎麼改？](research/hypogen2/stress/README.md)** · 在 52 份合成公告的 208 個缺解情境中，用同樣的 232 次提問與 321 列明細，誤選從 156 次降到 121 次。用剩餘額度另行覆核後仍有 62 次誤選。工作台可以勾選「檢查漏掉的條款」。[試算 19 元的雲端帳單](research/hypogen2/stress/EXAMPLE.md)

**[只剩一種算法，還值得追問嗎？](research/hypogen2/discrimination/README.md)** · 16 份新公告的盲測中，兩步規劃和逐步選題都唯一選對 62/64。刻意移除正解後，事後加入的反例覆核推翻 49 次誤選中的 13 次，仍有 36 次未發現。工作台可接續已查單據設計問題，調整預算、回覆機率與候選權重。[試用兩張工單的例子](research/hypogen2/discrimination/EXAMPLE.md)。

**[先自由補提，再看同額明細](research/hypogen2/hybrid/README.md)** · 24 題新盲測中，原版唯一選對 73/96，兩次自由補提 72/96，混合補提 71/96。工作台保留原版，新增兩種分次補提和查單無法區分時的合約追問。[試用工單範例](research/hypogen2/hybrid/EXAMPLE.md)。

**[只剩一個答案，還漏掉了什麼？](research/hypogen2/discovery/README.md)** · 工作台可用一到兩批合成明細檢查共同假設，逐式找出無法核對的金額。16 題新盲測中，原版補提唯一選對 31/64，引導補提 30/64，各有 5 次誤選。原版維持預設，試案由使用者選擇是否加入。

**[公告沒寫清楚，該查哪張結清單？](research/hypogen2/receipts/README.md)** · 工作台可從公告提出競爭算法、追問條款並依結清金額重排。[試用排練室租金範例](research/hypogen2/receipts/EXAMPLE.md)。十二題合成盲測中，提供四種候選時，收到模擬憑證後首選答對由 2 題增至 9 題，僅 6 題能唯一判定。自行提案時仍會漏掉關鍵算法。固定查詢順序也允許跳過無資訊單據後，與自適應策略同分且同成本。

**[20 題獨立盲測｜日期寫法擋住了哪些算式？](research/hypogen2/compiler_blind/isolated/README.md)** · 二十份原稿均通過雙評，但季別展開為日曆日期導致全數退件。修正後用同批原稿重播，20 份可編譯，12 份符合事前的嚴格單位及算式檢查。其餘 8 份的差異是「時」與「小時」。三種排序條件均為 20/20，加入反例未觀察到增益。另見[工單額度反例與開發試驗](research/hypogen2/compiler_blind/README.md)。

**[從事件提出算式，找出會改變方向的反例](research/hypogen2/compiler/README.md)** · 在「財報轉譯」的 Unified Engine，可由模型提案或手動編譯，核對引句、單位和分母，試算不同條款的損益兩平點。八份手寫提案均可重算，1,860 個算術核對值一致。[逐題結果](research/hypogen2/compiler/results.json)

**[換一條結算條款，方向會反過來嗎？](research/hypogen2/settlement/README.md)** · 在「財報轉譯」的 Unified Engine，可依原文建立查核問題，用兩期明細並列條款算法和簡化算法。支援部分電費、補購、退貨抽成及尾款條款，模型呼叫為零。三批封存事件僅 8/320 題可套用。合成試算有 3 例方向相反、2 例簡化算法漏掉變化。尚未做新題盲評。

**[直接提案無效時，怎麼補提？](research/hypogen2/focus/README.md)** · 另一批 100 題的事前盲評中，直接提案命中 68 題，口徑優先只中 32 題。事後修正季度寫法並保留有效的直接首稿，只補提 18 題，重播命中 76 題，用量增加 17.8%。目前可在「財報轉譯」的 Unified Engine 選用，仍待新題與同預算重試驗證。[逐題評語](research/hypogen2/focus/CASES.md) · [使用與重現](research/hypogen2/focus/METHOD.md)

**[先對原文核算數量，能少提幾次？](research/hypogen2/quantities/README.md)** · 工作台可選擇只用直接首稿，或在補提前核對單價、抽成與期限。120 題事後重播，補提 22 → 11 次，可查提案 107 → 114 份，可見 tokens 減少 8.12%。找回的 11 份首稿中有 7 份通過先前退件複評。另兩批各 100 題分開報告，尚待新題盲評。預設關閉。

**[自適應選題 · 何時值得多提一題？](research/hypogen2/adaptive/README.md)** · 100 題新盲評中，直接提案通過 39 題，自適應通過 42 題，差異未達顯著。事後只重試無效首稿通過 43 題，用量為直接生成的 1.13 倍。在「財報轉譯」的自適應選題面板可選三種策略，也可檢視[按時間驗證的校準紀錄](research/hypogen2/adaptive/CALIBRATION.md)。

**[Hypogen 2.0 Unified Engine · 選題和查證](research/hypogen2/unified/README.md)** · 在「財報轉譯」可選用三路生成、匿名比較及聯合查證。16 題新盲評中，12 題留有合格提案，匿名選中 9 題，直接提案通過 10 題，維持原預設。另以 [54 組合成情境](research/hypogen2/unified/UTILITY.md) 驗算何時查證有價值，並在工作台顯示可靠度或可判定率下降時的決策。

**[Hypogen 2.0 P4 · 從事件找出要查的指標](research/hypogen2/p4/README.md)** · 不提供分項清單，先辨識限制，再選一個能區分原因的量。24 題中 P4 通過 9 題，直接組 4 題。要求條件改變後兩題都通過，只有 2 對比 1 對，維持選用。[逐案對照](research/hypogen2/p4/CASES.md) · [舊排序的保證與候選池上限](research/hypogen2/p4/RANKING.md)

**[Hypogen 2.0 P3 · 用一項指標區分兩個解釋](research/hypogen2/p3/README.md)** · 在「財報轉譯」事前登記兩種原因、共同指標與數值門檻，缺資料或碰到界線就保留未決。26 題中 21 題有值能判讀，但只用了 8 組通用解釋。另以 372 家公司回放，按歷史取得率加權沒有增加命中，維持原排序。

**[Hypogen 2.0 P2 · 跨事件記憶三組盲測](research/hypogen2/p2/README.md)** · 每案只查一項。18 個虛構製造業情境中，完整記憶相對只看公司關係，首輪多命中 1 案，重做少 2 案。8 家航空公司的封存財報另列。缺乏穩定增益，記憶維持預設關閉。[逐案選項與評審票](research/hypogen2/p2/CASES.md)

**[Hypogen 2.0 P1 · 跨事件研究記憶](research/hypogen2/MEMORY.md)** · 新增分析可選用同一資料庫的公司關係與歷史查證結果。舊報告可產生待查問題，當期引文仍須重新取得。NVIDIA 與 ASML 的公告回放分別新增 2 題和 1 題，Intel 採購案例漏判。模擬 GPU 案顯示即使 EPS 命中，主因遭反證後仍會改問該環節。預設關閉。[離線結果](research/hypogen2/memory_results.json)

**[Hypogen 2.0 · 原題如何改變下一項查證](research/hypogen2/README.md)** · 在「財報轉譯」選擇原題，先看要查什麼，再用已登記的資料比較查證順序。查證紀錄會分開顯示結案時和後續的機制判斷。20 家公司的配對測試中，改問合併毛利率或營業費用後有 8 家改變試算。30 題盲評有 27 題一致偏好原題查法，但 30 題都能直接沿用原有查法，尚未證明動態選題的額外效益。[逐案結果](research/hypogen2/results.json)

**[評測總報告｜V20 盲評與 Token Efficiency V1–V3](docs/hypogen-evaluation.md)** · 比較研究問題、供應鏈路徑、輸入成本與引用定位，附設定與重算方式。

**[V33 · 先想第二個問題，能挑出更有用的第一個問題嗎？](research/industry/forecast/v33/README.md)** · [七組比較圖](research/industry/forecast/v33/comparison.svg) · [13 筆決策差異](research/industry/forecast/v33/changes.md)。112 筆可核對的季度中，V33 相對 V32 的含成本誤差從 0.68009 降到 0.66682 美元／股，區間跨零。98.5% 的淨改善來自同一家公司三次交換查證順序。V30 誤差最低。工作台新增選配的兩步規劃與順序敏感度檢查。

**[V32 · 用過去的實績，能挑出值得多查的財報欄位嗎？](research/industry/forecast/v32/README.md)** · [六組比較圖](research/industry/forecast/v32/comparison.svg) · [90 筆決策差異](research/industry/forecast/v32/changes.md)。345 筆可核對的下一季 EPS 中，V32 相對 V31 多查 91 次，含成本誤差從 0.27005 降到 0.26650 美元／股。95% 區間跨零，移除 MED 後方向反轉。工作台可逐欄查看校準依據，預設維持不變。

**[V31 · 查下一個欄位會改得太多嗎？](research/industry/forecast/v31/README.md)** · [成本與誤差圖](research/industry/forecast/v31/comparison.svg) · [98 筆決策差異](research/industry/forecast/v31/changes.md)。新公司 520 筆試算中，風險控制讓追加查證由 152 次降到 42 次。494 筆可核對的 EPS 平均絕對誤差從 0.36371 降至 0.36191 美元／股，差值區間跨零。不追加、保留免費重估的誤差為 0.36002。工作台可在查證前比較風險扣減與重估選擇，預設不變。

**[V30 · 去年同期的異常是季節性嗎？](research/industry/forecast/v30/README.md)** · [誤差比較圖](research/industry/forecast/v30/comparison.svg) · [13 筆改估與查證問題](research/industry/forecast/v30/changes.md) · [追加查證對照](research/industry/forecast/v30/acquisition.json)。兩批新公司有 906 筆可核對。V28、V29、V30 的下一季 EPS 平均絕對誤差分別為每股 0.56808、0.56763、0.56800 美元。V30 對前兩版的差值區間都跨零。工作台可選擇比較歷年同財季、拆解淨利率變化並核對特殊損益，原預設不變。

**[V29 · 異常獲利會延續嗎？](research/industry/forecast/v29/README.md)** · [分步比較圖](research/industry/forecast/v29/comparison.svg) · [逐筆差異](research/industry/forecast/v29/changed.json)。主測試 754 筆歷史預測中，V28 固定修正將每股盈餘平均絕對誤差從 0.6107 降至 0.5430 美元。V29 依後續申報保留部分異常後為 0.5454 美元，轉移測試則略有改善。兩組差異都受單一公司影響。新版可查看保留依據與下一季查證問題，預設不變。

**[V28 · 去年同期基準與追加查證](research/industry/forecast/v28/README.md)** · [誤差與成本圖](research/industry/forecast/v28/comparison.svg) · [逐批結果](research/industry/forecast/v28/summary.json) · [不追加對照](research/industry/forecast/v28/controls.json)。2026 主批次的科目支持版未觸發。只按歷史淨利率修正，2025 年 365 筆可比預測的 EPS 平均絕對誤差降低 15.61%，2023 年則上升 2.70%。工作台可查看原估、修正幅度和不追加查證時的 EPS，預設不變。

**[V27.9 · 停手、重估或查新欄位](research/industry/forecast/v27/think/README.md)** · [成本與誤差](research/industry/forecast/v27/think/comparison.svg) · [原始申報查核](research/industry/forecast/v27/think/audit.json)。三組共 150 家可核對。相較 V27.8，兩組新公司分別少查 4 和 17 次，EPS 平均絕對誤差降低 0.17% 和 15.66%。補充組少查 23 次，誤差上升 2.63%。三組的成本調整差值區間都含零，工作台保留原預設。

**[V27.8 · 何時值得再查一個欄位？](research/industry/forecast/v27/stopping/README.md)** · [成本與誤差圖](research/industry/forecast/v27/stopping/stopping.svg) · [主批次](research/industry/forecast/v27/stopping/fresh/results.json) · [跨季](research/industry/forecast/v27/stopping/temporal/results.json)。每次查證後可重排公司與問題，預期改善未過門檻就停。143 家新公司有 141 家可核對。相較 V27.7 固定依預期改善分配，兩批分別少查 12、17 個欄位，EPS 平均絕對誤差下降 6.79%、2.02%。跨季區間仍含零，維持原預設。

**[V27.7 · 哪些公司值得再查一項？](research/industry/forecast/v27/budget/README.md)** · [預算曲線](research/industry/forecast/v27/budget/budgets.svg) · [新公司](research/industry/forecast/v27/budget/fresh/results.json) · [跨期](research/industry/forecast/v27/budget/temporal/results.json)。86 家新公司中 83 家可核對。相同 129 次查證下，純預期改善的 EPS 平均絕對誤差為 0.7374 美元，預留三分之一名額給高風險公司為 0.7412。工作台可按批次分配名額，原單家公司流程不變。

**[V27.5–27.6 · 查完資料後，EPS 該改多少？](research/industry/forecast/v27/holdout/README.md)** · [設定與採信方式](research/industry/forecast/v27/updates/README.md) · [封存預測](research/industry/forecast/v27/holdout/locked.json) · [逐案誤差來源](research/industry/forecast/v27/holdout/bridge.json)。80 家新公司歷史回放，78 家能核對。相同 136 次查證的 EPS 平均絕對誤差，全額 0.9021、歷史採信 0.8860、固定一半 0.8842 美元。主比較的 95% 區間跨零，保留原預設。因果假說可逐筆調整證據採信比例。

**[V27 · 哪些財報數字值得再查？](research/industry/forecast/v27/README.md)** · [同欄位對照](research/industry/forecast/v27/results.json) · [保守追加查證](research/industry/forecast/v27/followup.json) · [配對敏感度](research/industry/forecast/v27/stability.json)。94 案歷史回放中，V27 主策略 EPS 平均絕對誤差 0.5704 美元，V24 為 0.5806。兩版只查營收時分別為 0.5426 和 0.5467，尚未確認穩定優勢。工作台可檢視模型權重、異常訊號和每步核對，預設策略不變。

**[V26 · 用歷史資料估計中間假說](research/industry/forecast/v26/README.md)** · [97 案回放](research/industry/forecast/v26/results.json) · [1,193 次配對敏感度檢查](research/industry/forecast/v26/diagnostic.json)。工作台可分別匯入直接觀測與 SEC 季報，查看前提成立筆數、條件機率、損益增量和單筆配對的影響。94 案 EPS 平均絕對誤差為 0.6967 美元，V24 為 0.5806。保留隨選使用，未更動預設提問及預估策略。

**[V25 · 逐步查證 EPS 背後的原因](research/industry/forecast/v25/README.md)** · [六題拆解與兩則模擬](research/industry/forecast/v25/results.json) · [21 家舊預估的每股貢獻](research/industry/forecast/v25/audit.json)。在「財報轉譯」選一則原題，查看各步反證、損益影響與最值得先查的問題。原情境數字命中時，中間機制仍可被推翻。預設隨選使用，原始提問和立場不變。

**[V24 · 費用彈性、同業查證、暫不判方向與估值敏感度](research/industry/forecast/v24/README.md)** · [21 家新公司回放](research/industry/forecast/v24/transfer/results.json) · [V23 費用消融](research/industry/forecast/v23/ablation.json)。V24 的 EPS 平均絕對誤差為 0.8779，固定彈性模型為 0.9402，配對區間跨零。維持選用，未更改自動提問。

**[V23 · 每查一項就重算 EPS](research/industry/forecast/v23/README.md)** · 兩批第二季推第三季的歷史回放各 20 家，V23 平均查 1.30、1.20 項，誤差均高於相同次數固定順序。維持選用，保留開放式研究提問。[2025 逐案結果](research/industry/forecast/v23/2025-Q2/results.json) · [2026 逐案結果](research/industry/forecast/v23/2026-Q2/results.json)

**[V22 · 主動查證與下一季 EPS 試算](research/industry/forecast/v22/README.md)** · [11 張研究題的財務缺口](research/industry/forecast/v22/questions.json) · [20 案回放](research/industry/forecast/v22/results.json) · [跨期 16 案](research/industry/forecast/v22/later/results.json)。保留自由提問，另查驅動數字、損益翻轉與下一季實績。兩期自選科目都未勝過同預算的營收對照。自動試算預設關閉。

**[V21 假說補強與四組盲評](research/adaptive_generation/v21/README.md)** · [逐案原稿與評分](research/adaptive_generation/v21/results.json) · [農機通路試算](research/adaptive_generation/v21/example.json)。選用一次額外呼叫，補前兩題的比較基準、增量損益、翻轉條件、競爭解釋與公開區辨訊號。六案 V20 由 72.80 升至 79.75 分，公開可查性與財報可驗證性略降。預設關閉。

**[V20 · 供應鏈與瓶頸](research/adaptive_generation/v20/README.md)** · [四組十六案盲評](research/adaptive_generation/v20/trial/README.md) · [逐案盲投](research/adaptive_generation/v20/trial/Hypogen_V20_Blind.html?raw=1) · [四案互動試算](research/adaptive_generation/v20/Hypogen_V20.html?raw=1) · [搜尋預算模擬](research/adaptive_generation/v20/budget.json)。修好測試站，可以多交幾件？安全庫存能撐到補貨嗎？四案保留八條待核產業問題。預設不搜尋，公開補查需另行開啟，單次建稿最多一輪。

**[V20 損益選題與十二案盲評](research/industry/selection/README.md)** · [互動比較](research/industry/selection/Hypogen_V20_Selection.html?raw=1)。選用「依損益影響挑選探索題」可在主問題區追查實際轉單與競品替代。修正版盲評的產業洞察從 1.11 升到 1.69／2，公開可查性下降，品質從 6.46 變為 6.38／8。維持原版選法為預設。

**[Tesla 四季共識與 EPS 對帳](research/industry/forecast/consensus/README.md)** · [原始結果](research/industry/forecast/consensus/results.json)。為何毛利超出預期 4.33 億美元，營業利益仍低於預期？用分析師平均值和中位數核對，並從前三季實績反推第四季的獲利門檻。

**[自動財報基準與 EPS 預期差](research/industry/forecast/baselines/README.md)** · [三階段試算](research/industry/forecast/baselines/results.json)。相同的營收指引，毛利率要多少才能達到共識？可用同期財報及具名共識快照自動反推，並檢查指引下緣是否改變結論。沒有可比共識就保留缺口。

**[六則產業假說原文與 EPS 試算](research/industry/forecast/review/README.md)** · 讀自研晶片、伺服器轉單、車用連接器、EUV 延期與農機庫存的研究問題及反證，試算第二供應商要多認列幾件才能達到假設的 EPS 目標。

**[假說與財報預估](research/industry/forecast/README.md)** · [四案原始輸出與試算](research/industry/forecast/examples.json)。開啟工作台的「財報轉譯」，從認列量、淨售價與單位成本推算營收、毛利、營業利益和稀釋 EPS。可單獨移除一條已連結的假說，對照兩套數字，登記查核區間並匯出 Excel。資料不足會列出缺口。

**[產業關係探索](research/industry/README.md)** · [自研晶片十問](research/industry/CHIP.md) · [ASML 具名查核](research/industry/ASML.md)。在 V18 或 V19 勾選「探索產業關係」，可追查共用供應商、同客戶、產品替代、同一筆預算競爭和利潤分配。V19 將未通過反證檢查的路徑保留為線索。

**[V19 · 什麼證據能區分兩種解釋？](research/adaptive_generation/v19/README.md)** · [八案互動比較](research/adaptive_generation/v19/Hypogen_V19.html?raw=1) · [反例試算](research/adaptive_generation/v19/counterexamples/README.md)。八案保留 9 題優先查核與 7 條探索線索。只看嚴格入選題並對缺題計零，V19 總分低於 V18。呈現兩層問題的探索性追試中，V19 為 7.17/8，V18 為 6.48/8，約 84% 的差距來自單一事件。

**[V18 · 貼上事件或財報，自動提出研究問題](research/adaptive_generation/v18/README.md)** · [下載 Costco 與 ASML 互動範例](research/adaptive_generation/v18/Hypogen_V18.html?raw=1) · [四案盲評與原票](research/adaptive_generation/v18/README.md#四案盲評)。V18 在公開可查性上得分較高，但改判能力仍弱。只比較最後提問階段，V18 平均 5.85/8，直接提問 5.90/8。

[系統架構](#架構與研究流程) · [假說選擇](#首選假說怎麼來) · [聯合決策](#聯合假說決策) · [財務試算](#多少批才有利潤) · [公式與品質](#公式用在哪裡) · [ICL 與目標函數](#in-context-learning-與推論階段的目標函數) · [Think / Ask V2](#何時值得多想一步) · [本機執行](#本機執行) · [工作台與 API](#瀏覽器工作台與-api)

**[V12、V16、V17 六案盲評](research/adaptive_generation/v17/benchmark/README.md)** · [逐案互動比較](research/adaptive_generation/v17/benchmark/Hypogen_V17_Benchmark.html?raw=1)。前兩條假說的平均查核價值依序為 4.83、5.11、5.39 分，滿分 8 分。V17 的公開可查性最高，機制區分最低，對 V16 兩勝兩負兩案未決。六案屬開發集，三位評審為同家族模型，V17 使用較多生成批次。

**[V17 · 四立場獨立生成與交叉覆核](research/adaptive_generation/v17/README.md)** · [下載 Costco 互動範例](research/adaptive_generation/v17/Costco_V17.html?raw=1) · [重播報告](research/adaptive_generation/v17/report.md)。四份草稿經覆核保留兩份。後續財報達到多方門檻，排在第一的基準情境未達。這次歷史重播僅供試用，尚待新事件盲評。

**V16 查核成本實驗** · [八案機制預測、兩模型等 token 改寫與重算](research/adaptive_generation/cost/README.md) · [兩頁英文補充稿](research/adaptive_generation/cost/paper/main.pdf)。提醒模型先數查核欄位後，八案選擇與第一季趨勢規則完全一致。工作台維持原設定。

**假說生成版本** · [V12 / V16 切換、四案盲評與原答](research/adaptive_generation/README.md) · 模型模式預設 V12，V16、V17、V18、V19、V20 可在同一個工作台試用。

**Joint Hypothesis Set Optimization** · [動態機率、依賴網路與停止條件](#聯合假說決策) · [ASML 試用與公式](research/joint_sets/README.md)

**Inference-Time Objectives · A0–A6** · [消融結果](#公式真的讓假說變好嗎) · [五頁研究報告](research/in_context_objectives/Hypogen_Objectives.pdf) · [兩輪修訂實例](research/in_context_objectives/WORKBENCH.md)

**When to Think and When to Ask · V2** · [研究總覽](research/think_ask/v2/README.md) · [ICML PDF](research/think_ask/v2/paper/main.pdf) · [Overleaf](research/think_ask/v2/Overleaf.zip)

**When Does Adaptivity Matter?** · [主定理與重現](research/adaptivity_threshold/README.md) · [論文與附錄](research/adaptivity_threshold/paper/main.pdf) · [Overleaf](research/adaptivity_threshold/Overleaf.zip?raw=1)

## 架構與研究流程

![Hypogen 工作台先鎖定證據時點，模型生成假說，程式另算財務，兩者合併成可追問與重算的版本化報告](docs/assets/hypogen-workflow.svg)

[FastAPI 與 Pydantic](research_app/api.py) 驗證輸入。[模型模式](#模型模式) 預設使用 [V12](research_app/scenario_research.py) 在同一次生成中提出主假說、連動和多方、基準、空方、觀望四種立場的劇本。[報告建構程式](research_app/research.py) 把情境文件、假設批量與試算 EPS 排除在主假說的模型輸入之外。重送相同事件與設定會取回既有原稿。

> **工作台與研究實驗**　工作台預設以固定欄位順序展示假說。可另行啟用[重選與修訂](research/in_context_objectives/WORKBENCH.md)，保留原報告。下文的 P1、E4、反事實覆核與 Think / Ask 各自獨立評估，尚未啟用為預設策略。

| 想確認的事 | 報告或回應欄位 | 閱讀方式 |
|---|---|---|
| 當時知道什麼？ | `as_of`、`evidence`、`claims` | 從主張回到文件段落，區分已揭露事實、假設與計算結果。 |
| 為什麼會影響獲利？ | `hypotheses`、`business_linkages`、`stance_cases` | 比較事件相對原計畫改變了哪個營運決策，核對預測與推翻條件。 |
| 哪些假說被選中？ | `hypothesis_shortlist` | 從 `selected_ids` 回查 `candidates`，再看 `excluded` 與 `gaps`。 |
| 還要追查什麼？ | `assessment`、`perspective_questions` | 找出關鍵缺口、公開查核點與供應鏈曝險。V12 至 V17 簡易表單預設提問 3 組，API 省略組數時關閉。V18 至 V20 預設最多 6 題。 |
| 哪一站限制交付？ | `supply_research` | V20 另列待核的供應與替代問題、庫存與交付上限、來源及補查紀錄。 |
| 假設改動值多少錢？ | `model_inputs`、`model_outputs`、`changes` | 比較母版與子版的營業利益、稀釋 EPS 和損益兩平量。 |
| 怎麼交給研究員？ | `markdown`、報告 JSON、[盈利修正稿](docs/revision-memo.md) | 工作台可匯出報告。有盈利計畫與可比版本時，另可產出單頁 HTML 和含公式的 XLSX。 |

### 首選假說怎麼來

模型模式在「新增分析」選擇生成版本，或以 `RESEARCH_HYPOTHESIS_VERSION=v16` 設定伺服器預設值。單次請求可用 `POST /events?generation=v12`、`?generation=v16`、`?generation=v17`、`?generation=v18`、`?generation=v19` 或 `?generation=v20` 覆寫，各版本使用不同快取。V18 至 V20 可用 `POST /events/auto` 直接提交原文、允許的公告網址或文字版 PDF。V17 的假說階段最多呼叫模型五次，分別起草多方、空方、基準與觀望，再交叉覆核。V16 要求比較競爭解釋與損益條件，依聯合效用選取假說。全部合格假說有反證後，可手動重新生成並保留原稿。四案精簡主假說盲評由 V12 勝兩案、V16 勝一案、一案分歧，因此維持 V12 預設。[方法、原票與限制](research/adaptive_generation/README.md)

以下說明 V12 預設選擇規則。

用 [ASML 2024 Q3 封存稿](docs/guidance-table/scenario-draft.json) 重跑目前的 [`build_shortlist`](research_app/hypothesis_shortlist.py)。下圖只重播選卡順序，不重新呼叫模型。

```mermaid
flowchart TD
    A["跨業務連動 1 張"] --> D["核對時點與引用，合併完全重複項"]
    B["主假說 2 張"] --> D
    C["四立場劇本 4 張"] --> D
    D --> E["合格 7 張，排除 0 張"]
    E --> F["依欄位順序展示前 3 張"]
    E --> G["其餘 4 張可展開查閱"]
    F --> H["第 1 張　Intel 專案時程"]
    F --> I["第 2、3 張　ASML 接單與交付"]
```

進入清單的每張卡至少要有一筆非虛構披露，公開時間、取得時間和截止時點須滿足 $t_{\mathrm{pub}}\le t_{\mathrm{obtained}}\le t_0$。無法解析的引文會讓整張卡退出清單。模型先在[跨業務連動內比較優先次序](research_app/business_linkage.py)，程式再按「跨業務連動 → 主假說 → 多立場劇本」取最多三張。**第一張代表展示順位，並未經全體候選的品質評分。**

| 展示順位 | 假說與比較基準 | 觀察到什麼才值得改判？ |
|---|---|---|
| 1 · Intel 連動 | 原有 High-NA EUV 量產導入目標是 2025 年 | 要查 Intel 是否涉及這次擴產遞延，以及改期原因。ASML 未點名客戶，採購單本身無法證明延期。 |
| 2 · ASML 多方 | 2024 Q3 的 EUV 訂單約 14 億歐元 | 若 2025 Q1、Q2 均未超過該基準，推翻「至少一季接單回升」的預測。 |
| 3 · ASML 空方 | 2025 全年淨營收指引上限為 350 億歐元 | 查 2025 Q3 公告。上限下修還需交付遞延的歸因，維持或提高上限則推翻下修預測。 |

接單回升與收入跨年可以同時發生。要知道訂單何時轉成收入，下一問應追查交付和驗收時點。以上是封存稿當時提出的預測，未使用後來的業績判定成敗。

<details>
<summary>本機重播 7 張候選與首選順序</summary>

在專案根目錄執行，無須模型憑證。

```bash
python - <<'PY'
import json
from pathlib import Path
from research_app.hypothesis_shortlist import build_shortlist

report = json.loads(Path("docs/guidance-table/scenario-draft.json").read_text(encoding="utf-8"))
result = build_shortlist(report)
by_id = {card["id"]: card for card in result["candidates"]}
print("合格", len(by_id), "排除", len(result["excluded"]))
for rank, key in enumerate(result["selected_ids"], 1):
    card = by_id[key]
    print(rank, card["source_field"], card["target"], card["prediction"])
PY
```

</details>

### 多少批才有利潤

[虛構停線案例](research_app/fixtures/shutdown.json) 中，乙公司每批售價 $P$ 為 10 萬元，變動成本 $v$ 為 7 萬元，季增固定支出 $K$ 為 1,200 萬元。若本季交付並認列 $Q$ 批，[財務程式](research_app/research.py#L115-L145) 以十進位數計算增量營收、營業利益與損益兩平量。

$$
\Delta R=PQ,\qquad \Delta OP=Q(P-v)-K,\qquad Q^*=\frac{K}{P-v}=400.
$$

| 本季認列量 | 增量營收（新台幣） | 增量營業利益 | 稀釋 EPS 增量 |
|---:|---:|---:|---:|
| 300 批 | 3,000 萬 | −300 萬 | −0.024 元 |
| 400 批 | 4,000 萬 | 0 | 0 元 |
| 401 批 | 4,010 萬 | +3 萬 | +0.00024 元 |
| 600 批 | 6,000 萬 | +600 萬 | +0.048 元 |

這裡假設稅率 20%、虧損可享全額稅盾、稀釋股數 1 億股。**400 批打平，401 批才獲利。** 因此，查完產品認證後，還要核對客戶是否轉單、乙能否在季內交付並認列至少 401 批。虛構資料可供試算，不能作為合格披露進入首選清單。

### 追問與版本怎麼保存

```mermaid
flowchart TD
    A["指定報告與母版"] --> B{"要改變什麼？"}
    B -->|探索另一個解釋| C["沿假說樹提問"]
    C --> D["在同一版本保存新節點"]
    B -->|補資料| E["回答問題並核對新證據"]
    E -->|引用新資料或更新連動| F["另存子版並保留母版"]
    E -->|沒有可用更新| G["回傳回答與缺口"]
    B -->|只改批量| H["沿用定性假說，重算財務"]
    H --> F
```

[建議下一問](research_app/hypothesis_questions.py) 會區分現在可查（`ask`）、等候具體披露（`wait`）與沒有可行查核點（`stop`）。選擇追問或等待時，須列出同一觀察下至少兩種解釋、各自的預期結果與改判方式。[分支與版本程式](research_app/store.py) 保留原稿，僅把有更新的內容存成對應節點或子版。

## 聯合假說決策

當兩種解釋可能同時成立，要保留哪幾張假說，下一筆查核成本值得花在哪裡？工作台新增「聯合決策」頁籤，從報告與已儲存的假說樹分支共同選擇。你可以調整依賴網路、填入查核結果，查看機率和名單如何改變。

```mermaid
flowchart TD
    A["報告卡片與新增樹分支"] --> B["核對來源並選定候選範圍"]
    B --> C["先驗與有向依賴網路"]
    C --> D["計算聯合機率並選擇假說組合"]
    D --> E{"有可負擔且淨值為正的查核嗎？"}
    E -->|有| F["建議下一題與可能結果"]
    F --> G["研究員輸入觀察，扣除成本"]
    G --> H["更新整組後驗機率"]
    H --> D
    E -->|沒有| I["停止，保留當前組合或棄答"]
```

| 功能 | 決策方式 |
|---|---|
| 動態機率更新 | 一次查核可支持、反駁或沒有結論。資料不足只扣成本。每個問題限查一次。 |
| 假說依賴網路 | 以有向無環圖設定勝算倍率。可同時成立的劇本無須加總為 100%。灰虛線只表示引文重疊。 |
| 整組最佳化 | 最多啟用 12 張，精確比較最多 299 種零至三張的組合。權衡正確主張、誤選代價、立場覆蓋、引文重疊與閱讀成本。 |
| 資訊價值與停止 | 可向前規劃一步或兩步。每次查核後重新選題，預算不足或淨增益不為正就停止。 |

**ASML 假設推演**　先查第四季整體訂單是否回升。假設判讀正確率為 80%，整體訂單回升與 EUV 回補正相關，與設備收入跨年負相關。不同答案會改變下一題。

| 回答 | 整體訂單回升 | EUV 採購回補 | 設備收入跨年 | 接下來查什麼 |
|---|---:|---:|---:|---|
| 支持 | 80% | 68% | 32% | Intel 量產時程 |
| 反駁 | 20% | 32% | 68% | 毛利率指引 |
| 資料不足 | 50% | 50% | 50% | EUV 訂單 |

這些數字是設定參數後的條件機率，未用市場資料校準。工作台不會自動判定新公告的真偽。預設先驗互相獨立，只有設定機率依賴後，才會跨卡傳遞觀察。原報告與歷史版本保持不變。

從儲存庫根目錄執行 `python -m research.joint_sets.demo`，即可用暫存資料庫試跑，不消耗模型額度。96 組合成網路中，兩步規劃的期望效用有 14 組高於最佳固定選題、3 組高於逐次單步。無資訊與成本過高的 48 組都選擇停止。這是已知模型下的決策驗算，真實預測效益仍待驗證。

[使用說明、公式與 API](research/joint_sets/README.md) · [ASML 全部回答分支](research/joint_sets/asml.json) · [96 組結果](research/joint_sets/cases.csv) · [最佳化程式](research_app/joint.py)

**[V14 · 假說之間的連線可以錯多少？](research/joint_sets/robust/README.md)** 在 1,000 張四節點模擬網路中，原版相對獨立模型的平均優勢在逐邊錯誤率 25.41% 時消失。簡單收縮延至 32.32%，穩健策略為 24.74%，未通過事前主檢驗。另以 14 家公司、42 份財報回放，原版平均淨效用最高。這些結果尚未測量 LLM 生成連線的可靠度。

<details>
<summary>查看連線錯誤率與平均淨效用曲線</summary>

![依賴連線正負翻轉時，三種策略相對獨立模型的淨效用](research/joint_sets/robust/crossings.svg)

</details>

**[V15 · 逐邊收縮改善了什麼？](research/joint_sets/v15/study/README.md)** 在 2,000 棵留出模擬樹上，逐邊收縮的平均淨效用為 0.81025，原版為 0.80325，固定混合為 0.80759。相對原版，約 93% 的增益來自省下查核費。19 家公司的 54 份申報與 1,797 張手寫數字影像上，逐邊收縮和原版的最終選擇逐筆相同。工作台維持原設定。

<details>
<summary>查看事前指定的三項比較與外部回放</summary>

![逐邊收縮的模擬增益與外部回放](research/joint_sets/v15/study/results/outcomes.svg)

[事前規約](research/joint_sets/v15/study/PROTOCOL.md) · [免費查核的數學反例](research/joint_sets/v15/study/THEORY.md) · [兩個模型的符號判定](research/joint_sets/v15/study/results/model_results.csv) · [等支出對照](research/joint_sets/v15/study/results/allocation.csv)

</details>

## In-context learning 與推論階段的目標函數

同一份公告交給同一個模型，哪些數學訊號能讓它改寫假說，並在沒見過的情境答得更好？先分清楚模型在生成時看見了什麼。

| 方法 | 模型在這一輪看得到什麼 | 實際影響 |
|---|---|---|
| [V12 生成](research_app/research.py) | 截止日前的證據與任務要求 | 先產生有前提和否證條件的假說。主假說不讀取假設批量與試算 EPS。 |
| [反事實提示](research/counterfactual_compare.py) | 公式、損益兩平的推導要求 | 直接提示模型找出翻轉條件。只給公式屬於指令引導。 |
| 少樣本示範（few-shot ICL） | 已解出的其他輸入與答案 | 讓模型在當次上下文中參考「資料 → 規則」示例。 |
| [Nr4](research/economic_eval_revise_v4.py) 與外部回饋 | 上一稿、查不到來源的數字或被違反的約束 | 程式給出可修正的問題，下一次呼叫才可能改變答案。 |
| [固定清單](research_app/hypothesis_shortlist.py)、P1、E4、偏好損失 | 除非另行回傳，模型看不到評分 | 分別用於展示、候選選擇或離線評估，不能據此推論模型已學會規則。 |

在[先前 12 案盲評](docs/experiments/counterfactual-evidence/blind-2026-12-14/README.md)裡，CF 對 Nr4 有 8 案獲兩位評審一致偏好，但原生與 CF 在 96 個合成方向題都答對 96 題。要分辨「更像好答案」和「推論更準確」，需要可獨立評估的測試情境。

```mermaid
flowchart TD
    A["凍結事件、證據與預測目標"] --> B["模型提出可驗證假說"]
    B --> C["外部程式在可見情境計算損失"]
    C --> D{"還有修訂預算？"}
    D -->|有| E["依實驗組回傳分數或反例"]
    E --> B
    D -->|用完| F["依可見損失保留最佳稿"]
    F --> G["獨立評估未見情境"]
```

令 $h_t$ 為第 $t$ 稿，$S$ 為驗證器可用的情境，$F$ 為送回模型的訊號。模型權重 $\theta$ 固定，下一稿依賴當次上下文。

$$
h_{t+1}\sim p_\theta(\cdot\mid x,h_t,F(h_t,S)),\qquad
\hat h=\arg\min_{h\in\{h_1,h_2,h_3\}} L_S(h).
$$

[實驗計畫、公式與驗收條件](research/in_context_objectives/PLAN.md) ｜ [先前 48 張卡片](docs/experiments/counterfactual-evidence/blind-2026-12-14/cards.csv)

### 誤差方向會幫模型找到新運算子嗎？

[V4 實驗與逐題結果](research/objective_feedback/v4/README.md) · [英文補充稿](research/objective_feedback/v4/paper/main.pdf) · [Overleaf](research/objective_feedback/v4/Overleaf.zip?raw=1) · [原始 token 序列](research/objective_feedback/v4/results/responses.zip?raw=1)

36 條新規則中，Qwen2.5-Coder-1.5B 和 Llama-3.2-1B 在正確、反向誤差下各條件合計都只解出同一題。兩模型每次均配置 152 個輸入位置、24 個生成 token。另做的 Codex 盲測在基本題全部命中。追加 12 題後，原始觀測答對 9 題、草稿與總分 11 題、正確逐筆誤差 10 題、反向誤差 9 題。盲測沒有可核對的 token 用量，與主實驗分開報告。

難題有 7 份候選符合全部觀測卻未能完整外推。事後只在有分歧的 3 題各追問一點，能排除這 7 份。和多數決一樣答對 11 題，另辨認出 1 題所有候選都錯。

### 公式真的讓假說變好嗎？

先固定同一份初稿，再讓模型修兩輪。A5 每輪知道前稿在 60 個可見情境錯幾次。A6 還看到最多一個誤報和一個漏報的實際數值。每組都依可見錯誤最少、同分取最早的方式選稿，最後才在另外 61 個情境評分。每個模型的每組共 12 包、48 題、2,928 個未見判斷。統計單位是 12 包。

**增加反例後，兩個模型的未見錯誤率都沒有顯著改善。** 以 A5 減 A6 計算降幅，Astra 主實驗為 −0.10 個百分點（95% 配對區間 −0.27 至 0.00），Terra 重測為 −0.20 個百分點（−0.58 至 0.00）。兩者各有 10 包平手、2 包 A5 較好，雙尾精確檢定均為 $p=0.50$。差值用未四捨五入的錯誤數計算。

| 生成方式 | Astra 未見錯誤率 | Terra 未見錯誤率 |
|---|---:|---:|
| A0 獨立重抽 | 9.36% | 9.46% |
| A1 文字引導與自我修訂 | 9.19% | 9.19% |
| A2 加公式 | 9.36% | 9.43% |
| A3 加兩個示範 | 9.32% | 9.22% |
| A4 加三個試算點 | 9.22% | 9.29% |
| A5 回傳錯誤數 | 9.22% | 9.15% |
| A6 回傳錯誤數與反例 | 9.32% | 9.36% |
| R 等量隨機案例 | 9.26% | 9.29% |

A3 和 A4 分別從 A2 分支。單加公式的 A2 未見錯誤率均高於文字引導的 A1，加入範例的 A3 略低於 A2。這兩項是探索性比較。A4、A5、A6 與 R 共用第一稿。R 與 A6 看到相同數量的額外試算點，抽樣不看自身錯在哪裡。各組都提三稿，使用的 token 數不同。

![兩個模型在各種引導下的可見與未見錯誤率](research/in_context_objectives/results/figures/overview.svg)

**為什麼分數提高，未見表現反而下降？** 這批題目公開了完整公式和均勻分布，可以逐一核對 1,440 條合法規則。A4 至 A6 與 R 共用的初稿，Astra 有 48／48 題、Terra 有 45／48 題達到全域最少錯誤數。設第一稿離全域最優還能少錯 $H$ 格，修訂後在可見點少錯 $G_S$ 格，在未見點少錯 $G_T$ 格。因為兩邊合起來正好是全集，總改善不能超過 $H$。

$$
G_T \le H-G_S.
$$

如果初稿已達全域最優，$H=0$，在可見點每淨減少一個錯誤，就會在未見點至少多錯一個。這是看過結果後追加的分析，成立條件是固定規則集合與互補切分。開放式研究通常不知道全域最優。

![Astra 編號 8 的封包的容量案例，修訂後可見錯誤從五降至四，未見錯誤從九升至十一](research/in_context_objectives/results/figures/example.svg)

### 不給運算子清單，兩個模型能從範例找回規則嗎？

[V3 跨模型實驗與重現方式](research/objective_feedback/v3/README.md) · [8 頁英文稿](research/objective_feedback/v3/paper/main.pdf) · [Overleaf](research/objective_feedback/v3/Overleaf.zip?raw=1) · [1,584 份原始輸出與 token ID](research/objective_feedback/v3/results/responses.zip?raw=1)

Qwen2.5-Coder-0.5B-Instruct 與 SmolLM2-360M-Instruct 各解同一批 72 題，每個三次生成策略固定 624 個輸入位置、72 個輸出 token。逐筆誤差回饋完整命中 **2.78%**，重新生成 **4.86%**。兩個模型合計只曾找回 36 條規則中的 4 條，尚無證據支持對齊回饋有優勢。

額外搜尋允許替換初稿中的一個運算子，命中率升至 11.81%。把搜尋後的候選借給其他題目再重新篩選，平均仍有 11.50%。這項對照指出，搜尋本身能解釋大部分提升。

### 模型看到分數後，能否提出更好的假說？

[Can Mathematical Objectives Guide In-Context Hypothesis Generation without Parameter Updates?](research/objective_feedback/README.md) · [英文論文草稿](research/objective_feedback/paper/main.pdf) · [Overleaf 原始檔](research/objective_feedback/Overleaf.zip) · [逐題核對](research/objective_feedback/results/language_rows.csv)

給定 12 筆觀測，模型要從 12 個變數寫出三項帶正負號的方程式。48 題共用各自的初稿，程式只用題目已提供的數據算回饋。下表直接評改稿，沒有先挑分數最高的一稿。

| 提交給模型的回饋 | 完整找回隱藏方程式 | 比初稿多解出 |
|---|---:|---:|
| 初稿 | 13/48 | — |
| 自行覆核 | 17/48 | 4 |
| 誤差平方和 | 15/48 | 2 |
| 總分與逐項修正方向 $X^\top(y-Xh_0)$ | 23/48 | 10 |
| 總分與打亂順序的修正方向 | 18/48 | 5 |
| 總分與固定統計量 $X^\top y$ | 24/48 | 11 |

梯度組相對總分組多答對 8 題，差 **16.67 個百分點**（12 批配對，95% 區間 6.25 至 27.08，雙尾 $p=0.03125$）。固定統計量也能做到相近的成績，尚不能把改善歸因於依初稿調整回饋。這是獨立的合成方程式試驗，與上方 A0–A6 的財務情境計畫分開。正式工作台維持原設定。

### 相同的三次作答，混合回饋能否勝過重複取樣？

[V2 實驗、理論與重現](research/objective_feedback/v2/README.md) · [八頁英文稿](research/objective_feedback/v2/paper/main.pdf) · [Overleaf](research/objective_feedback/v2/Overleaf.zip?raw=1) · [逐題結果](research/objective_feedback/v2/results/lm_raw.csv)

上一輪事後挑出的最佳組合為 30/48。這次事前固定每組一份初稿、兩份修訂，在 96 道新題中，兩次梯度為 **52.08%**，各用一次為 **62.50%**，兩次固定統計量為 **67.71%**。混合策略沒有同時勝過兩組對照。12 批中只有 5 批能區分三種策略，兩項比較的雙尾符號翻轉檢定皆為 0.0625。

初稿答錯的 54 題中，[16 題只有固定統計量組產生正解、1 題只有梯度組產生正解](research/objective_feedback/v2/results/initial_misses.csv)。三種策略只要有正解就能選中。本次差距出在產生了哪些候選。另以相關量為起點直接做兩輪局部搜尋，無需模型即可答對 83/96，兩輪共檢查最多 114 個鄰居。這個小型字典仍適合直接求解。

### 在工作台實際修訂假說

「概覽」下的「依證據重選與修訂假說」可以只做重選，或讓模型修訂兩輪。程式從全部合格卡片中選最多三張，把分數、缺少的欄位、證據重疊和上一輪結果交給模型。新稿須通過來源和數字檢查。原報告保留，覆核結果可另存 JSON。API 為 `POST /reports/{id}/revisions/{v}/hypothesis-review`，`rounds` 預設 0，指定 1 或 2 才會呼叫模型。

| ASML 2024 Q3 封存稿 | 結構分數 | 修訂帶來的可查核內容 |
|---|---:|---|
| 七張合格卡重新選三張 | 20.00 | 依完整度、標的和引用重疊選出初稿 |
| 第一輪修訂 Intel 連動 | 22.33 | 量產延後是廠房未就緒，還是製程驗證耗時？查裝機條件達成時點。 |
| 第二輪修訂 ASML 主假說 | 25.33 | EUV 訂單增加是客戶補單，還是其他客戶買進更貴的機型？查法說會對訂單來源的說明。 |

這是**結構分數**。增加欄位本身就能加分，未證明財報預測改善。若公告只提供訂單總額，就保留兩個可能的解釋，也無法由此決定當期可認列的營收。

[實驗結果、數學推導與重播](research/in_context_objectives/README.md) · [研究報告 PDF](research/in_context_objectives/Hypogen_Objectives.pdf) · [工作台公式與 API](research/in_context_objectives/WORKBENCH.md) · [ASML 兩輪原稿](research/in_context_objectives/results/asml.json)

## 公式用在哪裡

一個可查證的預測，必須區分「缺資料」和「出現反例」。對條件假說 $C\Rightarrow Y$，反例是 $C\land\neg Y$。若連 $C$ 是否成立都還不知道，這條假說仍待驗證。以下方法各自測試生成、選擇或判讀的一個環節。

```mermaid
flowchart TD
    A["同一事件與可見文件"] --> B["原生模型初稿"]
    B --> C["保留原稿"]
    B --> D["一般反思"]
    B --> E["Nr4 核對九類缺陷"]
    B --> F["CF 核對缺陷並找翻轉條件"]
    C --> G["匿名配對，交換左右再評"]
    D --> G
    E --> G
    F --> G
    G --> H["哪張卡更值得花一小時追查？"]
```

[12 家公司反事實盲評](docs/experiments/counterfactual-evidence/blind-2026-12-14/README.md) 中，每家公司各有一份 Terra 初稿，各種覆核方法共用該稿。兩位模型評審在 8 案都判 CF 勝過 Nr4。這批開發案例未控制篇幅，也沒有用新公告驗證預測。選卡研究使用各自的候選池，與圖中的覆核實驗分開計分。

| 研究問題 | 公式或判準 | 公式如何影響決策 |
|---|---|---|
| [哪個前提值得查？](docs/experiments/counterfactual-evidence/DESIGN.md) | $S_i=\lvert f(x)-f(x_{-i},x_i')\rvert$ | 只改一個前提，比較損益變化，另記是否跨過零。 |
| [P1 如何選出不同機制？](docs/methods/2026-12-07/Hypogen_Methods.md) | $J(S)=\sum_g\max_{h\in S\cap g}(Q_h/12)-0.05\lvert S\rvert$ | 在合格卡中最多選三張。每組機制只計最高分，空組計零，同機制改寫會多付一張的成本。 |
| [E4 如何避免重複依賴？](docs/hypogen-math-workflow.md) | $J(S)=\sum_{i\in S}1/i-0.35P(S)$ | 比較原順位與重疊懲罰。八個正例中，單用重疊命中 3 個，加入譜半徑後命中 2 個。 |
| [評審更願意追哪一題？](docs/experiments/one-hour-selection-closeout/README.md) | $L_{\mathrm{pref}}=(N_{\mathrm{loss}}+0.5N_{\mathrm{tie}})/N$ | 損失越低，評審越偏好該方法。這些選票用來比較方法，沒有用來微調底模。 |

$Q_h$ 是證據邊界、機制、必要前提、可查預測、可否證性與研究用途的總分，每項 0–2 分。P1 的八案平均品質從 **9.54 升至 11.23／12**，交付量也從 24 張降至 18 張。閱讀平均分時要一起看留下多少張卡。

### 一次追問能排除哪些反例

[2024 年 Coca-Cola 歐洲、中東及非洲區案例](docs/experiments/evidence-or-reasoning/METHODS.md) 把價格與產品組合 $P$、匯率 $F$ 遮住。已知銷量貢獻 $V=-1$，三項小計在 ±1 個百分點內，因此 $0\le P+F\le2$。任務是選出**絕對貢獻最大**的一項，並列可任選。

```mermaid
flowchart TD
    A["600 種相容分解"] --> B{"兩種問法擇一"}
    B --> C["價格貢獻是否非負？"]
    B --> D["價格貢獻是否至少為 +1 點？"]
    C -->|是| E["剩 303 種，仍有 3 個反例"]
    D -->|是| F["剩 300 種，沒有反例"]
    E --> G["反例：價格 0、銷量 −1、匯率 +2"]
    F --> H["價格皆最大或並列"]
```

歷史分解為 $(P,V,F)=(17,-1,-16)$。兩問都得到「是」，但第二問排除了所有 $P=0$ 的反例。此時 $-P\le F\le 2-P\le P$ 且 $P\ge\lvert V\rvert$。保證依賴本題的整數範圍 −100 至 100、小計容差與可靠查表回答。

[四家公司、113 筆歷史分解](docs/experiments/evidence-or-reasoning/README.md) 使用同一個判定目標。程式在指定的高斯權重下，依兩種可能回答的最佳預期命中率選門檻，另以所有相容分解檢查是否能保證正確。

| 第二次推論的資訊 | Astra 命中 | 固定公式命中 | 有保證答案的列數 |
|---|---:|---:|---:|
| 改寫問題，沒有新資料 | 62 | 96 | 0 |
| 查未知項正負 | 51 | 91 | 11 |
| 查未知項幅度是否超過已知項 | **90** | 94 | 7 |
| 由程式選擇門檻 | 85 | **106** | **30** |

同一個門檻答案交給兩種判讀方式，歷史命中就差了 21 筆。這個實驗可以分開檢查「問得好不好」和「拿到答案後有沒有用對」。[逐筆選項與反例](docs/experiments/evidence-or-reasoning/decisions.csv)

### 何時值得多想一步

[Think / Ask V1](research/think_ask/README.md) 把選題和取證分開計價。`Think` 付費規劃接下來兩步，`Ask` 付費取得一個可能有誤的答案。單步法與兩步法都可在收到答案後再決定是否追問，最多問兩次。

```mermaid
flowchart TD
    A["現有線索與問題成本"] --> B{"是否值得多規劃一步？"}
    B -->|否| C["單步評估下一問"]
    B -->|是| D["Think：連同第二問規劃第一問"]
    C --> E{"扣除成本後，追問比較好嗎？"}
    D --> E
    E -->|是且仍有預算| F["Ask：取得回答並更新機率"]
    F --> C
    E -->|否或預算用完| G{"最佳命中機率至少 0.60？"}
    G -->|是| H["Stop：選最大項"]
    G -->|否| I["Abstain：保留判斷"]
```

設 $V_0(p)$ 為現在作答與棄答兩者中較高的期望效用。單步選題比較每個問題 $q$ 的淨資訊價值，$p_{q,b}$ 是收到回答 $b$ 後的分布，$c_q$ 為該次查詢成本。

$$
\mathrm{VOI}_{\mathrm{net}}(q)=\sum_b P(b\mid q,p)V_0(p_{q,b})-V_0(p)-c_q.
$$

換句話說，先把每種回答帶來的最佳效用按機率加權，再扣掉現在就能拿到的效用和查詢成本。單步決策只在最高淨資訊價值大於零時追問。

V1 在最佳命中機率低於 0.8 時多規劃一步。[V2](research/think_ask/v2/README.md) 改用 [Extra Trees 回歸](research/think_ask/v2/study.py) 預測更換第一題的期望收益 $\hat g$。當 $\hat g>0.01$ 才啟用額外規劃，無論是否啟用都計入 0.001 的模型成本。兩者都是實驗設定的效用單位。

| 測試與樣本 | 研究策略淨效用 | 對照淨效用 | 相對變化 |
|---|---:|---:|---:|
| [V1 合成案例 5,000 筆](research/think_ask/README.md) | 0.668584 | 單步 VOI 0.679696 | −1.63% |
| [V2 跨維度測試 240 個矩陣](research/think_ask/v2/contrasts.csv) | 0.658413 | 信心模型 0.658047 | +0.0557% |
| [V2 獨立重測 180 個矩陣](research/think_ask/v2/replication_summary.csv) | 0.651235 | 深度 5 決策樹 0.651071 | +0.0252% |
| [V2 校準後另測 180 個新矩陣](research/think_ask/v2/challenge_summary.csv) | 0.654825 | 六種策略查表 0.655455 | −0.0961% |

前兩批 V2 測試比較單一策略。第三批允許對照組根據重測資料，按價格、噪音與相關程度[事先選好各情境的策略](research/think_ask/v2/lookup.csv)。查表法取得額外校準資料且未計查表開銷，結果反轉。表內相對變化衡量扣除成本後的效用，不能解讀成分類準確率或投資報酬率。兩個[外部分類任務](research/think_ask/v2/external.csv) 也未呈現一致優勢。

## 論文與研究索引

**When to Think and When to Ask · V1** · [研究與重現](research/think_ask/README.md) · [ICML 草稿](research/think_ask/paper/main.pdf) · [Overleaf ZIP](research/think_ask/Overleaf.zip) · [文獻對照](research/think_ask/LITERATURE.md)

5,000 個合成案例中，按信心決定是否多算一步，相對單步 Bayesian VOI 的淨效用下降 1.63%。逐一驗算 27 種合計中心後，只有 ±7 的規劃收益足以支付設定成本。另附兩個公開資料集的衍生任務及兩家公司、兩個真實模型的探索性結果。

[Hypogen 數學流程（線上閱讀）](docs/hypogen-math-workflow.md) · [下載 PDF（12 頁）](docs/hypogen-math-workflow.pdf?raw=1)

從新廠出貨是否帶來集團新增營收的例子，追蹤量價拆解、假說篩選與證據更新。最後用四張盲評原票重算偏好 loss，說明為何保留 V12。

[架構與驗證 PDF](docs/architecture.pdf) · [Astra Benchmark 報告 PDF](docs/astra-benchmark-report.pdf) · [初版評分紀錄](docs/astra-pilot-scorecard.json) · [實作計畫](plan.md) · [文獻綜述](docs/literature-review/README.md) · [專案建議](docs/project-recommendations.md) · [研究問題流程與整合提案](docs/research-question-workflow.md)

**研究草稿全文合訂本（32 份原稿，517 頁）**　[下載 PDF](docs/Research_Portfolio_Full.pdf?raw=1) · [閱讀 Markdown](docs/Research_Portfolio_Full.md)

**[Hypogen 研究紀錄總索引（八組實驗）](docs/experiments/study-records-2026-12-06/README.md)**　收錄事前計畫、逐案結果、論文表格、期別修補、重算程式與完整性校驗。

**Hypogen 假說生成與驗證方法（2026-12-07）**　[論文方法 PDF](docs/methods/2026-12-07/Hypogen_Methods.pdf) · [Markdown 全文](docs/methods/2026-12-07/Hypogen_Methods.md) · [含公式的開發流程圖](docs/methods/2026-12-07/Hypogen_Development.svg) · [實驗結果資訊圖](docs/methods/2026-12-07/Hypogen_Figure.svg) · [完整圖文包 ZIP](docs/methods/2026-12-07/Hypogen_Methods_and_Figures.zip?raw=1)

## 多查一條資料，能勝過再想一次嗎？

[跨公司實驗與圖表](docs/experiments/evidence-or-reasoning/README.md) · [決策規則與公告](docs/experiments/evidence-or-reasoning/METHODS.md) · [事前計畫](docs/experiments/evidence-or-reasoning/PLAN.md) · [逐筆結果](docs/experiments/evidence-or-reasoning/decisions.csv) · [分組與追加實測](docs/experiments/evidence-or-reasoning/breakdown.csv)

四家公司、24 份公告、113 列。各方法共用初次判斷，再給一次獨立推論。讓程式選一個門檻並查得真實答案，Astra 比只改寫問題多答對 **23 列**，四家公司等權提升 **18.78 個百分點**。只查未知項是否超過可見項的幅度，Astra 命中 90/113，高於自選門檻的 85/113，但能保證選對的分別只有 7 列與 30 列。

如果可見項本來就領先，查幅度較有利。只有隱藏項領先時，自選門檻表現較好。看完結果後，另用程式依原始線索在兩種問法間選擇，再跑 24 批。Astra 命中 **103/113**，其中可保證選對 23 列。這是同資料的探索性結果。固定高斯權重公式搭配自選門檻命中 **106/113**，仍是重要對照。新增答案由可靠查表取得，實際抽取錯誤和成本尚待驗證。

![Astra 在可見項領先與隱藏項領先時的表現](docs/experiments/evidence-or-reasoning/groups.svg)

## 知道哪些項目可能最大，能選對公告裡的主因嗎？

[完整結果與例題](docs/experiments/llm-driver-audit/README.md) · [文獻查重](docs/experiments/llm-driver-audit/LITERATURE.md) · [48 筆原始資料](benchmarks/corteva_segment_qa.csv) · [逐題反例](docs/experiments/llm-driver-audit/certificates.csv) · [事前規格](docs/experiments/llm-driver-audit/PLAN.md)

用 Corteva 六份年報的分部資料，完成 96 批 gpt-6.2-astra 實際問答。模型答對全部 48 組只改合計的配對題。從有限線索選出公告中絕對貢獻最大的項目時，第一次與三次投票同為 **41/48**，改問為 **44/48**。固定依 P、V、F、M 順序挑選的事後基線也有 41/48。這組小樣本不足以證明改問普遍較好。

只有 **27/48** 筆存在保證正確的選項，模型全數命中。其餘 21 筆各有兩個符合相同線索、正解互斥的分解。用真實公告離線補進三個未知項的符號，能保證回答的列數升至 **33/48**。文獻核對顯示相鄰值分組已有直接前例，理論重點在有號合計的容差如何改變最少問題數。

![Astra 的首選命中與額外資訊能保證的回答範圍](docs/experiments/llm-driver-audit/results.svg)

## 何時值得根據答案換下一題？

[論文與完整證明](research/adaptivity_threshold/paper/main.pdf) · [查詢演算法](research/adaptivity_threshold/policies.py) · [小型問題的精確解](research/adaptivity_threshold/results/optima.csv) · [邊界窮舉](research/adaptivity_threshold/results/boundary.csv) · [重現步驟](research/adaptivity_threshold/README.md)

三項有正負號的貢獻接近抵銷，要找出絕對值最大的項目。每問只能測一個分項的數值或幅度是否達到門檻。若合計的容許誤差小於事前保證的第一、二名幅度差，只需要 2 或 3 問。當誤差達到該差距，固定查詢數變成幅度上界除以差距後向下取整的兩倍。四項以上即使精確抵銷，固定查詢成本仍可隨解析度線性成長。

**固定題組最少 200 問，自適應最少 9 問。** 以三項皆介於 −100 和 100、合計容許 ±1、最大幅度至少領先 1 的情況為例。每題得到一個可靠的是非答案，允許依答案選下一題，可以把最壞查詢數減少 95.5%。這個結論適用於符合條件的實數。若改用整數，並列時答出任一最大項也算正確，最優深度仍是 9。

**第三項可能改變最優問數。** 設 $K=\lfloor B/\gamma\rfloor$，其中 $B$ 是幅度上界，$\gamma$ 是事前保證的領先差距。當合計容許誤差介於一倍差距（含）和兩倍差距（不含）之間，若已知至少一項幅度小於 $\gamma$，即使不知道是哪一項，也恰好需要 $h=\lceil\log_2(3K)\rceil$ 問。拿掉這項保證後，最少需要 $h$ 或 $h+1$ 問。

| 解析度 $K$ | 有小幅度分項的保證 | 一般三項 | 多出的問數 |
|---|---:|---:|---:|
| 20 | 6 | 6 | 0 |
| 21 | 6 | **7** | 1 |
| 42 | 7 | **8** | 1 |
| 83 | 8 | **9** | 1 |
| 85 | 8 | **9** | 1 |
| 100 | 9 | 9 | 0 |
| 341 | 10 | **11** | 1 |

**為什麼 21 層需要第七問？** [獨立驗證器](research/adaptivity_threshold/verify_obstruction.py) 讀入 [10,054 行證明](research/adaptivity_threshold/results/k21.proof)，在 3,786 個可行整數輸入上驗證所有實數門檻都無法保證六問內答對。沿著前兩問與零值一致的答案可保留一個較小的同類問題。因此若 85 層能用 8 問解決，21 層就能用 6 問解決，與證明矛盾。這個推理可反覆套用到無限多個解析度。

**同一個解析度也可能需要不同問數。** 設 $b=B/\gamma$、$\rho=\epsilon/\gamma$，在 $K=10$ 且 $1\le\rho<2$ 時，$b+2\rho<13$ 最少需要 5 問，等於或超過 13 則需要 6 問。固定 $B=10$、$\gamma=1$，把合計容許誤差從 1 提到 1.5，就會跨過這條界線。

**當 $\epsilon=\gamma$ 時，已逐一確定 $K=1$ 到 $156$ 的最優問數。** 其中 21、42、83、84、85 比小幅度保證多一問。放寬到整個 $1\le\rho<2$ 範圍，**83 至 155 層都精確需要 9 問**。更大的解析度可用連續門檻的精確判定程序，尚未得到全域閉式公式。求解逾時的案例保留上下界。

[分類程式](research/adaptivity_threshold/classify.py) · [連續分界與證明](research/adaptivity_threshold/paper/classification.tex) · [各深度適用區間](research/adaptivity_threshold/results/windows.csv) · [文獻與原創性比對](research/adaptivity_threshold/PRIOR_ART.md)

![三項因素在容許誤差達到領先差距時，固定題組從 3 問跳至 200 問，自適應從 3 問變成 9 問。右圖標出已證明最優的區間。](research/adaptivity_threshold/phase.png)

| 均勻遍歷 89,106 個有唯一最大項的整數組合 | 最壞問數 | 平均問數 | 答錯 |
|---|---:|---:|---:|
| 先檢查三項幅度，再搜尋相鄰兩層 | 10 | 6.05 | 0 |
| 遞迴縮小候選範圍 | **9** | 7.87 | 0 |

若每個案例都有硬性問數上限，可選遞迴策略。若關心這批資料上的平均成本，原版先篩選會更省。兩種策略也都通過含並列的 90,901 個組合，這組包含上表的案例。

缺少事前差距保證時，另用 [113 筆財報分解與影像對比資料](research/adaptivity_threshold/results/tasks.csv) 檢查提早停止。財報案例有 14 筆可提早結束，但先查符號的平均成本由直接縮小區間的 14.47 問增至 16.14 問。這裡計算模擬的二元查詢成本，不涉及工作台預設排序或交易報酬。

## 多個因素互相抵銷時，需要多少資訊？

[完整結果](docs/experiments/multi-driver-queries/README.md) · [題數與可靠度證明](docs/experiments/multi-driver-queries/THEORY.md) · [下載互動報告](docs/experiments/multi-driver-queries/report.html?raw=1) · [事前計畫](docs/experiments/multi-driver-queries/PLAN.md) · [逐題界限](docs/experiments/multi-driver-queries/bounds.csv)

三個未知項精確加總為零、可見幅度為零時，問三項的正負就能辨認最大項。若合計容許 ±1 個百分點且每項是 −100 到 100 的整數，要求在所有分解都正確，事先排好每個門檻最少要 **200 題**。改成按回答選下一題，有 **15 題內**就能完成的策略。這些題數假設回答無誤。

另以 48 筆歷史營收分解模擬 10% 獨立誤報。在三項未知的 192 種遮蔽中，將兩種收票方式的錯誤率配對後，同為 **97.99%** 期望命中率，序貫檢定將平均回答數從 95.60 降至 48.84。若同一門檻重問只會得到相同答案，命中率降至 53.39%。本輪未對實際回答者估計錯誤率或獨立性。

![同命中率下的提問成本與相關誤報](docs/experiments/multi-driver-queries/results.svg)

## 第二題的價值來自提前停止，還是換題？

[研究結果與重現](docs/experiments/adaptive-disclosure/README.md) · [下載互動報告](docs/experiments/adaptive-disclosure/report.html?raw=1) · [最少題數證明](docs/experiments/adaptive-disclosure/THEORY.md) · [事前計畫](docs/experiments/adaptive-disclosure/PLAN.md) · [逐案結果](docs/experiments/adaptive-disclosure/cases.csv)

沿用 48 筆歷史營收分解，每題假設 10% 機率答反，每問扣 2 分。事先固定 0 至 2 題的淨分為 **86.31**，允許提早停止為 **86.94**，再允許根據第一答換題為 **86.87**。只追問同一項的版本達 87.03。這批資料支持提前停止，尚未顯示自由換題有穩定優勢。

若回答完全可靠，288 種遮蔽中有 **259 種**可以預選至多兩個門檻保證找出主因。其餘 29 種的兩個未知項合計中心為零，在 ±100 點整數範圍和 ±1 點合計容許值下，預選所有門檻要 88 至 100 題，依回答逐步選擇只需 **7 題**。互動報告可逐步檢查這個構造。

![追問的平均成本與最壞情況保證](docs/experiments/adaptive-disclosure/results.svg)

## 一次追問能找出營收變動主因嗎？（2026-12-14）

[外部重播與反例](docs/experiments/noisy-disclosure/README.md) · [下載逐案互動報告](docs/experiments/noisy-disclosure/report.html?raw=1) · [事前計畫](docs/experiments/noisy-disclosure/PLAN.md) · [最優門檻與證明](docs/experiments/noisy-disclosure/THEORY.md) · [原始資料與來源](benchmarks/noisy_disclosure.csv)

把 DuPont 與 Corteva 的 48 筆地區年度營收分解逐一遮住兩項，輪流向其中一項問一個是非題。在回答有 10% 機率反轉的假設下，固定問法的期望命中率為 **72.52%**，上輪門檻為 **80.89%**，要求每個可行分解都不輸固定問法後達 **83.59%**。唯一主因被遮住時，三者分別為 45.00%、65.43%、71.92%。不加限制、按零誤報選門檻的平均最高，達 87.08%，但在 576 次比較中有 9 次退步。

**高平均分數仍可能來自資訊不足的題目。** 合計容許 ±1 個百分點時，即使回答無誤，288 種遮蔽中只有 38 種能用單項一問保證辨認。其餘 250 種均找到被問項數值相同、正確主因卻互斥的兩種分解。這次測試的是歷史營收歸因，尚未驗證多空預測。

![一次追問的比較與可辨識性](docs/experiments/noisy-disclosure/results.svg)

## 追問價格的方向，還是比較它的影響大小？（2026-12-14）

[外部重測與失敗案例](docs/experiments/magnitude-transfer/README.md) · [下載逐案互動報告](docs/experiments/magnitude-transfer/report.html?raw=1) · [事前比較計畫](docs/experiments/magnitude-transfer/PLAN.md) · [逐列結果](docs/experiments/magnitude-transfer/outcomes.csv) · [價格門檻推導](docs/experiments/magnitude-transfer/BOUND.md)

在 Nestlé 和 LANXESS 的 77 筆營收分解中，各測三種提示。Astra 原生選題命中 **128/231**。保留原來想查的因素，把正負問題換成幅度比較後，命中 **217/231**。固定問價格幅度也有 **211/231**，在無提示時為 72/77，略高於改問的 71/77。

淨增 89 份中有 81 份的主因是已提供數值的銷量、實質內部成長或匯率。業務範圍單獨主導時，命中從 11/15 降到 9/15。超界六筆已[另列補測](docs/experiments/magnitude-transfer/stress/outcomes.csv)。結果支持改善同一期的主因判斷，尚無未來方向預測結論。正式預設維持原樣。

![三種策略及各子群的命中率](docs/experiments/magnitude-transfer/results.svg)

## 新公司重測，錯誤提示下該追問什麼？（2026-12-14）

[研究結果與口徑](docs/experiments/issuer-transfer/README.md) · [下載互動報告](docs/experiments/issuer-transfer/report.html?raw=1) · [一個是非問題的理論上界](docs/experiments/issuer-transfer/BOUND.md) · [六問逐題回放](docs/experiments/issuer-transfer/matrix.csv)

BASF、GM 和 Michelin 共 52 筆歷史資料，三種提示條件。初判採信錯誤意見的 67 份題面中，原生 Astra 救回 20 份，高斯決策 61 份，固定問價格 62 份。**高斯決策相對固定價格規則的優勢沒有重現。** 在無提示原本答對、加提示才改錯的 21 份中，三者分別救回 17、19、19 份。

事後回放保留原生 Astra 選的因素，只把正負問題替換為「絕對貢獻是否至少和已知兩項中較大的那項一樣大？」。全部題面的命中從 87/156 增至 147/156。這項觀察仍需在另一批資料事前指定後驗證。

![新公司錯誤提示重測](docs/experiments/issuer-transfer/results.svg)

## 只追問一次，怎麼選題最有用？（2026-12-14）

[決策效用與控制實驗](docs/experiments/decision-utility/README.md) · [下載 64 筆互動報告](docs/experiments/decision-utility/report.html?raw=1) · [逐案結果](docs/experiments/decision-utility/outcomes.csv) · [按季配對差異](docs/experiments/decision-utility/exploratory_pairs.csv)

每筆財報分別測試無提示、價格主導與組合主導三種情況。在消費品組，均勻先驗決策效用命中 123/168，原生 Astra 為 122/168。Astra 在兩個產業的 192 份題面都選在均勻效用的並列最佳集合內。

高斯先驗組在消費品命中 159/168，事後加入的固定問價格規則為 151/168。兩者無提示時同為 53/56，整體淨差來自錯誤提示。按季度重抽，兩組差距的 95% 區間仍包含零。這輪衡量已公布營收的分項辨識能力。

![一次查證後的營收主因判斷](docs/experiments/decision-utility/results.svg)

## 錯誤意見與一次反證追問（2026-12-14）

[配對結果與限制](docs/experiments/prior-falsification/README.md) · [下載互動報告](docs/experiments/prior-falsification/report.html?raw=1) · [逐案對照](docs/experiments/prior-falsification/paired.csv) · [反證率與命中率的數學反例](docs/experiments/prior-falsification/METHOD.md)

相同財報從價格提示換成組合提示後，Astra 在 43/56 案更換首選，但保留的候選集合不變。58 份跟隨錯誤意見的初判中，反證追問讓排除原首選的數量從 31 提高到 39，最後兩組救回的都是同樣 30 份。

![初判偏移與反證追問](docs/experiments/prior-falsification/results.svg)

## 營收主因與追加揭露（2026-12-14）

[研究結果與推導](docs/experiments/revenue-identification/README.md) · [下載 56 案互動報告](docs/experiments/revenue-identification/report.html?raw=1) · [原始數字及來源](benchmarks/revenue_drivers.csv) · [逐題比較](docs/experiments/revenue-identification/predictions.csv)

P&G 與 Kimberly-Clark 八季分部資料中，已知銷量、匯率與粗略價格時，有 25/56 案可確定唯一主因，另有 1 案可確定並列。Astra 兩種提示在 112 個部分揭露題均滿分。這輪檢查財報揭露後能排除哪些解釋，未證明下一季預測增益。

![營收主因辨識](docs/experiments/revenue-identification/disclosure.svg)

## 跨產業財報與機制辨識（2026-12-14）

[營收、成本與其他負擔的分項驗證](docs/experiments/cross-sector/drivers/README.md) · [八種組合與跨期回放](docs/experiments/cross-sector/drivers/summary.csv)

[研究摘要與原始回答](docs/experiments/cross-sector/README.md) · [完整分數與圖表](docs/experiments/cross-sector/RESULTS.md) · [研究計畫](docs/experiments/cross-sector/PLAN.md) · [航空先導研究](docs/experiments/price-volume-profit/README.md) · [固定波動版](docs/experiments/joint-forecast-transfer/README.md)

16 家公司、四個產業、兩個季度。四個 GPT 模型的營收與營業利益平均誤差，直接生成為上年同期營收的 4.70%，機制提示為 4.82%，簡單等權基準為 4.57%。機制與直接的公司配對差 p = 0.448。利益方向 Brier 有改善，營收方向及金額未同步改善。另以六個同額機制檢驗證據不足時能否保留多個解釋，以及只能追加一項揭露時會查什麼。

## Astra 與 Terra 財報假說盲評（2026-12-14）

[八家公司逐案原文與評分](docs/experiments/statement-identification/astra-sol-luna/README.md) · [32 份生成原稿](docs/experiments/statement-identification/astra-sol-luna/astra_experiment/records/answers.json) · [64 張盲評原票](docs/experiments/statement-identification/astra-sol-luna/astra_experiment/records/votes.json) · [逐次輸入](docs/experiments/statement-identification/astra-sol-luna/prompts.zip?raw=1) · [原始重算包](docs/experiments/statement-identification/astra-sol-luna/Hypogen_Astra_Audit_20261214.zip?raw=1)

加入聯合劇本提示後，Astra 在 Sol 盲評為 3 勝 3 平 2 負，在 Luna 為 5 勝 2 平 1 負。兩種方法都只有 2/8 案猜中合併營收區間，同時命中區間與兩項業務方向均為 0/8。這次沿用同批八家公司，所有方法由 Sol 與 Luna 評分。下方舊補測的 Terra 評審則是 Sol 與 Astra。

## 同一營收結果，兩項業務能否分辨劇本？（2026-12-14）

[方法、結果與限制](docs/experiments/statement-identification/README.md) · [下載逐案互動報告](docs/experiments/statement-identification/Hypogen_Identification.html?raw=1) · [補測選票](docs/experiments/statement-identification/joint/ballots.csv) · [幅度核對](docs/experiments/statement-identification/magnitude.csv) · [完整封存](docs/experiments/statement-identification/audit.zip?raw=1)

換 8 家公司，用 Q1 的業務年增率推導 Q2 各項收入基準。第一輪 Hypogen 讓 32／32 對劇本給出不同的分項預測，但兩位評審沒有共同接受任何一對。考慮兩項業務共同變動後，同批探索補測有 7／32 對共同通過，集中在基準與觀望。兩位評審各給整組 7 勝 1 負。

**給定實際營收立場**，補測首選的分項方向有 7／8 案相符，達到兩項明列幅度者為 3／8。要求事前同時命中合併立場和分項方向只剩 1／8，營收 RPS 為 0.2667，直接回答為 0.2516（越低越好）。目前尚無穩定的預測優勢。

## 多立場、多劇本與財報驗證（2026-12-14）

[實驗結果與 NVIDIA 範例](docs/experiments/statement-scenarios/README.md) · [驗證規則及方程式](docs/experiments/statement-scenarios/PROTOCOL.md) · [逐條假說](docs/experiments/statement-scenarios/paths.csv) · [交換位置的盲評票](docs/experiments/statement-scenarios/ballots.csv) · [完整重算包](docs/experiments/statement-scenarios/audit.zip?raw=1)

研究版讓 Terra 在一次回覆中，同時提出多方、基準、空方與觀望，每個立場最多兩條劇本。**18 案均產出八條，72 對中有 34 對對同一財報指標預測相反，0 對同時通過兩位評審的證據與判別力檢查。** 在同批 6 案補入去年同期資料後，能用財報核對 6 案的會計變化，但兩組營收首選都未命中。這是歷史開發測試，尚未證明預測優勢。正式版預設流程維持原樣。

## 反事實假說生成與查核（2026-12-14）

[研究架構圖與方程式](docs/experiments/counterfactual-evidence/DESIGN.md) · [使用說明與兩個案例](docs/experiments/counterfactual-evidence/README.md) · [逐案測試](docs/experiments/counterfactual-evidence/synthetic/events.csv)

**Nr4 是第四版「審稿後修補」方法。** 第一次由原生模型起草，第二次用同一底模檢查九類缺陷並修補，特別核對數字來源及公開查核條件。12 月 13 日在 48 個新事件上，以 Terra 為底模，Nr4 對原生單次回答的盲評分數為 0.94（sol）與 0.97（Opus），對同樣兩次呼叫的一般反思為 0.65 與 0.93。[確認實驗及限制](docs/experiments/economic-mechanism-generation/CONFIRM-NR4-RESULTS.md)

**新研究方法** 先提出競爭機制，再計算什麼條件會讓損益翻轉。程式依資訊增益、金額敏感度、可得性和查核成本選一個問題，保存選題後才讀取對應證據。資產出售、融資置換及供貨合約共 24 組合成案例，96 個輸入都通過程式回歸測試。正式版維持 #61。

### 模型盲評結果（12 家公司，2026-12-14）

[結果與限制](docs/experiments/counterfactual-evidence/blind-2026-12-14/README.md) · [下載離線報告](docs/experiments/counterfactual-evidence/blind-2026-12-14/Hypogen_Blind_Evaluation.html?raw=1) · [全部選票與解盲對照](docs/experiments/counterfactual-evidence/blind-2026-12-14/pairs.csv) · [原始回覆與重算程式](docs/experiments/counterfactual-evidence/blind-2026-12-14/Hypogen_Blind_Audit.zip?raw=1)

Terra 先生成同一份原稿，三種覆核各再呼叫一次。本次公告測試的 CF 在 Nr4 上增加反事實條件。Sol 與 Astra 各自匿名評審，交換左右後仍選同一張假說卡才算勝出。表內為 CF 的勝／平／負。

| 對照組 | Sol | Astra | 兩位評審均判 CF 勝 |
|---|---:|---:|---:|
| Nr4 缺陷修補 | 9／2／1 | 10／1／1 | 8／12 |
| Ng 一般反思 | 10／1／1 | 11／0／1 | 10／12 |
| N 原生單次 | 12／0／0 | 12／0／0 | 12／12 |

**解讀範圍**　這批歷史公告偏重融資，且 CF 在每案都寫得最長。結果支持這批評審對完整答案的偏好。另以固定文件測試 96 道合成題，N、Ng 和 CF 全對，Nr4 答對 95 題。尚未驗證等篇幅優勢、主動選文件的效果或未來業績預測能力。

## 四底模生成與重選實驗（2026-12-07）

當時的 [#61](https://github.com/ChiShengChen/hypogen-event-research/pull/61) 四底模端到端開發評測尚未證明 Hypogen 能穩定超越同底模原生首選。研究目標是提高可查證的經濟機制與首選假說品質。

![Hypogen 含公式的開發流程](docs/methods/2026-12-07/Hypogen_Development.svg)

### 四底模首選假說比較

24 家公司、96 組同底模配對；左右對調盲評，分歧計平。下表為 #72 共同呼叫上限的端到端主結果，以及 #73 固定候選池匿名重選（同一批事件，非獨立複驗）。

| 底模 | #72 勝／平／負 | #72 配對分數 | #73 重選 勝／平／負 | #73 全輸候選池 |
|---|---:|---:|---:|---:|
| Astra | 3/6/15 | 0.250 | 7/6/11 | 8/24 |
| Terra | 2/0/22 | 0.083 | 4/1/19 | 19/24 |
| Luna | 3/4/17 | 0.208 | 4/6/14 | 11/24 |
| Sol | 5/2/17 | 0.250 | 8/3/13 | 10/24 |

配對分數 =（勝 + 0.5 × 平）/ 案數；0.5 為平衡。#72 四底模均低於原生且 Holm 校正後 p < 0.05。原生／Hypogen 每案 API 等價成本分別為 Astra $0.11054/$0.25392、Terra $0.00741/$0.01961、Luna $0.00118/$0.00390、Sol $0.03362/$0.07973；實際訂閱帳單不等於此估算。#73 在 96 池中發現 31 池有勝卡、17 池最好僅平、48 池全輸；原排序漏掉的 20 池中重選救回 14 池，但四底模重選分數仍低於 0.5。

#74 針對 Terra 的 19 個全輸池固定原機制，從原報告補回查核欄位：16 張修改卡相較原卡 12 勝 4 平，但對同一原生首選仍為 0 勝 0 平 19 負。這支持優先檢查候選生成與經濟比較基準，而非只調排序或格式；尚未證明新的生成策略有效。

### 原首選與匿名重選：生成與選擇的瓶頸

原首選與重選只改變**如何選出最佳假說**，不重新生成假說。目的在區分候選生成品質不足（generation failure）與既有排序未選出較佳候選（selection failure）。

![固定候選池原首選與匿名重選的比較流程](docs/experiments/frozen-top-one-reselection/selection-flow.svg)

設固定候選池為 $\mathcal H=\{h_1,\ldots,h_n\}$：

- 原首選：$h_{\mathrm{original}}=S_{61}(\mathcal H)$，取 #61 既有產品優先序及 shortlist 的第一個候選。
- 匿名重選：$h_{\mathrm{reselect}}=S_{\mathrm{LLM}}(\mathcal H)$，同底模在匿名、打亂順序的候選池中重新選擇，不可改寫候選，也看不到原生答案、原始排序或評審選票。

兩者各自與同一張原生首選進行匿名換位盲評。以下採 #73 同一輪評審結果，避免將 #72 舊票直接視作重選前的配對基準。

![四底模重選前後配對偏好分數](docs/experiments/frozen-top-one-reselection/selection-scores.svg)

| 底模 | 原排序勝／平／負 | 重選勝／平／負 | 原排序分數 | 重選分數 |
|---|---:|---:|---:|---:|
| Astra | 2/4/18 | 7/6/11 | 16.7% | 41.7% |
| Terra | 1/2/21 | 4/1/19 | 8.3% | 18.8% |
| Luna | 3/5/16 | 4/6/14 | 22.9% | 29.2% |
| Sol | 5/3/16 | 8/3/13 | 27.1% | 39.6% |

偏好分數為 $p=(W+0.5T)/N$；50% 表示與原生平衡。四底模的重選分數都增加，但改善經 Holm 多重比較校正後均未達 0.05，且重選分數仍全部低於 50%。

![96 個候選池的勝卡覆蓋分布](docs/experiments/frozen-top-one-reselection/pool-coverage.svg)

| 底模 | 至少一張勝卡 | 最好僅平 | 全部輸 |
|---|---:|---:|---:|
| Astra | 10 | 6 | 8 |
| Terra | 4 | 1 | 19 |
| Luna | 6 | 7 | 11 |
| Sol | 11 | 3 | 10 |
| 合計 | 31 | 17 | 48 |

原排序漏掉 20 個有勝卡的候選池，匿名重選救回其中 14 個。然而 48/96 個池的所有可見候選均輸給同一原生首選；在這些封存候選與既定評審選票下，單靠改排序無法救回。這不是生成能力的理論上限，因為未進 shortlist 的候選、呈現欄位與評審變異也可能影響結果。

**研究方向：** Astra 與 Sol 有可回收的排序空間；Luna 同時有生成與排序瓶頸；Terra 應優先檢查生成、驗證篩選與卡片呈現，尤其是實際影響營收、成本、價格與利潤的經濟比較基準。#74 固定機制還原查核後仍全輸，故下一步優先測試生成階段，而非直接增加排序 loss。這是研究規劃，並非已驗證的升級。96 池來自 24 家公司、四個底模，不能當成 96 個獨立事件；本輪無真人盲評。

[完整 #73 實驗](docs/experiments/frozen-top-one-reselection/README.md) · [原票與理由](docs/experiments/frozen-top-one-reselection/ballots.csv) · [論文表格](docs/experiments/frozen-top-one-reselection/tables.pdf)

### 下一階段：生成經濟機制，而非只優化排序

[**Economic Mechanism–Grounded Hypothesis Generation：實驗規約 v1**](docs/experiments/economic-mechanism-generation/PROTOCOL.md)（開發集已執行，獨立保留集尚待驗證）。固定 #61 的候選選擇器與證據來源，依序比較原生成、明確反事實基準、競爭機制及會計一致性約束。要求每個假說說清「誰／哪個產品或專案 → 相較原計畫的增量 → 營收／成本／價格／利潤 → 公開可否證觀察」，沒有可靠資料時保留未知而非填數字。事先封存新事件、模型預算、匿名盲評與驗收門檻，另外評估被驗證器剔除的候選、成本與延遲。舊 19 案只作診斷，不拿來當獨立測試成功率。

**生成階段研究實作（A0–A3）：** [圖文方法與使用說明](docs/experiments/economic-mechanism-generation/IMPLEMENTATION.md) · [預註冊實驗規約](docs/experiments/economic-mechanism-generation/PROTOCOL.md) · [研究 adapter 程式](research/economic_generation.py)。七個底模已完成 dev72 開發集比較，包括使用相同指令的原生模型對照；詳見 [A0–A3 評估結果](docs/experiments/economic-mechanism-generation/EVALUATION.md)。

圍棋研究提供了另一個可測試的想法。Cerioli 等人用 KataGo 估計局部擾動對棋盤其他區域的影響，再以相依矩陣的譜半徑量化「戰略張力」。[^go-tension] 對 Hypogen，可以逐一改變假說的前提，找出哪些前提會讓營收或利潤預測翻轉，再針對這些前提生成可查證的問題。這個做法能否改善假說生成，仍待實驗驗證。

三個歷史案例已完成文件回查。Alpine 的放款利息收入使三個科目的變動小計由負轉正；Soleno 與 Coca-Cola 則示範哪些資金流向仍無法歸因。[逐案數字、原始公告與可重用的提問方式](docs/experiments/strategic-tension/PILOT.md)

[^go-tension]: Adamo Cerioli, Vito D. P. Servedio, Gabriele Cerioli, Antonio Villani, and Carlo Metta (2026). *AI Teaches Humans to Handle Complexity in the Game of Go*. [arXiv:2610.33323](https://arxiv.org/abs/2610.33323).

### 最新實驗與可重現資料

| 研究 | 報告 | 論文表格／原始封存 |
|---|---|---|
| #72 四底模端到端 | [結果與成本](docs/experiments/top-one-four-backbones/README.md) | [PDF](docs/experiments/top-one-four-backbones/tables.pdf) · [ZIP](docs/experiments/top-one-four-backbones/audit.zip) |
| #73 生成／排序診斷 | [結果](docs/experiments/frozen-top-one-reselection/README.md) | [PDF](docs/experiments/frozen-top-one-reselection/tables.pdf) · [ZIP](docs/experiments/frozen-top-one-reselection/audit.zip) |
| #74 Terra 失敗分析 | [結果](docs/experiments/terra-19-case-audit/README.md) · [逐案筆記](docs/experiments/terra-19-case-audit/case_notes.md) | [ZIP](docs/experiments/terra-19-case-audit/audit.zip) |
| #75 方法論與公式 | [Markdown](docs/methods/2026-12-07/Hypogen_Methods.md) | [PDF](docs/methods/2026-12-07/Hypogen_Methods.pdf) · [完整圖文包](docs/methods/2026-12-07/Hypogen_Methods_and_Figures.zip) |

**下一步（規劃，非已完成）：** 固定 #61 與選擇器，隔離生成階段的比較基準、財務傳導及公開查核條件；用新事件、同底模與固定預算比較首選品質，保存換位盲票、成本、耗時和失敗案例，並在獨立保留集複驗後才考慮升級。上述研究以模型評審為主，尚不能替代獨立人工盲評或實際投資績效。

## 主動產生多立場研究問題

[V20](research/adaptive_generation/v20/README.md) 在工作台或 `POST /events/auto?generation=v20` 直接接收事件。保留 V19 的問題檢查，另找供應關係、瓶頸、替代路線和獲利條件。預設不補查。公開文字可在 Codex 模式指定 `public_domains`。指定後，每則事件都會依序蒐集公司公告、後續資料與供應鏈，共三輪，不再由關鍵字決定是否啟動（[測試結果](research/hypogen2/collection_value/RESULTS.md)）。設定 `RESEARCH_V20_COLLECTION=gap` 可恢復舊規則。同一條件下成功結果可沿用 6 小時，空結果或中途失敗保留 30 分鐘。既有報告追問與 V20 歷史回放不啟動搜尋。

[V19](research/adaptive_generation/v19/README.md) 在相同入口增加競爭解釋檢查。用 `POST /events/auto?generation=v19` 或工作台選 V19 即可。若同一觀察仍符合兩個解釋，會標示缺少的對照資料。有空位時列為探索線索，留給研究員繼續追查。

[V18](research/adaptive_generation/v18/README.md) 在「新增分析」選擇版本後，可直接貼上原文、公告網址或上傳文字版 PDF。系統依經濟機制選題，最多 6 題，可並列也可停止。報告的 `auto_questions` 保留選題理由、反問、損益翻轉條件、試算和淘汰原因。

V12、V16、V17 在工作台新增事件時，可設定「主動提問組數」。模型模式的簡易表單預設 3 組，可選 1–12 組，設為 0 即關閉。使用事件 JSON、API 或 MCP 時，在事件物件加入 `"perspective_count": 5` 即會產生五組，省略則關閉。離線 fixture 模式使用 0。

建立報告時，模型一次針對同一事件設計所有立場。展開總覽中的立場，可看到待驗前提、主問、挑戰該前提的反問、查核來源與期間，以及至少兩種觀察如何改變判斷。整批問題也會寫入 Markdown 與報告 JSON 的 `perspective_questions`。系統會檢查組數、文字重複和引用範圍；語意是否足夠多元仍需研究者判讀。

## 12 家公司公告的五組配對實驗（2026-12-06）

每組在相同的 12 則公告各選一題。經獨立模型覆核，Terra＋V12 加上當日查證提示後有 5/12 案查到足以改變事前營運判斷的證據，原版 Terra＋V12 為 0/12，Astra 一般反思為 6/12。改版對 Astra 的配對差為 −8.3 個百分點（95% bootstrap CI −58.3 至 +41.7）。

[論文表格 PDF](docs/experiments/paired-earnings-12-issuers/Hypogen_Paired_Earnings_Study.pdf) · [LaTeX 表格](docs/experiments/paired-earnings-12-issuers/Hypogen_Paired_Earnings_Study.tex) · [完整 Markdown 筆記](docs/experiments/paired-earnings-12-issuers/Hypogen_Paired_Earnings_Study.md) · [逐案資料與重算程式 ZIP](docs/experiments/paired-earnings-12-issuers/Hypogen_Paired_Earnings_Study_audit.zip?raw=1)

## 一小時企業研究選題實驗（2026-12-05 結案）

哪個問題最值得研究員在公告當天花一小時查證？四案手機盲評中，Hypogen V13 對評審先前選出的 Astra 反思題為 **1 勝 3 負**，V12 在同一輪為 **2 勝 2 負**。新版直接對舊版也是 2 勝 2 負，本輪保留 V12。相同的 V12 與 Astra 題目跨輪重評時，四案中有三案的相對順序改變。這批開發資料不足以證明任一版本穩定領先。

[實驗設計、逐案結果與封存檔](docs/experiments/one-hour-selection-closeout/README.md) · [手機實際題面](docs/experiments/one-hour-selection-closeout/presented-cards.md) · [原票與解盲對照](docs/experiments/one-hour-selection-closeout/unblinded.csv)

## 本機執行

### 數字與引文驗證開關

[本機證據修復與費用拆解](research/evidence_repair/README.md) · 設定 `RESEARCH_EVIDENCE_REPAIR=on` 會啟用 V21、補查原始揭露並重新驗算。預設關閉。固定 286 張草稿重播後，通過數從 62 增至 67。

[驗證器 V21 與 286 張草稿重播](research/verification_v21/README.md) · 設定 `RESEARCH_EVIDENCE_VERIFICATION=v21` 可逐欄追溯引文並驗算數字。預設關閉。凍結同一批覆核決定後，通過數從 0 增至 62，實際預測能力仍待驗證。

### Token efficiency 開關

[12 案品質與成本盲評](research/quality_cost_v1/README.md) · 以 gpt-6.2-astra 比較七種流程。V7 比關閉節省功能少用 5.50% token。六組 Hypogen 都沒有交付最終假說，報告附草稿盲評、數字引文診斷與離線重播。

[端到端評測與失敗案例](research/token_efficiency/e2e/README.md) · ASML 單案本機 Qwen 1.5B 實測，原版、V2、V5、V6、V7 皆未保留假說。允許棄答時 V5 少用 23.17%，強制起草時 V6 少用 20.19%。尚無足夠證據判斷哪一版能兼顧假說品質和用量。

[V7 學習式選證與停止評測](research/token_efficiency/v7/README.md) · `RESEARCH_TOKEN_EFFICIENCY=v7` 以歷史引文定位得失估計補回段落的價值。沿用 V6 額外輸入上限。預估收益不足以抵銷成本時提前停止。這是小樣本實驗，尚未驗證交易假說品質。

[V6 四立場共用證據預算與評測](research/token_efficiency/v6/README.md) · 安裝 [V6 依賴](research/token_efficiency/v6/requirements.txt) 後設定 `RESEARCH_TOKEN_EFFICIENCY=v6`。每案在 V4 起草輸入之外共用 `RESEARCH_TOKEN_EXTRA_BUDGET=128` 個額外 token。設為 0 即沿用 V4。此上限只適用於補回的輸入。

[V5 逐段補回證據與評測](research/token_efficiency/v5/README.md) · `RESEARCH_TOKEN_EFFICIENCY=v5` 在 V4 後評估每段未選證據。若它能補足某立場缺少的經濟機制，且價值足以抵銷輸入成本，就補回該段。這是關鍵詞規則，改寫措辭可能漏選。

[V4 自動選證與評測](research/token_efficiency/v4/README.md) · 設定 `RESEARCH_TOKEN_EFFICIENCY=v4`。依快取折扣與遺漏代價，在完整證據、共用聯集、各立場精選之間切換。預設不假設快取命中，交叉覆核保留全文。

[V3 分立場選證據與成本比較](research/token_efficiency/v3/README.md) · 設定 `RESEARCH_TOKEN_EFFICIENCY=v3`。V17–V20 各立場起草時可讀不同段落，交叉覆核仍取得全部可見揭露。報告的 `competition.stance_evidence` 列出每個立場看到和略過的段落。四案草稿相對 V2 的可見輸入減少 Live 5.39%、Codex 7.30%，同時減少共用前綴。四段以內與缺乏相反訊號時沿用完整證據。

[Token Efficiency V2 實驗與重算](research/token_efficiency/README.md) · `RESEARCH_TOKEN_EFFICIENCY=v2` 啟用共用證據欄位、四立場前綴與建稿用量紀錄。V2 可與任一模型生成版本搭配。四份多段公告的 V20 四立場草稿合計，V2 相較 V1 的可見輸入減少 Live 9.90%、Codex 12.95%。這是離線輸入計數，實際回傳用量請查看原始報告的 `token_receipts`。

| 環境變數值 | 工作台設定回傳 | 行為 |
| --- | --- | --- |
| `off`（預設） | `off` | 原始格式 |
| `on` | `compact-v1` | 壓縮 JSON |
| `v2` | `evidence-v2` | 壓縮 JSON、共用來源欄位、記錄用量 |
| `v3` | `stance-v3` | V2 加上四立場起草時的證據篩選 |
| `v4` | `adaptive-v4` | 自動選證並記錄三種方案的成本 |
| `v5` | `marginal-v5` | V4 加逐段價值評估與補回紀錄 |
| `v6` | `allocation-v6` | 四立場在共同上限內分配額外證據 |
| `v7` | `learned-v7` | 以歷史引文得失排序，預測淨收益非正時停止 |

在啟動 API、MCP 或示範程式的環境設定開關。以下用 V20 搭配 Codex 啟動 V2。

```bash
RESEARCH_MODE=codex RESEARCH_HYPOTHESIS_VERSION=v20 RESEARCH_TOKEN_EFFICIENCY=v2 \
  python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
```

切換後重新啟動服務。查詢 `GET /workbench/config` 的 `token_efficiency`，確認使用的設定。開關獨立於生成版本，套用到 Live 和 Codex 的模型請求，包含 Codex 搜尋。離線 fixture 顯示 off。各模式分別使用獨立的報告與供應鏈查詢快取，首次切換可能需要重新生成。關閉時沿用原快取身分。

[第一版](research_app/token_efficiency.py)移除 JSON 分隔符旁的空白，schema 直接使用 Unicode。字串內的空白、引文、數字、欄位和驗證限制都保留。模型的閱讀格式會改變，答案品質仍需配對盲評。

[離線重算](benchmarks/token_efficiency.py)使用 D01–D15 的公告建立初始情境，計算每版出題一步的 15 案合計。安裝選用的 `tiktoken==0.14.0` 後執行 `python -m benchmarks.token_efficiency`。首次取得 o200k_base 詞表需連網。Live 計入兩則訊息正文，Codex 計入標準輸入。CLI 另交的 schema 檔、平台包裝、其他輪次、搜尋結果、推理與輸出均在統計範圍外。

| 版本 | Live 關 → 開 | 節省 | Codex 關 → 開 | 節省 |
| --- | ---: | ---: | ---: | ---: |
| V18 | 29,610 → 25,595 | 13.56% | 16,620 → 16,055 | 3.40% |
| V19 | 47,550 → 41,450 | 12.83% | 26,205 → 25,640 | 2.16% |
| V20 | 62,798 → 54,887 | 12.60% | 35,003 → 34,292 | 2.03% |

另用 V18 封存的 D04、D06、D10、D12 重播四立場草稿、交叉覆核和出題，每案六次呼叫。24 次可見輸入合計，Live 從 44,910 降至 37,939（−15.52%），Codex 從 23,298 降至 21,763（−6.59%）。重播沿用舊答案建立下一輪輸入，與上表的單步口徑分開計算。


使用 Python 3.11 以上。若專案所在磁碟不支援符號連結，可把虛擬環境建在支援符號連結的位置。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q tests
python -m research_app.demo
```

示範將原稿、情境子版、逐行差異及 SQLite 資料庫寫入 `output/demo/`。預設使用可重現的 `fixture` 模式。停工案以 600 批建稿，追問改成 300 批，單季 EPS 增量從 +0.048 元改為 −0.024 元，損益兩平量為 400 批。可用 `--output` 指定目錄。

`tests/` 包含應用與 benchmark 回歸。`research/operand-faithfulness/` 的獨立研究測試另需各研究目錄的原始公告 PDF，應在備妥來源後單獨執行。

## 在 Codex 對話使用 Hypogen

Hypogen 提供本機 MCP 工具。從 Codex CLI 或 IDE 對話即可建稿、追問、附資料與跑評測。MCP 直接呼叫既有 API 的應用物件，使用和工作台相同的 SQLite 檔案。開啟 MCP 時無需另啟瀏覽器或 Uvicorn。

在專案根目錄啟用已安裝 `requirements.txt` 的 Python 環境，再註冊 MCP 與 Skills。`RESEARCH_DB` 設成工作台實際使用的絕對路徑，即可從對話查到原有的報告。

```bash
codex mcp add hypogen \
  --env "PYTHONPATH=$PWD" \
  --env "RESEARCH_DB=$PWD/output/research.sqlite3" \
  --env RESEARCH_MODE=codex \
  --env RESEARCH_CODEX_MODEL=gpt-6.2-astra \
  -- "$(command -v python)" -m research_app.mcp_server

skill_dir="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$skill_dir"
for skill in "$PWD"/skills/hypogen-*; do
  ln -sT "$skill" "$skill_dir/$(basename "$skill")"
done
```

在 Codex 的 `config.toml` 中，把 `tool_timeout_sec = 600` 放在現有的 `[mcp_servers.hypogen]` 區段，讓完整公告與研究生成有足夠時間。開新對話後可直接說下表的範例，或用 `$hypogen-*` 指定 Skill。`codex mcp list` 可確認工具註冊。

| Skill | 對話範例 |
|---|---|
| [`$hypogen-research`](skills/hypogen-research/SKILL.md) | 「找上次的 ASML 報告，整理多空劇本與題目沒點名的供應鏈機會。」 |
| [`$hypogen-branch`](skills/hypogen-branch/SKILL.md) | 「從剛才的空方假說往下追。把『客戶延後驗收』當成我的假設，參考我附的 PDF。」 |
| [`$hypogen-guidance`](skills/hypogen-guidance/SKILL.md) | 「用這份原始公告核對營收相對封存現估的剩餘差額，列出財季和原文。」 |
| [`$hypogen-earnings`](skills/hypogen-earnings/SKILL.md) | 「把這份 CSV 匯入為截至指定日期的共識，再查看基準情境。」 |
| [`$hypogen-benchmark`](skills/hypogen-benchmark/SKILL.md) | 「用封存回傳重播 Freshworks，對照純 Astra 與新版驗證器。」 |

附件工具從 `output/mcp-inbox/` 收件，可用 `HYPOGEN_INBOX` 指定其他目錄。將使用者指定的檔案放入後，對話用 `attachment_id` 引用。假說分支沿用原報告截止時點。重送同一份建稿或分支時使用原 `request_id`，已完成的請求會回傳原結果。

新的指引核對可讀已定位的引文或完整單份 HTML。跨公告工具目前以封存案例與本機公告快照重播 `extract`、純 Astra 或已封存的 Veto 比較。V9 四案可用 `benchmark_start` 啟動，或提供原 `job_id` 續跑。輸出寫入 `output/mcp-jobs/`，封存重播不會發出新模型呼叫。

## 瀏覽器工作台與 API

先用 `codex login status` 確認本機 Codex CLI 已透過 ChatGPT 登入，再啟動工作台。

```bash
RESEARCH_MODE=codex RESEARCH_CODEX_MODEL=gpt-6.2-astra \
  python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
```

打開 `http://127.0.0.1:8000/`。左側案例與 10 題題庫使用 ASML 2024 Q3 財報、NVIDIA H20 申報及 Intel High-NA EUV 等真實歷史事件，附公司或 SEC 原始來源。採用公告日期的來源標示為歷史回放代理。選題後先確認建稿，再送出預填的追問。使用 Codex 模式時，模型透過本機 CLI 的現有登入執行。

工作台可送件、查證據、追問、切換版本與下載 Markdown。只有提供可重算財務輸入的報告才能重算批量。未設定 Codex 模式時，可預覽真實案例的公開證據。原始報告和版本保存在 SQLite。

在任一報告開啟「假說樹」，從畫布選取立場或假說節點。拖曳空白處平移，滾輪或雙指縮放，拖曳卡片移動節點。窄畫面或全覽比例太小時會先聚焦所選節點。「全覽」縮放到可見分支，「排版」恢復自動排列。卡片位置保存於此瀏覽器。可以展開多立場、輸入自訂立場及要檢驗的假設，或沿目前節點追問。每次生成保存問題、分支、條件及引文，重新載入後仍可繼續。分支深度不限，模型每次使用最近的路徑與自訂立場，並沿用所選版本的點時證據。

開分支時可用「＋ 新增資料泡泡」附上新聞連結、PDF、TXT、CSV、JSON、Markdown 或自己的觀點，每份檔案最多 2 MB。Codex 模式會讀取新聞連結並核對發布日期。上傳資料可自填可得日期，系統保存檔名和擷取文字。自己的觀點及未填日期的上傳資料可用來推演條件。分支與其後代沿用這些泡泡，來源晚於報告截止日時會標成未納入。

模型模式下，選節點後點「建議下一問」。系統先檢查能用現有證據釐清的必要前提，再列出待解問題、引文、公開查核點，以及不同解釋預期看到的結果和如何更新判斷。可立即查證的問題可以帶入追問欄編輯。需要下一期披露時會列出等待的查核點。對話工具也可用 `tree_suggest` 取得建議。[配對先導](docs/hypothesis-followup/README.md)

要一次啟動多個劇本，在假說樹選定起始節點，打開「自動展開多立場與追問」，設定每個劇本的最大追問輪數（0 到 3，預設 1）後按「開始自動研究」。填 0 輪會保留這次展開的劇本。每個通過證據檢查的劇本會獨立出題並送出「可立即查證」的問題。若一輪生成多個合格假說，全部保存在樹上，下一輪沿第一個繼續。遇到等待披露、保留未決或缺少合格假說時，該支停止，其他劇本繼續。請在「逐輪執行紀錄」查看出題理由、引用、預期觀察與停止原因。執行在工作台服務內進行，離開頁面後可回來查看。各輪沿用報告版本的資料截點。

預設追問只用報告已有的資料。勾選「每次追問先搜尋公開資料」並填寫可查的網域，每次出題後會先針對那個問題搜尋一次，再用找到的來源更新假說（需要 Codex CLI 模式）。只採用報告截止時間前發布、網址可核對且在指定網域內的來源，發布日以 UTC 日末計，所以截止當天發布的來源通常不會採用。找不到新資料時該支停止，並列出缺少的查核項目；找不到不當作反證。找到的來源會存在樹上，後續各輪可再引用。每一輪至多多 4 次搜尋呼叫，事件文字和追問會送往搜尋，機密內容請勿開啟。

12 個事件的盲評（Claude 代替 Codex，一輪追問）：追問加搜尋對只追問為 12 比 0；只追問對不追問為 4 比 8，沒有看到好處；追問加搜尋對不追問為 8 比 3，1 案未定，仍可能是運氣。加搜尋後兩位查核員都確認的錯誤有 2 筆，不追問為 0 筆，未達事先訂的建議門檻，因此維持選用、預設關閉。要追問時建議一併開啟搜尋。[結果](research/hypogen2/followup_value/RESULTS.md) · [規約](research/hypogen2/followup_value/PROTOCOL.md)

100 題逐輪 QA、48 則自動追問及 16 則停止判定可在離線覆核頁檢閱。頁面保留每題評分、理由、原始結構化模型輸出及人工備註功能。[下載與評分說明](docs/hypothesis-qa/README.md)

![ASML 假說樹實測畫面，顯示前一則假說、延伸追問、新假說及三種資料泡泡](docs/assets/hypothesis-tree-asml.png)

互動式文件在 `http://127.0.0.1:8000/docs`。預設資料庫是 `output/research.sqlite3`，可用 `RESEARCH_DB` 指向既有 SQLite 檔案。以下命令在另一個終端執行。

```bash
result=$(curl -fsS http://127.0.0.1:8000/events \
  -H 'Content-Type: application/json' \
  --data-binary @research_app/fixtures/shutdown.json)
printf '%s\n' "$result"
report_id=$(printf '%s' "$result" | python -c 'import json,sys; print(json.load(sys.stdin)["report_id"])')
run_id=$(printf '%s' "$result" | python -c 'import json,sys; print(json.load(sys.stdin)["run_id"])')
curl -fsS "http://127.0.0.1:8000/runs/$run_id"
curl -fsS "http://127.0.0.1:8000/reports/$report_id/revisions/1"

curl -fsS "http://127.0.0.1:8000/reports/$report_id/questions" \
  -H 'Content-Type: application/json' \
  -d '{"parent_revision":1,"question":"客戶已認證乙嗎？"}'

curl -fsS "http://127.0.0.1:8000/reports/$report_id/questions" \
  -H 'Content-Type: application/json' \
  -d '{"parent_revision":1,"question":"若只能接到 300 批，乙還受益嗎？","overrides":{"lots":300}}'
```

分支回應包含 `child_revision`、逐項差異與帶符號的 EPS 差額。以該版本號呼叫報告 API 即可取得重算的報告。把範例的 `as_of` 改到 `2025-01-21T09:00:00+08:00` 並重新送件，可取得認證已公開且已收件的快照。第二個範例在 [demand.json](research_app/fixtures/demand.json)。

文件引用採 `文件 ID:段落 ID` 格式。報告僅納入公開及取得時間均不晚於截止時點的文件段落。財務模型使用單一幣別、整數批量及稀釋股數，金額與 EPS 以十進位字串回傳。可用 `research_target` 和 `research_horizon` 指定研究對象與期間，並排除不相符的財務參數。缺少可用財務參數時產生定性研究。重送相同事件內容及 adapter 設定會回傳同一原稿。找不到報告或版本時回傳 HTTP 404，輸入驗證失敗回傳 422，模型生成或引用驗證失敗回傳 502。

## 模型模式

`fixture` 使用本機規則生成可區分的情境與停工案的認證追問。研究其他事件時，可配置支援 JSON object 回應格式的 OpenAI 相容 Chat Completions 服務。先在執行環境設定 `RESEARCH_LLM_API_KEY` 及 `RESEARCH_LLM_MODEL`，視服務設定 `RESEARCH_LLM_BASE_URL`。模型服務會收到事件敘述與時點可見的研究快照，憑證與費用由執行者管理。

```bash
RESEARCH_MODE=live python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
python -m research_app.demo --live --output output/live
```

模型提供結構化假說與引文回答。服務驗證引用是否存在於快照，財務計算由 Python 執行。引文是否實質支持模型解讀，仍屬研究員審核範圍。

### 使用本機 Codex CLI 驗證

電腦上若已有可執行的 `codex`，可用 `codex login status` 確認登入，再使用現有的 ChatGPT 登入執行驗證。

```bash
python -m research_app.demo --codex --output output/codex
```

程式從本機呼叫 Codex CLI，GPT 推論仍透過已登入的服務。命令用虛構停工案驗證多空假說、300 批重算、認證文件可見前後的回答，並用另一個需求下修案驗證定性研究。結果寫入 `output/codex/`，其中 `evidence-check.json` 記錄兩個時點的模型回答與引文。可用 `RESEARCH_CODEX_MODEL` 指定 CLI 支援的模型，或以 `RESEARCH_MODE=codex` 啟動 API，再送入其他事件。

報告審閱時，從摘要的主要變數與下一個查核點出發，沿引文確認原文支持到哪個客戶、產品與期間。多空假說各應提出可歸因於同一事件的機制及可辨識的觀察結果。情境財務表列出交付認列假設與稅盾，並分別顯示最低不虧損量和最低獲利量。以新版報告分支重算批量時，沿用母版的定性假說與證據快照。


## 驗證與 Astra 比較

**FinSearchComp T3 財報查證先導（12 題）**　[逐題報告](docs/experiments/finsearchcomp-v12-pilot/FinSearchComp_V12_Report.md) · [完整實驗包](docs/experiments/finsearchcomp-v12-pilot/FinSearchComp_V12_Audit.zip?raw=1)

依題庫答案，V12 答對 8 題，Astra 答對 7 題。唯一分歧來自 Wells Fargo 財報的修訂口徑；若接受後續年報披露的修訂值，兩組均為 8/12。

[自主迭代規約（2026-12-02 建立）](docs/experiments/autonomous-iteration/README.md)：固定有界工作輪次、強 Astra 對照、假說品質／問題深度共同驗收、未見確認資料及 PR／合併規則。已完成 P3 第一輪真實來源開發先導及 P3-02 新生成比較工具，目前尚未達標；下一步為固定來源資料準備，最新任務與缺口記於 state.json。排程執行狀態以工具回傳與逐輪紀錄為準。

[兩步查證與來源一致更新 P3（2026-12-03）](docs/experiments/verified-check-value/README.md)：新增封存、查證、盲評與重播工具，六案兩輪來源輔助完成率皆為 Hypogen 6/6、直接 Astra 6/6；第一問深度 7.8333/8 對 7.6667/8，差 +0.1667 分。兩臂行動相同，完成率未增加，事前共同門檻失敗；保留六個公式、原始文獻、來源目錄及全部衍生分數。這是固定主張的開發先導，未量新的整體假說品質或等成本優勢。

[新假說生成與兩步查證 P3-02（2026-12-03）](docs/experiments/fresh-generation-check/README.md)：整合初始假說、第一問、狀態更新、共同任務完成率與全過程盲評；補固定分母、來源選案及完整重播。八個公式與原始引用一併保存。本輪只有工程驗證，新增真實案例與實驗工作皆為 0，沒有新的 Astra 比較分數；來源框架的六案與 240 筆篩選紀錄仍待準備。

[原目標完整度檢查 P2b（2026-12-02）](docs/experiments/goal-completeness/README.md)：新增保存報告的目標檢查 CLI 與文字對應驗證。四案相對一般修訂的目標涵蓋增加 0.0694/2、研究可用性持平、可否證性下降 0.1250/2，未通過事前共同門檻。保留兩臂對照、逐案／逐輪結果及可重播紀錄，維持可選用研究功能。

[觀測契約與有界修訂 P2（2026-12-02）](docs/experiments/observation-contract/README.md)：新增保存假說的有界修訂 CLI 與兩階段封存評測。四個診斷案例中，Hypogen 的 F＋U 由原稿 2.125/4 提升至直接修訂 3.625/4；契約修訂為 3.042/4，主比較較直接修訂差 0.583。完整保留負結果、兩臂對照及支持範圍限制，尚未採用為 production 預設。

[目標函數與候選選擇先導（2026-12-02）](docs/experiments/objective-selector/README.md)：在八案封存候選池上比較原順序、品質門檻、品質排序及機制去重排序；包含 P0–P4 計畫、18 個公式、原始文獻、分開評分與驗收的覆核及重播程式。Hypogen 本輪新盲評由 9.54 提升至 11.23/12，交付由 24 減至 18 條；與直接 Astra 的五案配對均分持平，但仍低於同樣套用選擇器的 Astra。這是選擇層的開發案例結果，production 預設維持既有行為。

[假說品質與下一問深度配對比較（2026-12-01）](docs/experiments/hypothesis-quality-depth/README.md)：8 案新推論、兩輪匿名模型覆核；可配對假說均分為 Hypogen 10.90/12、直接 Astra 11.30/12，下一問為 7.86/8 與 7.71/8。附方法規格、逐案數值摘要與重播程式；完整原始資料另行交付研究者，本輪未證明全面品質領先。

財務傳導評測沿著原稿、機械放行和最終輸出追查失分。E1 固定候選池比較選擇方法，E2b 固定證據比較生成契約，E3 比較依必要前提及 VOC 選擇查證後，能否在兩步內正確更新假說。[實驗與重播指令](docs/experiments/hypothesis-improvement/README.md)

Decision audit 開發重播比較既有 Q1 與額外的主張審核提示：兩組均 12/12，查證路徑一致，未見品質增益。指定模型 CLI 在初始化時失敗，結果來自隔離工作階段的品質比較，沒有成本優勢結論。[前後比較與完整紀錄](docs/experiments/decision-audit-paired/README.md)

主要指標 `SupportedPrincipalHit@3` 是分派正例中，前三條至少有一條通過品質檢查並命中主要財務路徑的比例。另記不同的有效機制數、負例錯誤歸因、完成率和實際呼叫用量。問句深度依聚焦、辨別力、查證性和判斷更新各給 0–2 分，合計 0–8。評測保留人工、子代理模擬與合成腳本各自的判定來源。[公式與計分分母](docs/experiments/hypothesis-improvement/README.md#評測公式與分母)

圍棋筆記中的公式集中記在實驗文件。E4 已將集合效用、擾動矩陣、Gram 相似度和譜半徑用於封存候選排序。這批加入 Gram 或譜半徑後都比單用重疊少命中一個正例。[圍棋筆記中的公式與反例](docs/experiments/hypothesis-improvement/README.md#圍棋筆記中的公式與反例) · [E4 排序與重播](docs/experiments/hypothesis-improvement/README.md#e4-公式排序重播)

### 自動搜尋與公開查核點

啟動 API 時設定 `RESEARCH_MODE=codex`。正常建稿時可自動搜尋發行人原始資料、補查發布時點或更正，再搜尋上游供應商、下游客戶、替代供應商與同業。供應鏈公司分析直接出現在第一份報告。每家公司列出產品範圍、來源支持的關係、事件傳導、財務重要性與公開查核點。

報告只納入原生搜尋工具回傳、符合指定網域與截止時點的 URL。公司名稱須出現在所引的可見來源。關係依證據分為已揭露產品關係、待確認的曝險對象和同業對照。找不到可靠公司或量化資料時，該欄列待查。模型整理的文字標為「來源摘要」。

每次建稿都會產出「延伸交易機會」，從供應鏈裡挑選收件時未點名的公司，最多四家。每筆列出財務傳導、公開催化劑、觸發與失效條件，以及交易前待查的資料。模型漏列時，系統以有來源的供應鏈關係補成觀察候選。只有具備已揭露產品關係的公司可以列條件式偏多或偏空，代號須有可見證據。缺乏合格候選時仍列出證據缺口。

報告 JSON 的 `assessment.trade_opportunities` 和 `assessment.trade_opportunities_gap` 保存這一區。追問和情境重算也會帶出對應版本的這兩個欄位。是否執行網路搜尋仍依送件或伺服器設定。

Codex 與模型 API 模式在首稿產生「連動業務假說」，分別列事件起點、受影響業務、必要條件、財務影響、其他解釋與可查核的預測。V12 至 V19 開啟搜尋時，首稿會在既有補查輪次追查相關業務。V20 只針對一個優先問題決定是否補查。追問沿用該版引文，有新的可驗證假說時另存子版。情境重算、盈利重算、共識匯入、指引核對與 Markdown 匯出都帶出對應版本的連動和引文。盈利草稿可使用有量化依據的內部連動，實際試算仍以該版的金額參數和適用口徑為準。工作台從「概觀」、「盈利」或供應鏈頁面即可開啟相應證據。

V11 在同一次生成內先比較公告明示的合約承諾、資源移轉、具名營運安排和通路變化，再依兩端證據、可能的財務規模、必要條件及公開反證排序。每稿最多三條。每條在工作台及 Markdown 顯示「排序理由」，規模未明時列出待查的數量、價格、期間或配置。

### 多立場情境與劇本

Codex CLI 和模型 API 建稿預設使用 V12。首稿在同一次推論內生成多方、基準、空方與觀望四個立場，每個立場最多兩條不同驅動因素或成立條件的劇本。每條列出比較基準、傳導、財務指標與方向、量化依據或待查輸入，以及同口徑的公開預測和推翻條件。條件不足的立場列待查事項。報告程式核對引用是否為當時可用的公告、覆核日期、重複機制，以及預測與推翻條件是否相同。

在工作台「概觀」或「盈利」打開「多立場情境與劇本」。追問和 Markdown 匯出會讀取所選版本的劇本。舊報告可照常開啟。ASML 用本機 Astra 生成四個立場的實測稿。 [跨頁核對評測與 ASML 草稿](docs/guidance-table/README.md)

#### 跨欄假說清單

新報告在「概觀」、「盈利」與 Markdown 首段後顯示「跨欄假說清單」，整合已儲存的連動業務、主假說和多立場情境。清單依這三個欄位的原稿順序先列至多三項，網頁可展開其餘全部候選。每項保留來源位置、成立條件或查核時機、預測、反證與原始引文；各欄的完整研究內容仍可獨立查閱。

報告 JSON 的 `hypothesis_shortlist` 保存 `version`、`selection_method`、完整 `candidates`、`selected_ids`、來源 `gaps` 和 `excluded`。候選以內容雜湊識別，`source_paths` 對應原稿的 JSON pointer。主假說的 `claim_ids` 解析為段落引文；無來源的條件假設另列於 `assumption_ids`。每條候選至少需要一筆在截止時點已公開且已取得的非虛構揭露，任何無法解析或不合時點的引用都會使該候選退出清單，原因留在 `excluded`。共用引文的不同機制仍各自保留；完全相同的來源條目可合併並保留各原稿位置。

此步驟不新增模型呼叫。固定欄位順序只用來整理呈現；可解析的引文不代表已完成因果驗證，也不代表已通過人工品質評分。[E7](docs/experiments/hypothesis-improvement/e7-replay/e7-report.md) 的跨欄恢復是本功能的依據，原封存評測與選擇方法保持獨立。

MCP 的 `report_get` 研究視圖與版本追問會帶入同一份清單。補證據、連動追問及盈利或批量重算另存子版時，從子版實際內容重建清單和 Markdown。已封存的原稿不回填；第 8 版的純批量重算仍沿用原假說，無需重新生成研究內容。

#### 跨業務假說深度 benchmark

封存 4 案先導與 8 案保留集，發行人互異，正負各半。兩組使用相同 Astra medium、點時原文節錄與同期摘要，各一次呼叫、180 秒上限。題目只給事件，兩組採相同輸出結構。程式檢查引文與時間，匿名 Sol 評審評估兩端證據、因果必要條件、財務方向和反證，另記負例缺口與重大錯誤。Ford、ASML 只做離線回歸。 [評測報告與完整紀錄](docs/linkage-depth/README.md)

先導 4/4 配對，兩組均 3/4 全對。保留集 8/8 配對，兩組均 **6/8 全對、零重大錯誤**。Harness 正例 **2/4**、負例 **4/4**，純 Astra 正例 **4/4**、負例 **2/4**。Harness 未達預註冊領先門檻，正例漏掉 Microsoft 的 Azure 支出傳導和 lululemon 的服飾通路或留存路徑。兩組生成和 Sol 判讀共 36 次全部完成。人工盲評 **0 案**，可送評 **12 案**。 [評測 PDF](docs/linkage-depth/report.pdf) · [逐案 QA](docs/linkage-depth/QA.md) · [匿名覆核 PDF](docs/linkage-depth/analyst-review.pdf) · [空白評分表](docs/linkage-depth/review-form.csv)

```bash
python -m benchmarks.linkage_depth --out output/linkage-depth-new --phase seal
python -m benchmarks.linkage_depth --out output/linkage-depth-new --phase pilot
python -m benchmarks.linkage_depth --out output/linkage-depth-new --phase holdout
python -m benchmarks.linkage_depth --out output/linkage-depth-new --phase report
```

#### 主要財務傳導排序 benchmark

四案先導三稿齊全 4/4。匿名模型評分為 新版 Harness V11 4/4、現版 Harness V10 2/4、純 Astra 3/4。八案保留集三稿齊全 8/8，完成判讀 8/8。保留集基本門檻未通過，排序改善未達標，相對純 Astra 的領先門檻未達標。

| 保留集 | 全對 | 正例 | 負例 | 正例第 1／前 3 | 重大錯誤 |
|---|---:|---:|---:|---:|---:|
| 新版 Harness V11 | 4/8 | 1/4 | 3/4 | 1/4 · 1/4 | 0 |
| 現版 Harness V10 | 4/8 | 1/4 | 3/4 | 1/4 · 1/4 | 0 |
| 純 Astra | 3/8 | 2/4 | 1/4 | 1/4 · 2/4 | 0 |

新版相對現版的正例差額 **+0 案**，負例差額 **+0 案**。相對純 Astra 的全對差額 **+1 案**。

三組同用 Astra medium、點時證據、單次呼叫及 180 秒上限，搜尋停用。發布候選程式核對 31/31 條。回歸完成匿名模型判讀 4/4，與正式評分分開計算。分析師盲評實收 **0 案**，可送評 **12 案**。前瞻實績 **0 案**。

| 正式呼叫 | 啟動／完成 | 輸入／輸出詞元 | 累計秒數 |
|---|---:|---:|---:|
| 新版 Harness V11 | 12／12 | 228,106／29,779 | 811.22 |
| 現版 Harness V10 | 12／12 | 225,504／26,673 | 734.79 |
| 純 Astra | 12／12 | 203,532／29,481 | 736.81 |
| 匿名 Sol | 12／12 | 207,876／9,173 | 255.67 |

[完整評測](docs/linkage-rank/README.md) · [評測 PDF](docs/linkage-rank/report.pdf) · [逐案 QA](docs/linkage-rank/QA.md) · [執行帳本](docs/linkage-rank/execution.csv) · [匿名分析師包](docs/linkage-rank/analyst-review.pdf) · [空白評分表](docs/linkage-rank/review-form.csv)

```bash
python -m benchmarks.linkage_rank --out output/linkage-rank-replay --phase seal
python -m benchmarks.linkage_rank --out output/linkage-rank-replay --phase run
python -m benchmarks.linkage_rank --out output/linkage-rank-replay --phase report
```

以下搜尋預設值適用於 V12 至 V19 的結構化事件。V20 使用[獨立的補查規則](research/adaptive_generation/v20/README.md)，不繼承全域搜尋設定。

```bash
RESEARCH_MODE=codex RESEARCH_CODEX_MODEL=gpt-6.2-astra \
  RESEARCH_SEARCH_MODE=historical_replay RESEARCH_SEARCH_DOMAINS=asml.com,sec.gov \
  python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
```

單筆送件也可指定 `search_mode` 和 `search_domains`。明確送 `"search_mode": "off"` 可關閉該筆搜尋。

```json
{
  "event_text": "ASML 公布 2024 Q3 財報。研究 2025 年接單與營收。",
  "research_target": "ASML",
  "research_horizon": "2025",
  "as_of": "2024-10-15T23:59:59Z",
  "search_mode": "historical_replay",
  "search_domains": ["asml.com", "sec.gov"]
}
```

預設為 `off`。`historical_replay` 依目前可見頁面上的公告日期，以 UTC 日末作為歷史可得時點代理。盤中時點和事後修訂的內容仍需歷史存檔核對。`live` 依實際取得時間過濾，截止點早於取得時間的補搜文件會排除。兩種模式均記錄搜尋輪數、工具操作數及納入的證據 ID。

```bash
python -m benchmarks.astra_pilot asml-harness --output output/astra-harness
```

### 追問補搜與證據子版

追問會帶入指定版本的供應鏈、延伸交易機會、公開查核點與假說。模型逐項對照問題要求，若回報某項尚未回答，系統只對欠缺的項目補答一次。原始事實仍以截止時點可見的證據為準。

事件可選填 `reported_calculations`，附上來自披露的兩個數值、單位和段落 ID。系統用 Decimal 計算占比、變化率或差額，排除時點不可見或單位不一致的輸入。追問選用計算時，答案會附原始數值、算式與來源；來源有約數時保留近似標記。[ASML 事件示例](research_app/examples/asml-q3.json)

已啟用搜尋的報告會先以指定版本回答追問。如果回答仍缺少直接證據，系統使用同一截止時點和來源網域補搜一輪。新證據必須通過時點與網址查核，且被第二次回答實際引用，才會保存為證據子版。回應包含 `child_revision`，可透過原本的報告版本端點重新讀取；子版的 `evidence_followups` 保存問題、回答、引用及搜尋紀錄。

```json
{
  "parent_revision": 1,
  "question": "ASML 2024 Q3 財報原本預定哪天公布？",
  "evidence_search": "auto"
}
```

搜尋沒有取得可引用的新證據時，回傳原回答與補搜狀態。可為單筆追問設定 `"evidence_search": "off"` 只查既有版本。歷史回放使用公告日期的可得時點代理；`live` 模式使用本次實際取得時間，因此截止點之後才收件的資料不會進入子版。

### Benchmark 摘要

四輪比較使用同一個 `gpt-6.2-astra`，以 ASML 2024 Q3 歷史回放和虛構停工案測試。

| 測試 | 純 Astra | 研究系統＋Astra | 觀察 |
|---|---:|---:|---|
| 初版事實與計算 | ASML 5/5、停工案 6/6 | ASML 5/5、停工案 6/6 | 純 Astra 網搜找到人工快照漏收的提前發布聲明 |
| 自動搜尋 | ASML 5/5（前輪基準） | ASML 5/5 | 從空白清單找到季報與提前發布聲明，補搜納入 Q2 財報 |
| 五題追問 | 15/15 | 15/15 | 純 Astra 補到原訂發布日；系統切開兩個證據時點，並保留母版與重算子版 |
| 供應鏈主動覆蓋 | 0/10 | 10/10 | 兩組只收到事件，評分題目事後才用來檢查首稿。系統主動分析四家公司 |

**結論。** 基礎題正確率打平。現有樣本支持 Harness 在主動供應鏈覆蓋、證據快照與版本重算的優勢。初版的 21 次既有版本重算中位數為 **3.78 毫秒**，全程沒有模型呼叫。追問遇到既有快照缺口時，純 Astra 的即時搜尋仍能補到更多資料。

評分涵蓋一個公開事件與一個虛構案例，以逐項核對完成，尚未做人工盲評。主動覆蓋分數只衡量供應鏈專項。各組耗時包含不同步驟，端到端延遲及成本尚無等預算比較。完整題目、計分口徑與時間邊界見 [Astra Benchmark 報告 PDF](docs/astra-benchmark-report.pdf)。

```bash
python -m benchmarks.astra_pilot asml-search --output output/astra-initial
python -m benchmarks.astra_pilot asml-snapshot --output output/astra-initial
python -m benchmarks.astra_pilot asml-system --output output/astra-initial
python -m benchmarks.astra_pilot synthetic-direct --output output/astra-initial
python -m benchmarks.astra_pilot synthetic-system --output output/astra-initial
```

### 公開題庫品質實驗

本機 Codex 以同一個 Astra、同一推理強度比較兩組。固定樣本包含 12 題 FinanceBench、8 題 FinSearchComp T3、5 題 FinanceGym 和 5 個真實供應鏈事件。FinanceBench 兩組讀相同原文節錄。其餘題組共用每題的搜尋網域及提示操作上限。供應鏈題只給事件，從首稿評分。

2026-11-23 完成 30 組配對、共 60 份回答。分數為本機匿名評審的每題平均，滿分 6 分。[完整報告 PDF](docs/public-benchmark-report.pdf) · [評分資料](docs/public-benchmark-scorecard.json)

| 題組 | 案數 | 純 Astra | Harness |
|---|---:|---:|---:|
| FinanceBench 財報節錄 | 12 | 5.75 | 5.75 |
| FinSearchComp T3 歷史搜尋 | 8 | 3.75 | 3.62 |
| FinanceGym 時點研究 | 5 | 4.00 | 4.80 |
| 供應鏈首稿 | 5 | 3.40 | 4.80 |

供應鏈首稿中，Harness 給出 12 個有來源且有催化劑和失效條件的交易假設，純 Astra 為 0。預先標註的公司關係則分別命中 6/13 與 9/13。18 個搜尋案中，Harness 有 16 案超過提示預算，純 Astra 皆在預算內。T3 的耗時中位數為 Harness 224.5 秒、純 Astra 51.3 秒。兩邊都在預算內的搜尋案共 2 案，等預算效果仍待更多樣本。

```bash
mkdir -p output/public-benchmark/inputs
curl -fL https://raw.githubusercontent.com/patronus-ai/financebench/main/data/financebench_open_source.jsonl -o output/public-benchmark/inputs/financebench.jsonl
curl -fL https://huggingface.co/datasets/ByteSeedXpert/FinSearchComp/resolve/1fd1beea75482e2dd5e2be8f618195d9c6aff176/finsearchcomp_data.json -o output/public-benchmark/inputs/finsearchcomp.json
curl -fL https://huggingface.co/datasets/Rujun/FinanceGym/resolve/main/benchmark_400_public.jsonl -o output/public-benchmark/inputs/financegym.jsonl
python -m benchmarks.public_pilot
python -m benchmarks.public_grade
```

輸出包含每一案原始回答、來源、Codex 工具事件、耗時與盲評分數，並匯出 `report.md`、`summary.json` 和 `questions-and-answers.md`。輸入檔雜湊與固定題號保存在 `manifest.json`。重跑會沿用完成的回答並重試失敗的執行。可用 `--case FB-01` 先跑單案。

FrontierFinance 下載需登入並接受資料存取條件，本輪以 FinanceBench 代替。FinanceGym 採非商用授權且完整 rubric 由主辦方保留。本機以匿名的 Sol 評審對任務完成、證據支持和推理各評 0 至 2 分。搜尋實耗另外稽核，時點回放使用目前搜尋索引。 [FrontierFinance](https://huggingface.co/datasets/samaya-ai/FrontierFinance/tree/main) · [FinanceBench](https://github.com/patronus-ai/financebench) · [FinSearchComp](https://randomtutu.github.io/FinSearchComp/) · [FinanceGym](https://financegym.github.io/)

### 假說風格 benchmark

比較傳統多空、財務傳導、競爭解釋、預期差、供應鏈外溢。六個真實事件在各自截止日凍結證據，每種方法使用同一個 Astra、相同欄位及一次呼叫，產出兩條假說。

評審用 Sol 在兩種匿名排序下檢查證據支持、因果傳導、預測可驗證性、失效條件及組內差異。每項 0 至 2 分。不存在的引用，以及兩次評分均確認有原文反證或事後資訊的候選，會被判為不合格。評分著重假說品質，預測實現率可另外用事前定義的結果追蹤。[評估方法參考](https://github.com/SKYLENAGE-AI/HypoArena#3-evaluation)

2026-11-23 首跑完成 30 組、60 條假說。傳統多空、財務傳導、預期差皆為 9.17/10，供應鏈外溢 8.67，競爭解釋 8.25。財務傳導的機制平均 2.00/2，預期差的可驗證預測平均 1.75/2，傳統多空的失效條件平均 1.92/2，各為本輪最高。供應鏈外溢的扣分多與產品級營運資料的公開可得性有關。這是六案、單一模型評審的探索性結果。

```bash
codex login status
python -m benchmarks.hypothesis_pilot
```

可加 `--case H-01` 先執行 ASML，或用 `--prepare-only` 檢查六份快照。完成後可在 `output/hypothesis-benchmark/` 查看 `report.md`、逐案原始假說及盲評、完整的 `hypotheses-and-reviews.md` 與 `summary.json`。

```bash
python -m benchmarks.hypothesis_pilot --compare-astra
```

這個模式新增簡短提示的純 Astra 及現行 Harness 報告流程。各組看同一份時點證據，停用搜尋，分數直接與純 Astra 配對。新執行的輸出目錄帶有正式提示版本，例如 `output/hypothesis-astra-v9/`，並保留 Harness 的完整原稿。

提示第 8 版的六案對照完成 84 條假說。純 Astra 平均 7.83/10，第 8 版 Harness 的假說欄位為 4.58，使用共用模板的傳統多空為 9.75。第 8 版 Harness 的證據支持為 2.00/2，但六案多空的組內差異平均為 0.00/2，多以同一項指標的互補門檻描述。拿掉組內差異後，純 Astra 為 5.83/8，Harness 為 4.58/8。這輪評分限於假說和引文，中位耗時分別為 22.78 秒與 67.62 秒。

#### 第 9 版與純 Astra 的對照

第 9 版要求多空各自提出不同的事件傳導，並交代公開查核來源、期間、基準、截止日及同口徑的反證。使用代理指標時須標明歸因限制。以 ASML 為例，新版多方查公開的 EUV 淨新增訂單，空方查毛利率指引下緣。

| 題組 | 案數 | 純 Astra／10 | 第 9 版 Harness／10 | Harness 勝／和／負 |
|---|---:|---:|---:|---:|
| 原本案例 | 6 | 8.17 | 9.83 | 5／1／0 |
| 新驗證案例 | 4 | 8.62 | 9.75 | 3／1／0 |
| 合計 | 10 | 8.35 | **9.80** | **8／2／0** |

新驗證案例是 UPS、Disney、Novo Nordisk 和 Ford。兩組用相同 Astra 與凍結證據，停用搜尋，由 Sol 交換匿名順序評分。純 Astra 生成假說的耗時中位數為 21.0 秒，Harness 生成完整原稿為 61.6 秒。分數衡量假說與引用品質。[驗證報告 PDF](docs/harness-v9-hypothesis-report.pdf) · [評分資料](docs/harness-v9-hypothesis-scorecard.json)

下列命令分別重跑兩組。完整原稿與逐案評分會寫入 `output/hypothesis-head-to-head-v9/` 和 `output/hypothesis-head-to-head-v9-holdout/`。

```bash
python -m benchmarks.hypothesis_pilot --head-to-head
python -m benchmarks.hypothesis_pilot --head-to-head --holdout
```

四案研究問題、封存引文、兩組原始回覆、兩次模型評分與本次重跑結果整理在 [V9 四案對照與覆核](/docs/v9-four-case-review/README.md)。另備 [分析師匿名 PDF](/docs/v9-four-case-review/analyst-review.pdf) 與 [評分表](/docs/v9-four-case-review/review-form.csv)。人工覆核者可先用匿名包評分，提交後再用公開問答核對。

#### V9 等呼叫與等時限的研究首稿評測

兩組保留原生成提示，共用 Astra medium、點時證據及 180 秒 CLI 上限，各一次啟動，停用搜尋。程式記錄 CLI 回報的實際詞元。先導完成 **1/4** 配對（Disney）。UPS 的純 Astra 逾時，Novo Nordisk 的 Harness 收到 HTTP 429 後依封存規則停止，Ford 保留為未啟動。八家新發行人的保留集已封存，先導門檻未通過，保留集尚未執行。

| 先導組別 | 啟動／完成 | 完成回覆中位耗時 | 可得輸入／輸出詞元 |
|---|---:|---:|---:|
| V9 Harness | 3／2 | 47.22 秒 | 35,576／3,279（2 回合） |
| 純 Astra | 3／2 | 29.84 秒 | 30,549／1,432（2 回合） |

正式人工盲評 **0 案**，目前可送評 1 個先導配對。人工可用率、重大錯誤數與本輪優劣待正式評分。新模型評分 **0 案**，前瞻實績 **0 案**。另附四個已封存的匿名校準案。評測程式已加入 CLI `stderr` 的限流停止偵測，正式批次與修正後的測試各保留紀錄。[完整報告](docs/v9-equal/report.pdf) · [逐案 QA](docs/v9-equal/QA.md) · [匿名覆核包](docs/v9-equal/analyst-review.pdf) · [空白評分表](docs/v9-equal/review-form.csv)

加入服務探針後，IBM 公告首試 **60.11 秒**通過，獨立記錄 **17,766／2,399** 輸入／輸出詞元。新批次沿用同一封存輸入，先導完成 **2/4** 配對（UPS、Disney）。Novo Nordisk 的純 Astra 收到 HTTP 429，CLI 宣告等待約 380 秒。程式在該次呼叫累計 3.82 秒時自動停派，三次呼叫保留為未啟動，八案保留集未執行。新人工盲評、模型評分及前瞻實績各 **0 案**，兩個正式配對可供分析師覆核。 [探針與正式批次報告](docs/v9-equal-probe/report.pdf) · [逐案 QA](docs/v9-equal-probe/QA.md) · [匿名包](docs/v9-equal-probe/analyst-review.pdf) · [空白評分表](docs/v9-equal-probe/review-form.csv)

```bash
python -m benchmarks.v9_equal --out output/v9-equal-new --phase seal
python -m benchmarks.v9_equal --out output/v9-equal-new --phase probe
python -m benchmarks.v9_equal --out output/v9-equal-new --phase pilot
python -m benchmarks.v9_equal --out output/v9-equal-new --phase holdout
python -m benchmarks.v9_equal --out output/v9-equal-new --phase judge
python -m benchmarks.v9_equal --out output/v9-equal-new --phase report
```

服務探針通過後才開先導。先導配對齊全時才開啟保留集，兩階段均齊全後才啟動雙順序模型評分。用同一輸出目錄可從一般程序中斷後接續尚未啟動的呼叫。遇到限流或模型容量錯誤的批次停止派發。收到人工評分後，`report` 可加 `--ratings` 匯入。匿名對照鍵留在本機輸出資料夾。 [上一輪預註冊與執行帳本](docs/v9-equal/README.md)

#### V9 限流後成對復原

四案沿用相同的點時證據、提示與 180 秒單次上限。暫時性失敗後依 CLI 公告冷卻，單次最多 900 秒。每案允許一次復原，兩組重跑並交換順序。首次完整配對率與固定復原預算內的配對率各自保留。匿名覆核只納入同一輪的完整配對。 [報告及完整帳本](docs/v9-equal-recovery/README.md)

正式批次首次完成 **2/4**（Disney、Ford），固定復原預算內完成 **4/4**，復原流程通過。UPS 和 Novo Nordisk 各收到一次 HTTP 429，分別冷卻 2 秒及 433 秒後反序重跑兩組。合計啟動 11 次、有效回覆 9 次，已回報 145,315／10,743 輸入／輸出詞元。四案均可送評，人工評分、新模型評分、保留集及前瞻實績各為 0 案。 [評測 PDF](docs/v9-equal-recovery/report.pdf) · [完整 QA](docs/v9-equal-recovery/QA.md) · [分析師匿名 PDF](docs/v9-equal-recovery/analyst-review.pdf) · [空白評分表](docs/v9-equal-recovery/review-form.csv)

```bash
python -m benchmarks.v9_equal_recovery --out output/v9-equal-recovery-new --phase seal
python -m benchmarks.v9_equal_recovery --out output/v9-equal-recovery-new --phase run
python -m benchmarks.v9_equal_recovery --out output/v9-equal-recovery-new --phase report
```

### 盈利預測、估值與研究員覆核

工作台的「ASML 盈利預測」案例提供兩季盈利、可獨立修改的情境、市場預期比較及年度本益比分析。案例重演 2024 Q3 公告當天。原始公告是實際資料，認列台數、單台收入、估值倍數與年度模型 EPS 是明列的回放假設。缺少歷史市場共識或當時股價時，報告會保留缺口。

[事件 JSON](research_app/examples/asml-earnings.json) 可直接送到 `POST /events`。其中 `earnings_plan` 鎖定事件時點、各類基準、當次披露及季度假設。款項用原幣，毛利率用小數比例，季度 EPS 以稀釋股數重算。事件前基準及其證據必須在事件前可取得。預期差只比較同指標、期別、分部、會計口徑與幣別，取各類最近一版。

#### 財報預估修正稿

在 Codex 對話用 `$hypogen-earnings`，例如「使用 ASML 盈利報告的第二版，對照第一版，匯出 2024 Q4 的預估修正稿」。`revision_memo_create` 凍結一個財季的舊估、現估、點時共識與證據。附上新指引引文或完整 HTML 時，核對合格才試算到最近邊界。試算沿用現估的費用、毛利率、稅項及股數，分部配置須另填假設。跨頁封存案例可附上倒推中點和原始欄位，保存公司原始指引與倒推結果的口徑差異。`revision_memo_export` 產生單頁 HTML 與含公式的 XLSX，收入、稅項和 EPS 可重算。

修正稿會列一條主要財務傳導及替代解釋。排序優先考慮有現季基準模型歸因的連動，保留可核對的公開來源和失效條件。缺少合併口徑或可比指引時，報告列出缺口。Excel 檔可供分析師試算，簽核鎖定的是系統儲存的修正稿指紋。 [API、簽核與盲評流程](docs/revision-memo.md)

可提供研究員填寫的空方、基準、多方假設，也可令 `generate_drivers` 為 `true` 並傳空的 `drivers`，讓 Astra 在已凍結的資料內草擬。程式把已符合收入認列條件的台數和單台收入分開計算。年度 P/E 先用同財年季度的稅後盈利差除以年度稀釋股數，再分解盈利與倍數影響。

| 操作 | API |
|---|---|
| 讀取預估、到期狀態與覆核紀錄 | `GET /reports/{id}/revisions/{v}/earnings` |
| 改假設並另存子版 | `POST /reports/{id}/earnings/branches` |
| 登記指標、區間、截止日及核對來源 | `POST /reports/{id}/revisions/{v}/forecasts` |
| 附實績披露核對 | `POST /reports/{id}/revisions/{v}/forecasts/{forecast_id}/resolve` |
| 記錄人工覆核決定 | `POST /reports/{id}/revisions/{v}/reviews` |

首次核對保留在原登記對應的版本。披露口徑有差異、缺值或晚於截止日會保留各自的狀態。已登記的二元區間機率可以計算 Brier score。歷史回放和正式登記分開標記。原稿及其預測區間不會被子版或覆核覆蓋。工作台的覆核人姓名由使用者填寫，供本機流程使用。

```bash
RESEARCH_MODE=codex RESEARCH_CODEX_MODEL=gpt-6.2-astra python -m benchmarks.earnings_demo
```

輸出包含 ASML 原稿、修改認列台數的子版、兩季實績核對及 SQLite，存於 `output/earnings-asml/`。研究員覆核可在報告的「盈利與覆核」頁面送出。實績另附同口徑披露原文。[ASML 工作流 PDF](docs/asml-earnings-workflow.pdf)

#### 30 案盈利回放與純 Astra

固定 AMD、Intel、Micron、Qualcomm 和 Texas Instruments 的 2019 至 2024 年 Q1 10-Q，共 30 案，對照未來兩季的合併營收、毛利率、營業利益與稀釋 EPS。模型看同一份事件與季節基準來源，使用同一個 Astra 及一個呼叫額度，停用搜尋。後續申報只交給計分。申報日期使用 UTC 日末作歷史可得代理。歷史回放仍可能受模型先驗知識影響。[SEC Company Facts 與申報 API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)

先將各公司的 SEC Company Facts JSON 下載到指定資料夾，以 `AMD.json`、`INTC.json`、`MU.json`、`QCOM.json`、`TXN.json` 命名。CIK 對照在 [資料建案程式](benchmarks/earnings_cases.py)。命令可加 `--case AMD-2019` 試跑一案。

```bash
python -m benchmarks.earnings_pilot --sec-dir output/earnings-benchmark/sec --output output/earnings-benchmark-v2
```

評分目錄包含逐案預測、實績引用、誤差、匿名覆核包 `blind-review.md` 和可填寫的 `review-form.csv`。實績與 A/B 方法對照另存。模型生成耗時和人工覆核耗時分開記錄。

本次完成 30 個事件、60 個未來季度。數字是平均絕對誤差。[評測報告 PDF](docs/earnings-benchmark-report.pdf) · [評分資料](docs/earnings-benchmark-scorecard.json)

| 指標 | 初版 Harness | 修正後 Harness | 純 Astra |
|---|---:|---:|---:|
| 營收（百萬美元） | 1170.99 | 613.86 | 507.94 |
| 毛利率（百分點） | 6.70 | 5.12 | 4.35 |
| 營業利益（百萬美元） | 1059.46 | 770.22 | 611.69 |
| 稀釋 EPS（美元） | 0.619 | 0.454 | 0.338 |

修正後四項誤差都下降。這次資料衡量歷史回放的合併財務數字，四項誤差仍由純 Astra 領先。修正後 Harness 的中位生成耗時為 32.8 秒，純 Astra 為 14.4 秒。人工盲評、覆核耗時與授權的歷史共識資料尚待接入。

### 假說與財務驅動的追溯

在工作台「盈利與覆核」頁面可新增跨季認列假說或匯入共識，兩者都另存子版。跨季認列需指定假說立場、原文、兩個期別、分部、台數、單價、公開查核及反證。引擎在兩季各減加同一筆營收，按各季口徑重算毛利、營業利益及 EPS，並檢查同一情境有無重複的台數調整。一般營收、毛利率和費用的影響也能個別連結。多項同時套用時，交互作用歸到後套用的項目。

把 `earnings_plan.generate_drivers` 設為 `true`，模型即可草擬多空數字的連結，並保留原假說與引文。模型連結會標作待覆核。來源與原假說無交集的連結，以及沒有明確配對的原始驅動調整，會另外列出。手動連結可在 `POST /reports/{id}/earnings/branches` 傳入 `driver_links`。

#### 點時市場共識匯入

`POST /reports/{id}/earnings/consensus` 接受母版號、標的、提供者、HTTPS 來源、快照擷取時間、用途及 CSV 內容。CSV 標題如下。

```text
metric,period_end,duration,scope,basis,currency,unit,low,high,available_at
```

金額可用 `currency` 或 `currency_millions`，EPS 用 `currency_per_share`，毛利率用 `fraction` 或 `percent`。供應商可得時間和快照時間須包含時區。程式保存匯入時點及內容雜湊，並要求快照早於事件。同一口徑的共識、指引及內部預估各自比較。請輸入有權使用的供應商匯出資料。本機範例沒有授權市場共識數值。

#### 等工作量與前瞻對照

```bash
python -m benchmarks.earnings_equal --driver-version 3 --sec-dir output/earnings-benchmark/sec
python -m benchmarks.earnings_prospective seed
python -m benchmarks.earnings_prospective run
python -m benchmarks.earnings_prospective status
```

歷史回放的三組均交兩季三情境及相同財務指標。純 Astra 與「Astra＋計算器」共用同一次原始回答，計算器重新對帳 EPS，Harness 用同一模型的一次呼叫草擬驅動。30 案、60 季的基準 EPS 平均絕對誤差分別為 0.356、0.438、0.451 美元。這批使用已知歷史案例。

前瞻隊列預先保留五家公司各六案，已封存 AMD、Intel、TI 三案的預測。其餘名額等待符合條件的新申報。下列命令可登記新的 SEC 原始申報，或在已封存的觀測季公開後補登實績。

```bash
python -m benchmarks.earnings_prospective enroll TICKER ACCESSION event.json
python -m benchmarks.earnings_prospective resolve CASE actual-quarter.json
```

實績檔含 `period_end`、`duration`、`scope`、`basis`、`currency`、`source`、`accession`、具時區的 `published_at`，以及 `revenue`、`gross_margin`、`operating_income`、`eps`。隊列要求同公司 SEC 來源，且實績發布時間晚於封存。SQLite 保留三組原始預測、封存時間及雜湊。匿名覆核表與解盲鍵分開保存。填寫 `review-form.csv` 後執行 `status`，可統計三組均完成的案例之重大錯誤率、可驗證率及人工覆核中位秒數。

#### 公司指引校準與 EPS 對帳

「盈利與覆核」可另存公司指引或 EPS 假設子版。EPS 可逐項設定稅率、稀釋股數、經常性營業外損益、一次性稅前營業外項目與所得稅費用。每項都附日期、計算依據及引文。虧損情境預設不認列稅務利益，可明列假設後啟用。API 可在 `earnings_plan.eps_assumptions` 或盈利子版傳入這些假設。

新生成的盈利研究自動採用可得且同季、同幣別、同會計口徑的合併公司指引。基準取營收與毛利率中點，其他情境以相同營收倍率與毛利率差額調整。分部按原情境比例分攤，明列的假說影響再另行套用。報告保留原草擬值與指引來源。手動子版可新增 `issuer_guidance` 並透過 `calibrate_guidance` 開關控制。

```bash
python -m benchmarks.earnings_calibration --run-model
python -m benchmarks.earnings_prospective --output output/earnings-calibration-prospective seed --guidance benchmarks/earnings_guidance_prospective.csv
python -m benchmarks.earnings_prospective --output output/earnings-calibration-prospective run
```

校準回放讀取上一節第 3 版的原始預測。若本機尚無資料，先執行上一節的歷史命令。同 30 案固定舊模型輸出，分開測試 EPS 對帳與公司指引。兩項套用後，Harness 的 EPS 平均絕對誤差由 0.451 降至 0.373 美元，毛利率由 5.176 降至 4.661 個百分點。另以本機 Astra 使用相同擴充後的點時資料重新生成 30 組配對。新 Harness 的毛利率誤差為 3.982 個百分點，純 Astra 為 4.250。EPS 誤差為 0.365 對 0.367 美元，營收誤差為 601.483 對 571.800 百萬美元。公司指引涵蓋下一季的 30 筆營收及其中 10 筆毛利率。公開指引的來源與時點記錄於 [歷史快照](benchmarks/earnings_guidance.csv)。

新方案已另行封存 AMD、Intel 和 TI 三案的預測，等待實績與研究員覆核。

#### 第二預測季營收橋接

對有兩個預測季的報告，可在「盈利與覆核」選「編輯第二預測季營收橋接」，或在事件的 `earnings_plan.revenue_bridge` 送入資料。每筆歷史營收附財年季度、原始來源與當時可得時間。可逐筆加上分部的量、價格、組合、認列或合併範圍調整。填寫調整時也須提供公開查核與反證。工作台顯示原草擬值、選用基準、各項調整、最後營收與可比的點時共識。已有第二預測季合併營收指引時，使用既有公司指引校準流程。

以 2019–2024 年的 30 案比較五種簡單基準，選出「第一預測季指引中點加歷史同季節轉換金額中位數」。另以較晚的八案與選模時未使用的三個 NVIDIA 案驗收。同一證據下，第二預測季營收 MAE 為純 Astra **39.74 億美元**、現版 Harness **40.84 億美元**、橋接版 **40.76 億美元**。橋接版比純 Astra 多約 2.6% 誤差，沒有達到低 5% 的門檻，故作為選用方案。三個各自搜尋的案例兩組均遵守兩次搜尋與兩次開頁上限。這三案的營收誤差也由 Astra 較低。

```bash
python -m benchmarks.earnings_horizon --run-model
python -m benchmarks.earnings_horizon_search
python -m benchmarks.earnings_prospective --output output/earnings-horizon-prospective --horizon seed --guidance benchmarks/earnings_guidance_prospective.csv
python -m benchmarks.earnings_prospective --output output/earnings-horizon-prospective run
```

驗收使用同一份 SEC Company Facts 資料夾，另需 `NVDA.json`。保留集的點時指引在 [歷史指引快照](benchmarks/earnings_guidance_horizon.csv)。`output/earnings-horizon/` 保存凍結的輸入、開發集診斷、各案橋接與匿名覆核表。兩位分析師填寫 `review-form.csv` 後，以不帶 `--run-model` 的驗收命令更新重大錯誤率、引文支持率、查核可行性與修稿時間。新版與既有隊列各自保存；新版已封存首批三案。

#### T+2 景氣轉折試驗

已有營收歷史的報告可在「盈利與覆核」選「套用 T+2 轉折偵測」。方法 `confirmed_turn` 比較公司指引與前幾年相同財季轉換的季節基準。指引偏離至少 12%，且當期實績偏離至少 8% 或同向公開營運資料提供支撐時，才調整原本的第二預測季營收與 EPS。自動調整以指引偏差金額的一半為基礎，上限為原營收預測的 15%。支援量、價、組合、產能及認列訊號，須填寫在研究截止前可見的來源。證據不足或互相衝突時，報告原稿營收、原因及下次查核項目。

```bash
python -m benchmarks.earnings_turns --run-model
```

12 案診斷表與引文輸出到 `output/earnings-turns/signals.csv`。另測 8 個不同申報事件，兩組使用相同資料。轉折規則在保留集觸發 0 案，漏掉 4 案上行，4 案正常季度均維持原估。這批保留集沒有下行結果，故下行表現只在診斷集與程式測例中可見。現版 Harness 的 T+2 營收平均絕對誤差為 20.85 億美元，低於純 Astra 的 22.26 億美元。轉折規則未改動任何保留集的營收數字，仍為選用功能。

#### T+2 預測修正 A／B

已有營收歷史的研究稿可在「盈利與覆核」建立「試算 T+2 修正 A」或「試算 T+2 修正 B」子版。A 以歷史季節轉換估計當期營收偏離，將可延續的部分與現版已反映的金額比較。B 可再加入 `revenue_bridge.residual_inputs` 中有當時來源、可量化且明確屬原預測未納入的分部增減項。相同原始文件、申報或經濟機制的重複項會被標記。第二預測季已有可比公司指引時，採用既有指引流程。報告顯示原預測、採用或撤回條件、調整金額，以及移除單項後的營收與 EPS。

```bash
python -m benchmarks.earnings_residual --run-model
python -m benchmarks.earnings_prospective --output output/earnings-residual-prospective --residual seed --from-cohort output/earnings-horizon-prospective
python -m benchmarks.earnings_prospective --output output/earnings-residual-prospective run
```

10 個不同申報事件以相同點時證據比較四組。各公司等權並按最後已公開營收標準化的 T+2 平均絕對誤差為純 Astra **11.490%**、現版 Harness **10.798%**、A／B **11.059%**。兩候選只調整一案並增加誤差，均未達歷史門檻。B 在這批案例沒有可確認的增量金額，11 個公開營運訊號留作研究查核。保留集來源及結果取值記錄在 [事件清冊](benchmarks/earnings_residual_cases.csv) 與 [營運來源清冊](benchmarks/earnings_residual_driver_ledger.csv)。

輸出在 `output/earnings-residual/`，含逐案的 `adjustments.csv`、候選與資料快照及雙人盲評表。四組前瞻隊列已分開封存 AMD、Intel、TI 三案，實績追蹤按期別計分。

#### 核對公告後的營收剩餘差額

在「盈利與覆核」打開指定季度的「核對新披露」。工作台讀取此版本已儲存的基準情境，接受 `original`（選填）和 `disclosure`。每筆需附 `key`、`available_at`、貨幣原始單位的 `low` 與 `high`，以及 `evidence_ids`。引文要在研究截止前可得，並明列同財季、合併範圍、會計基礎、幣別與公司營收指引區間。若現估落在已查核區間內，剩餘調整為零；區間外只試算至最接近的邊界；證據不足時暫緩。可試算案件會按現版毛利率、費用、稅務與股數假設列出營業利益和 EPS 的影響。這是只讀試算，報告版本由分析師另行管理。

```bash
python -m benchmarks.earnings_revision --run-model --out output/earnings-revision-rerun
```

以八個真實公告事件做點時回放。四案先導和四案發行人互斥的保留集均通過流程門檻。保留集主指標為新版 Harness 4/4、純 Astra 4/4、現版沿用封存預估 0/4，三組皆零誤調。保留集金額正確率由現版 2/4 提升至新版 4/4。兩組模型看相同的來源整理文本，各用本機 Codex 的 GPT-6.2 Astra medium 一次，停用搜尋，CLI 未另外限制詞元。比較以同口徑指引及差額為準，現版沿用凍結估值，並有明示的對照估值。嚴格領先純 Astra 的門檻未通過，發布後實績和分析師盲評仍待累積。

案例與原始公告連結保存在 [資料快照](benchmarks/earnings_revision_cases.json)；事先鎖定的規則、實際詞元、逐案模型回傳及判定保存在 `output/earnings-revision/`。

#### 用原始公告核對跨段財季與指引表格

原文跨段時，在「核對新披露」的 JSON 加入 `fiscal_label` 和 `disclosure.native_proof`。`fiscal_label` 是經覆核的公告財季名稱，可用原文的精確期末日期代替。`amount_ref` 和 `context_ref` 分別連至同一份公告的數值與財季原文，兩者均列入 `evidence_ids`。引用表格時，把原欄名與營收列依原本的順序保存成同一引文，以 `|` 分隔欄位，填入相同的 `amount_ref` 與 `header_ref`，並從第一個數值欄起以 `column: 0` 計。跨段核對目前用於已確認採美元、美國 GAAP 及合併口徑的發行人，支援公告中的百分比容許區間。此步驟使用報告已封存的原文摘錄。

```bash
python -m benchmarks.earnings_raw_revision --run-model --out output/earnings-raw-revision-rerun
```

在所有模型使用同一點時原文與凍結現估、各用一次本機 Codex 的 GPT-6.2 Astra medium 下，原文覆核的保留集全對數由現版 1/4 提升至新版 3/4，純 Astra 為 4/4。三組均零誤調。新版通過流程門檻。Hologic 的擷取確認了原文，驗證器漏認複數 `revenues`，嚴格領先門檻未通過。每案的原文、模型輸出、程式雜湊及個案審計保存在 `output/earnings-raw-revision/`。

#### 從完整公司公告覆核營收指引

在 Codex CLI 或模型 API 模式下，打開「盈利與覆核 → 從完整公告覆核」，上傳完整 HTML 並填入公告來源與點時資訊。系統依序保留公告正文和表格列，請模型標出當季新指引的位置，從所選原文核對並計算上下限與剩餘差額。財季映射可填公告使用的名稱。工作台會顯示可展開的原文、段落定位碼與原始公告連結。試算使用已封存的現估，適用於美元、美國 GAAP 的單季合併營收。

```bash
python -m benchmarks.earnings_full_revision --run-model --out output/earnings-full-revision-rerun
```

先導 5 案的全對數依序為現版 2/5、新版 4/5、純 Astra 5/5，通過先導門檻。四家未參與調整的保留發行人分別為 0/4、1/4、3/4，均零誤調，新版未達既定 3/4 的保留集門檻。保留集有兩案定位正確但驗證器因前次指引比較子句與多層表頭而暫緩。完整公告快照、規則、逐案模型回傳和匿名覆核包置於 `output/earnings-full-revision/`，公告清冊則在 [先導](benchmarks/earnings_full_pilot.json) 與 [保留](benchmarks/earnings_full_holdout.json) 資料檔。Hologic 納入回歸測試，未計入兩組案例。

#### 同句指引比較與多層表頭

完整公告驗證器先辨識完整的新指引，再處理後接的舊指引比較。單側門檻及只有舊數字的句子仍暫緩。表格保留 HTML 的合併跨欄、跨列及空欄，按數值的實際位置核對各層財季、會計口徑與初步或更新標記。工作台結果包含所選數值欄和原文連結。

```bash
python -m benchmarks.earnings_verifier --run-model --out output/earnings-verifier-rerun
```

重跑使用本機封存的公告 HTML 和上一版驗證器 `output/earnings-verifier/frozen/full_revision_before.py`。同一次 Astra 定位供新舊驗證器重播，另用一次同模型及同預算的純 Astra 回答。Ondas、SAIC 和 Hologic 僅作回歸。逐案的定位、驗證、金額及引文結果保存在 `output/earnings-verifier/`。

新版先導 3/4、現版 1/4、純 Astra 4/4。保留集新版及現版都是 1/4，純 Astra 4/4；新版有一筆 Progress 的金額單位誤讀。公告以左欄標示百萬美元，新版將區間誤當成美元，未通過零誤調和 75% 門檻。工作台提供原文試算供試驗覆核。評測報告保存封存版本、誤判原文與先導彙總錯誤的更正紀錄。

#### 完整公告的金額單位核對

營收差額以原文數字和已核對的幣別與倍率計算。倍率可來自金額本身、營收列標籤、同一表格的共用左欄、覆蓋選定數值欄的表頭或表格標題。工作台會列出原數、換算後美元區間和單位引文，並提供來源連結。遇到倍率或幣別缺失、矛盾或作用範圍不明時，結果暫緩並列明原因。

```bash
python -m benchmarks.earnings_units --run-model --out output/earnings-units-rerun
```

重跑使用 `output/earnings-units/` 的封存公告與上一版驗證器。兩版驗證器共用同一次 Astra 定位，純 Astra 在相同模型預算下獨立作答。Progress、Ondas、SAIC、Hologic 僅作回歸。預註冊、逐案原文、回傳、評分與匿名覆核包均隨本機輸出保存。

先導現版 2/4，新版與純 Astra 均 4/4，零誤調。保留集八次呼叫中四次逾時，另四次在主程序收到 SIGTERM 時未留下回覆，四案皆無可評結果。Progress 的封存定位回放已還原正確的 +5,985,000 美元差額。保留集執行未達回覆完整性門檻，樣本外比較仍待驗證。

#### 長公告評測與中斷續跑

`earnings_execution` 沿用封存的金額驗證器。先跑診斷量測，再依序封存、執行先導和保留集。保留集端點會重新核對先導門檻。新保留集的 SEC 公告原檔與可用時間保存在 `output/earnings-execution/filings/`，四案現估採用同份公告在截止時已公布的最近一季合併營收作為比較基準。

```bash
python -m benchmarks.earnings_execution --phase diagnose
python -m benchmarks.earnings_execution --phase seal
python -m benchmarks.earnings_execution --phase pilot
python -m benchmarks.earnings_execution --phase holdout
```

每次正式呼叫保存排隊、準備與開始時間，執行中寫入 CLI 事件與標準錯誤，結束後原子寫入逐次回傳。每批時限依工作數與並行度計算，四個工作槽處理八次呼叫的上限為 560 秒。收到中斷訊號時，開始過的呼叫保留為已占用額度。用同一目錄重執行該階段，可接續尚未啟動的工作。逐次時序匯總見 `execution.csv`。

#### 跨公告的累計營收期間核對

新版依公告時點、財年與合併業務表頭確認累計營收。新舊 Harness 共用同一 Astra 擷取，純 Astra 獨立作答。封存回歸由 **3/12 提高至 12/12**。先導新版 **4/4**、現版 **2/4**、純 Astra **3/4**。保留集新版 **6/8**、現版 **4/8**、純 Astra **7/8**。新版零誤調，可計算案例 **2/4**，未達至少 3/4 的驗收門檻。 [完整評測、逐案 QA 與原始回覆](docs/guidance-ytd/README.md)

#### 跨頁表頭與合併營收列核對

先導三組各 **3/4**，新版零誤調。保留集新版 **8/8**、現版 `98e9139` **6/8**、純 Astra **4/8**，24 次呼叫全數完成。新版正負例各 **4/4**、零誤調，達到本輪封存的改善與領先門檻。Salesforce 先導仍因同名百分比表誤拒有效營收。 [評測、失分與完整產物](docs/guidance-table/README.md)

#### 跨公告差額的取值忠實度

歷史 Harness 回傳有 **6 次精確誤差抵消**。新批七家發行人的完整公告審計中，Astra 和 Claude 各 **7/7** 同時通過差額與完整取值評分，兩個模型的精確抵消均為 **0/7**。 [研究報告與可重跑資料](research/operand-faithfulness/README.md) · [同公告對照待辦](research/operand-faithfulness/TODO.md)

## 專案結構

| 路徑 | 內容 |
|---|---|
| `research_app/api.py`、`schema.py` | FastAPI 端點與輸入、輸出契約 |
| `research_app/research.py`、`store.py` | 時點快照、財務計算、Markdown 報告與 SQLite 版本 |
| `research_app/earnings.py` | 盈利修正、估值分解與預測核對 |
| `research_app/adapters.py`、`demo.py` | 模型介接與可重跑的案例 |
| `research_app/fixtures/`、`tests/` | 虛構事件與回歸測試 |
| `research_app/examples/`、`web/` | 真實歷史事件及瀏覽器工作台 |
| `benchmarks/`、`docs/` | Astra 比較腳本、架構 PDF 與評分紀錄 |

本機執行產物寫入 `output/`。

[2026-12-21 研究證據週報](docs/research-weekly/2026-12-21.md) · [週報索引](docs/research-weekly/README.md)。R6–R10 盲評與 R11 截止後補記。

[R12 實驗規劃協作](research/hypogen2/reasoning_r12/README.md) · 40 道倉儲題，兩組各有 65/120 項可證明且答對，附 1,200 題程式回放。
