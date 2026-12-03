# P3-09 續作：來源恢復與固定 next240 執行器

日期：2026-12-03（Asia/Taipei）。接續已合併的 PR #20；本文件是同一 P3-09 的續作紀錄，原 [summary-public.json](summary-public.json) 與 [0009 初始紀錄](../autonomous-iteration/iterations/0009-source-frame-preflight.md) 保留。

**本次續作已完成同一固定框的來源篩選、六案資料準備、分離來源覆核及可讀回的私有封存。** 本階段沒有啟動新的 Hypogen／直接 Astra 比較，Q／D／R 效果維持 null，原完整未改善計數維持 4。

## 1. 解除了哪些阻擋

本次手動環境可以重建最新主分支的隔離 checkout，也已取得固定框全部 240 份 SEC 原始申報，HTTP 200、完整原始 bytes、來源收據及 metadata 身分核對均成功。原始申報共 218,327,973 bytes；沒有用第 481 筆之後的來源替換任何 anchor。

原七 payload 小封存仍未在本次環境或查得的持久檔案中恢復。原 archive／frame／排除 hash 保留為初始歷史快照，沒有被新 hash 覆蓋。本次從同一已驗證原索引，按先前公布的序號規則重建相同 240 筆身分；這是可追溯重建，不能當成舊 ZIP 已恢復。

新的固定來源封存已成功私有保存，共 802 payload，CRC 及全部 payload hash 核對通過。它保存原 index、240 份原始申報與抽取內容／收據、暴露依據、重建紀錄與工程驗證；建立時尚未包含完成態六案選案。詳見 [續作保存紀錄](continuation-persistence.json)。本次手動環境成功不證明後續排程一定使用相同環境。

## 2. 固定來源公式與重建界線

令 $\mathcal I$ 為原索引中申報日介於 2025-01-01 至 2025-03-31、表格類型恰為 `8-K` 的紀錄，排序鍵為 $k(r)=(\text{published date},\text{source URL},\text{record ID})$。本次固定框為：

$$
\mathcal F_{\mathrm{P3\text{-}09}}=\operatorname{sort}_{k}(\mathcal I)_{241:480}.
$$

序號為 1-based、包含首尾；程式 slice 為 `[240:480]`。原 index SHA-256 固定為 `0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f`。分離 metadata 覆核確認：16,723 筆精確 8-K、舊前 240 筆完全一致、新框 240 個唯一 record IDs、230 個 CIK，record ID 鍵與舊框沒有交集。這不表示實際申報或事件沒有重複：後續原始檔核對發現一筆跨 CIK 路徑具有相同 accession 及完全相同 raw SHA，已按既有共申報人／事件排除；另有不同申報但同實際事件，仍由語義篩選處理。

這段來源實際集中於 2025-01-03 的 108 筆與 2025-01-06 的 132 筆，繼續只屬 archival development；不是季度代表性抽樣，也不證明模型預訓練未見。

## 3. 已知暴露的凍結

接續使用包含已讀未選來源的原 409 CIK／316 事件底表，補入 pinned E8 的 24 案、已知具名交易參與者與有來源的別名關係。另取得七份官方原文及兩份官方身分／交易文件供這項有界核對。

本次凍結表有 **461 個保守 CIK 候選、340 個事件鍵**，數字鍵在新框直接排除 13 列，其餘 227 列已完成 primary extracted text 閱讀及來源／事件處置；這不是 240 份完整 SGML 與所有附件皆已讀的主張。這些 CIK 包含歷史／名稱候選，不宣稱已唯一解析所有法人。泛用顧問、普通詞或背景提及須按角色判讀；真實主交易對手方、事件與別名重疊則須保留排除或未解狀態。

原暫定 440 表尚不可得，因此沒有宣稱本表已與原表比對，或已證明是其超集。來源凍結與排除表的 hash 列於 [續作狀態](continuation-status.json)，私有完整依據保留在封存中。

## 4. 執行器實作與驗證

新增 [固定來源規約](source-selection.md) 與獨立 next240 selector；`source_frame_policy=p309_next240_v1` 為明確 opt-in，manifest contract 為 version 2。公開入口核對原 index hash，再驗證固定 240 列的身分、完整性、排序、配額、exposure、不同 issuer／事件及 case-source 綁定。

prepare／load／CLI／seal 共同綁定該政策。缺省仍為 `original`，原 first240 selector 與舊來源規約 bytes 保留；只有 opt-in 封存額外兩份依賴。來源框標籤不進入模型請求或匿名評審內容，不改生成政策、行動契約、rubric、預算或 scorer。

驗證結果：

- 170 項相關軟體測試通過，涵蓋新來源框、原 selector、trial 與 generation policy；完整原始 stdout 已保存。首個測試啟動缺少既有 pytest 路徑、未開始 collection，也保留為失敗紀錄；復用原環境依賴後通過。
- 六項真實 index 機械探測通過，包含 exact window、逐列 metadata 一致、舊框不重疊、改一 byte 即拒絕與 legacy bytes 不變。
- 分離工程覆核與六項有界探測通過，包含偽裝舊框、改索引、opt-in handoff 及重封降級拒絕。該覆核的 inline 原始探測在工具對話中，私有包保存回應收據；沒有另存原始 standalone probe stdout，不能把回應收據稱為該原始 log。
- 相同 synthetic dataset/history 下，兩臂 worker requests 與匿名評審 packets 相同。fixture 通過不等於真實六案就緒。

以上為本機工程驗證；沒有以本機測試冒稱 GitHub CI，也沒有將來源下載成功或 hash 一致當作語義真值。

## 5. 完成態來源資料與修正

全部 240 列已有完成態處置，pending 為零；227 列閱讀 primary extracted text，13 列依已知 CIK metadata 直接排除。來源作者判定 49 筆合格，分層為 availability 21、transmission 22、mechanism 6。全域固定順序去重包含已滿配額的合格紀錄，之後每層取前兩筆，共六個不同發行人／事件。

分離覆核發現兩筆非入選來源名稱誤標、一次 provenance binding 過期，以及一個會影響入選的排除不一致：較早的單一期末觀測原先未取得與較晚案例相同的前期文件核對機會。作者承認原理由不足，保留原 bytes 後重新開啟該列；補查原文、對手方角色與共同任務後，依原排序換入較早案例。**在任何模型輸出前更換一案**，沒有移動來源框、放寬門檻或用分數挑選。七份曾建立的 provisional packets 與所有舊 hash／修正收據均保留，最終選入仍只有六案。

另一項原文存在一天的日期交界衝突，已在私有來源 notes 保留；共同目標不依靠替來源裁定哪一天正確。歷史財報期間、宣告與實際收現、名目金額與可用現金、會計觀測與未來因果各自保留界線。

| 完成態資料 | 數量／狀態 |
| --- | --- |
| 固定案例 | 6，三層各 2 |
| 共同 task targets | 16 |
| 原始來源 evidence receipts | 18 |
| 事前固定 Q 必需集合 | 6 案 |
| 事前固定 D 必需集合 | 6 案 |
| 兩次 check/wait 以內可達參照 | 6/6 |
| 合法 dated wait bindings | 0 |
| 實驗生成／評審、dispatch | 0／0 |

這六案測量現有來源查證與合理停止，沒有合法精確日期的等待選項，因此不能用它們證明 dated-wait 策略變好。每案僅有一至兩個 substantive checks，均在兩步預算內；這輪也不測選項多於預算時的查證排序優勢，完整證據下的 R 可能具有結構性天花板。下一輪仍保留 R 嚴格改善門檻，沒有事後天花板例外。Q／D 適用性依共同任務在輸出前固定，不複用舊試驗的分母。

分離來源審核者核對歷史原始輸入、E8 pinned bytes、來源／角色與先序排除、六案 targets／quotes／時間，以及更正後的全域排序與依賴。覆核者使用相同模型家族；這不是獨立外部真值，也沒有宣稱逐字讀完所有 240 份完整 submissions。舊七 payload 與原 440 表的缺口仍保留；原始歷史來源重建及有限角色核對支持本次有界開發準備，不提供通用未見資料證明。

## 6. 真實六案原生準備與保存

以正式 archival inputs 執行原生 `prepare`／`verify`，明確啟用 action v2、`independent_antecedents_v1`、`p309_next240_v1`；59 份 runtime／方法依賴及 stage-0 requests 已封存。真實六案的 schema、selection、原 index、排除 snapshot 及兩步可達性通過。`integrity_verified=true`、`semantic_verified=false`、`delivery_complete=false`；沒有註冊 dispatch，也沒有呼叫實驗工作者。準備 request 檔案不是模型生成。

來源依賴分為原 802-payload 固定來源封存、三個大型補充來源包與完成態 readiness overlay。這五包均實際保存後重新取得，逐包 archive SHA、CRC 及每個 payload hash 核對通過。完整數量、hash 與還原順序見 [續作保存紀錄](continuation-persistence.json)。曾讀未選與修正新增來源保留在 future-only exposure；它不回寫本次原始選案排除 snapshot。

## 7. 下一輪比較與尚未滿足的目標

P3-09 新實驗啟動仍為零，Q／D／R 差值維持 null，完整未改善計數維持 4，最新實測品質仍是 P3-07 的負結果。`confirmation_ready=false`、`scoped_success=false`、actual provider telemetry=null。

下一工作單元 P3-10 須在本次來源準備合併後，另外公開並封存完整比較協議，固定這六案與強直接 Astra，再執行三階段兩臂共六次生成／更新及兩次匿名評審。每次啟動含失敗／重試合計上限八次，每案至多兩次 check/wait；保留原 Q／D 各至少 +0.5、R 嚴格改善及全部逐案守門。此處沒有提供新分數或已勝過 Astra 的主張。

## 參考與既有公式

- [SEC 2025 Q1 master.idx](https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/master.idx)：實際使用保存的固定 hash bytes。
- [原來源框與分層規約](../fresh-generation-check/source-selection.md)：來源範圍、三層優先序、配額、等待及共同參照。
- [P3-08 獨立前提政策與公式](../independent-antecedent-policy/formulas.md)：待測的唯一生成介入。
- [共同品質／深度 rubric](../hypothesis-quality-depth/rubric.md) 與 [自主驗收政策](../autonomous-iteration/policy.json)：本輪未修改。
