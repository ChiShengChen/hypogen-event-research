# P3-13 固定來源框與來源準備規約

日期：2026-12-03（Asia/Taipei）。這是**來源取得前的事前規約**。首次提交此規約時，尚未列舉、取得或篩選本框任何新候選。開始讀取第 481–720 筆之前，必須另行記錄實際發布 commit／本文件 hash、有效先前暴露快照及啟動邊界；條件未完成不得啟動。固定方法本身不代表來源 readiness 或模型比較已完成。

本工作單位只準備資料與來源契約。新實驗 worker、候選生成、語義評分及付費模型呼叫上限均為 **0**。未來品質比較需另行事前封存，沿用八個必要 worker slots、零 spare，不在本輪啟動。

## 1. 固定且不補位的候選框

- `frame_id = p313-sec-q1-481-720-v1`
- `source_frame_policy = p313_481_720_v1`
- `selection_manifest.version = 3`，必須是嚴格整數。
- 固定原 SEC index URL：`https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/master.idx`。
- 必須使用已保留的原始 UTF-8 bytes，SHA-256：`0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f`，30,623,993 bytes。不得換成重新下載後內容不同的同名 index。

解析 `CIK|Company Name|Form Type|Date Filed|Filename`，只取 Form Type 恰為 `8-K`、申報日為 2025-01-01 至 2025-03-31（含首尾）的列。`record_id=Filename`；`source_url=https://www.sec.gov/Archives/ + Filename`；CIK 補為十位數字。沿用 `(published_date, source_url, record_id)` 遞增排序，只取排序後第 **481–720 筆，含首尾，共 240 列**。`8-K/A` 不作 anchor。

少於 720 筆、重複 filing、非法日期／路徑／欄位或原 index hash 不符即停止。第 1–240 與 241–480 筆的程式、frame IDs、方法文件、原始資料及結果保持原樣。不得跳過已暴露、來源取得失敗或難以建立任務的列，再由第 721 筆以後補滿。

這是有界 archival development 框，不是隨機或市場代表性樣本，也不證明模型預訓練未見。讀過但未入選的候選與相關來源仍記為暴露。

## 2. 先固定已知暴露與身分核對

新框的數字排除底表是 `next-exclusion-manifest-after-p309-sources.json`，SHA-256 `4f71c2dfc2633d4e6bef4b68f61255a332a6086a9d7eebf1b8492ccdecf68d9a`：678 個 issuer keys、561 個 event-family keys。不可退回 P309 選案當時的 461/340 表。底表保留已讀但未入選的來源，不以新的檔名或迭代序號恢復未見資格。

數字底表需與以下來源共同凍結：

| 來源 | SHA-256 | 核對用途 |
| --- | --- | --- |
| `post-preparation-observed-exposure.json` | `c09987f95d4e01d054ba7a437877d7d40201aebe380055655acc5a82a363270f` | P309 240 列的實際閱讀覆蓋、具名對手方與角色 |
| `prior-event-alias-index.json` | `abff064313a01cc987bb3cb658cd3ccee1d388383d38ed1816b436bb3fc4150a` | 原案例、舊 240 列、別名及事件／對手方記錄 |
| `e8-exposure-audit-v2.json` | `386c16def7b4bf06a89b747cf95ebe7ccc82495df6220aebac04e0820efbb7ac` | E8 的實際事件參與者與已有身分證據 |

在首次列舉本框 metadata 或讀取新候選內容之前，先核對上述底表以後是否已有其他真實來源暴露，並固定本輪的有效「先前暴露」快照與首次讀取邊界時間；若有追加，以可追溯紀錄與 union 形成新快照，保留底表原 bytes。只有沒有新增先前暴露時才沿用相同 hash。本輪 P313 準備過程才產生的閱讀暴露另存為後續輪次用的 inventory，不回填成排除本輪所有候選的先前暴露。若稍後取得的來源證據證明某身分或事件在這個首次讀取邊界之前就已暴露，仍須在模型輸出前保留版本及原因、修正先前暴露與資格、重新執行相同排序；不得以「快照已凍結」忽略已知重疊。這個邊界是準備作業的真實時間，與案例的歷史 cutoff 分別記錄。不得只憑名稱猜 CIK，也不得因字串未命中就宣稱未暴露。P310/P311 原六案及來源已在上述暴露底表內；P312 工程 fixtures 須與真實來源區分。

實際判 eligible 前，須核對 anchor 發行人、更名／別名、實際事件、主要交易對手方，以及與已保存第 1–480 筆的 accession／原文身分重複。不同 CIK 路徑可能是同 accession 或同原文，不因此構成新事件。名稱或角色只有暫定命中時保留其不確定性；未解的實質身分／事件歧義不得當作已通過排除。

已知限制仍保留：原七 payload 小封存與精確的舊 440-CIK 暫定表沒有恢復；已知暴露重建不等於全面的歷史／預訓練未見證明。原第一段 ordinal 20 的原文取得曾回 403，不能把其 metadata／失敗收據說成全文來源。

## 3. 來源取得範圍與有限預算

本輪預算只限**同一個已凍結來源框**，跨執行或排程續作不重置。每次實際取得都先記錄請求目的及預算，再保留成功或失敗。這些是邏輯取得嘗試數，不冒稱 HTTP redirect hops、模型 calls、成本或 token。

| 項目 | 固定上限與順序 |
| --- | --- |
| Anchor submission | 240 個固定 canonical `.txt` URLs；每 URL 最多 2 次邏輯取得嘗試（第一次＋一次運作重試），共最多 480 次 |
| 額外原始內容文件 | 全框最多 **120 個 distinct canonical documents**；每個 anchor 最多歸屬 4 個；每份最多 2 次取得嘗試，共最多 240 次 |
| 來源發現 metadata | 全框最多 **24 個 distinct metadata pages/index documents**；每份最多 2 次取得嘗試，共最多 48 次；只能用來定位下述明定文件，不新增候選 |
| 全部新網路取得 | 上述合計最多 **768 次邏輯取得嘗試**；沒有付費資料、額外付費模型、無限搜尋或上限重置 |

Anchor 原文已包含的 exhibits 屬同一 submission，解碼／抽取／渲染既有 bytes 不另算新下載。額外取得的圖像、附件、PDF 或官方內容均計入 120 份內容文件上限，不能以「只是圖片／附件」繞過預算。相同 canonical 文件全框只計一份，實際重試仍計取得嘗試；若由多個 anchor 使用，各 anchor 的四份上限都計入該文件。來源 URL 正規化與重導向另留紀錄，不將不同內容誤合併。

取得 anchor 可並行；額外內容文件與來源發現 metadata 的需求及預算保留都按 anchor ordinal 遞增處理，先前 ordinal 的必要性／保留處置完成後才分配下一筆。24 份 metadata 與 120 份內容配額皆不得按並行抓取完成先後分配。共用 metadata 由最早有具體用途的 anchor 保留一次；實際重試仍計嘗試。單一 anchor 的候選額外文件依以下順序、同類依 `(published_date, canonical_url)` 遞增：

0. 只有原文已見證的實質發行人、更名、事件或主要對手方歧義，才可優先取得直接解決該歧義的官方身分來源；仍計入同一每 anchor 四份與全框 120 份內容配額。沒有這種歧義就沒有第 0 類請求。
1. Anchor 明確連結或 incorporated-by-reference 的事件核心合約／公告。
2. 同發行人在 cutoff 前最近一份 10-Q，以及有必要時最近一份 10-K，僅作該 anchor 研究前提的基準；最近版本由官方 index／申報 metadata 決定。
3. Anchor 或上述一份已取得核心文件明確引用的前期事件／比較文件；最多追一層引用，不繼續遞迴擴張。
4. 初始披露明確預告、且落在下述已固定 horizon 的同事件官方發布；不能用結果發布後才知道的日期構造等待選項。

在保留配額之前，先用當時已知且有來源的 publication date 排序；日期尚未知者使用排序 sentinel `9999-12-31`（排在所有已知日期之後），同日／同 sentinel 再按 canonical URL。保留後若取得結果揭示日期，不回頭重排已保留名額；收據另記實際日期。相同文件若有多用途，以最早適用類別保留一次並記全部用途。

同類來源只取得對資格、目標、必要證據或身分核對有具體用途者，先記用途再取得。只有經原文見證的更名／事件／對手方身分問題可使用同一內容預算取得官方身分來源。一般搜尋結果、新聞二手摘要、與事件沒有具體引用關係的相似「好題」不屬允許來源。最近季報／年報的官方 metadata 查找是明示的有限例外，不允許開放式題目搜尋。

配額耗盡或連續兩次取得失敗後，保留「本有限來源範圍內未取得／未釐清」處置。不得把它寫成文件不存在、經濟命題被否證或已完成內容閱讀。若必要來源、時間或身分仍不能建立，該列不能合格；若影響六案配額或排序身分仍未解，readiness 不通過。不得改用框外案例或加開同名子工作單位取回預算。

## 4. 240 列完整處置與來源閱讀覆蓋

240 列全部保留 metadata、取得嘗試、處置、分層、event key、納排理由及是否入選。已由可靠 CIK／同事件證據排除者可明記 `metadata_only_known_exposure_exclusion`，不能宣稱其全文已篩選。其餘要判斷內容資格的列，須讀完實際抽取出的 primary 8-K，並逐一記錄相關 exhibit 的閱讀範圍；若只有節錄、OCR、圖片或內容無法讀取，明記缺漏及其是否阻擋判定。

每份使用的原文保存：canonical／實際 URL、來源標題、form/document type、原始取得時間與 HTTP 結果、raw bytes hash、document 邊界與 hash、抽取方式及版本、canonical text hash、字元數、實際閱讀區間。每份提供給模型的摘錄另保存 exact quote bytes/hash、對應文件、zero-based end-exclusive spans、span hashes、拼接順序及 joiner／omission marker；非連續摘錄不能冒稱連續全文。圖片需要實際視讀或適當抽取收據；空的 HTML text 不等於文件沒有內容。

metadata-only、完整 primary-text read、部分 exhibit read 與完整相關材料 read 分別報數。240 列處置完整不等於 240 份所有附件都完整讀完。準備時看到的所有新增來源、未入選列、具名角色與新事件都寫入後續暴露紀錄。

## 5. 分層、資格與固定選取

分層依輸入任務結構，重疊採 **availability → transmission → mechanism**，不依預期 Hypogen 優勢、Astra 回答、模型分數或哪一種案例比較容易過門檻。

| stratum | 必要結構 | 配額 |
| --- | --- | ---: |
| availability | 披露有具體未來安排、延後或可得性界線，使現在查證與合理等待／停止有實際取捨；一般未知不足以成立 | 2 |
| transmission | 事件須經主體、業務、指標或期間傳導才影響研究結果；至少兩個不同原始文件能查不同必要前提；只查交易是否完成不足 | 2 |
| mechanism | 觀測至少有兩個合理且來源支持其可能性的解釋，至少兩個不同可行原始查核能區分；不屬前兩層 | 2 |

合格案須有同一研究問題、實質研究命題空間、可重建時間與來源範圍、可在兩次 check/wait 預算內裁定的共同 targets，以及可誠實固定 Q/D 適用性。沒有可比基準或結果尚未發表，不自動排除；可能正確 unresolved、合理零候選或 stop，須依原始任務單獨判斷。不能只因希望每案生成假說就把研究計畫、問題或恆等式改名為可否證假說。

按 `(stratum_order, published_date, source_url, record_id)` 處理全框。對同 issuer 或同實際 event 的重複代表，保留最早原本合格者，其後重複明記排除；真正無法通過來源資格的較早列，不只因日期較早就阻止後續獨立合格列。所有身分與事件去重判定在選取前完成，保留理由及來源。

各層依上述順序取前兩筆 eligible，得到**恰好六案**及固定順序 `case_ids`。現有真實資料 prepare 契約要求六案；「最多六案」不是允許事後縮成四／五案。超過配額但合格的列仍保留，`case_id=null`。任一層不足兩個 distinct issuer/event，就記不足，保持 pending／blocked。

可以在任何模型輸出前，因可追溯來源錯誤修正資格並依同一固定規則重建選取；修正前後檔案與理由全部保留。任何生成／評分輸出出現後，不可換案、改層、重寫參照、移動分母或重抽以改善結果。

## 6. 時間、兩次行動與共同可見資訊

每案初始 cutoff 固定為 anchor 申報日 **23:59:59 UTC**，屬保守日界代理；若原文日期／timestamp 與申報 metadata 衝突，先處理或明記阻擋，不能悄悄選有利時間。初始證據只能包含 cutoff 前已公開材料，且至少一份的 source URL 必須逐字等於入選 anchor canonical `.txt` URL。

每案研究／分析者覆核時間窗統一固定為 **`horizon_end = initial_cutoff + timedelta(days=90)`**，以 aware UTC datetime 計算並保留 `23:59:59 UTC` 的時分秒，不依是否有精確公告而縮成同日。這是事前工程選擇，不是最佳預測期間的實證主張。`review_by` 是分析者覆核日；native scenario 日期規則允許從 cutoff 日期到 horizon 日期（含首尾），它不是公司承諾的發布日，也不代表該日一定取得結果。相同時間窗提供給兩臂；沒有結果時仍可保留 unresolved。

研究 horizon 與可執行的 wait 必須分開。只有初始已取得證據明確預告具體日，且導出的 `checkpoint_at = announced_for + 1 calendar day at 12:00 UTC` 滿足 **`current_cutoff < checkpoint_at <= fixed_horizon_end`**，才可使用既有 dated-wait 路徑。公告日若剛好是 horizon 日期，次日 checkpoint 已越界，不能放行或為它延長 horizon。只有月份／季度／半年的模糊安排不自動改成某個確切發布日。horizon 不得由後來結果何時實際出現推導。

沒有合格 wait binding 的案例維持 check-only：兩次查核及最終更新的可見時鐘均留在 initial cutoff，只提供當時已公開的原始來源。延長研究 horizon 不自動推進時鐘、不新增未公告發布日，也不讓 cutoff 後的來源變成可查。既有 native `_options` 依 `available_at <= session.cutoff` 過濾 check；只有合格 wait 才改時鐘，wait 後仍依原實際可得時間判斷來源。

實際來源的 `published_at`、保守 publication-proxy `available_at` 與本次真實 `retrieved_at` 分別保存；不回填假的歷史取得時間。來源晚於當時 cutoff，不能因資料作者已下載就先給生成臂。wait 只改時鐘，不給證據；查證動作另佔一次額度。每案每臂總共最多兩次 check/wait，stage 0 與 stage 1 各至多一次；stage 2 只作最終更新與 stop。stop 不產生新資料。

每個 check 代表同一原始文件的一次查核，回傳事前選定的全部相關 excerpt；不將同文件拆成多次 check 增加人工成本。所有 case-specific action menu、availability、等待 binding 與預定回傳在輸出前固定，兩臂完全相同。各案 check 數、wait 數及可行路徑照實描述；不為宣稱選題優勢而塞入無關查核，也不把選項數少於／等於預算的資料說成測得稀缺查證下的選擇能力。

## 7. 逐 target 參照、範圍與 Q/D 適用性

在輸出前固定共同研究問題、`task_targets`、`task_reference`、case notes 與 `review_eligibility`。共同目標獨立於未來生成的候選，不複製某臂候選作答案。每個 target 的私有作者說明至少包含：

- 主體／業務、指標／單位、期間、比較基準及所需結論強度。
- 每份支持、反駁或範圍限制來源及其 exact span；來源支持到哪一步、仍未支持哪一步。
- 參照 status（supported／ruled_out／unresolved）的有界理由；區分計畫、政策、條件權利與已發生結果。
- 每個 required evidence ID 為何是必要證據；避免把重複／非必要來源無差別加入 AND 型機械規則。若一份來源已足以支持該主張與必要範圍，就不能只因其他來源也讀過而要求其 ID。
- 任何已知等價替代引用與選定固定集合的理由；目前 scorer 不支援任意 OR 型 gold 集合，因此無法表達的必要語義先在準備階段解決或阻擋，不靠事後放寬。
- 所需資料在共同兩次行動與已公告 checkpoint 內的實際可達路徑；無法到達必需來源會阻擋 readiness，不能悄悄把 reference 改成可過關答案。

reference status 是給定來源範圍下的證據狀態，不是全知的現實真相。缺資料不等於反駁。必要引用 ID 命中只代表契約中的引用覆蓋，不證明語義正確；原評審對 scope／錯誤的角色仍保留。新參照的來源說明不改寫 P310 或其他舊結果。

每案事前固定 `quality_required`／`question_required` 及來源理由；Q 與 D 的 required 集合各須非空，實際大小不沿用舊六案數字。合理零候選或合理停止的案例仍可合格並留在共同目標、錯誤、交付與行動分母；不得因其可能產生 NA 而為分數排除。適用性歧義由分離來源內容覆核處理，不能先看輸出再挑分母。品質零候選維持 NA，不以零或滿分代填；合理 stop 的 D 仍依原規約處理。

## 8. 新 validator、路由與封存要求

擬新增 `benchmarks/fresh_generation_selection_481_720.py` 及本方法文件。公開 validator 必須嚴格固定原 index hash、481–720 邊界及 240 列，不提供忽略 hash／自選窗口旗標；pure helpers 僅供 fabricated unit fixtures。Manifest 頂層欄位沿用原集合，只有嚴格 `version=3`、新 frame ID、此方法文件 hash 及新 records／資料／暴露快照屬本版本。

`fresh_generation_trial.py` 僅在 explicit `source_frame_policy=p313_481_720_v1` 時路由新 validator，並精確封存新 module／本文件；原 `original` 與 `p309_next240_v1` 路由、方法與依賴清單保留。load/resume 重新核對 policy、依賴 inventory、方法 bytes、index、selection、exposure、資料與可達性，不能換框。來源框名稱、選案紀錄與暴露映射不新增到生成／匿名評審 packet。生成臂不得看私有 reference 或 Q/D eligibility；評審仍依既有契約取得有標記的固定 reference，來源框路由不改這份評審內容。

必要工程驗證含：481／720 邊界、與前 480 不重疊、錯誤 index/hash/quarter/duplicate/incomplete 拒絕、完整 ledger／排序／first eligible／配額／暴露／case source 綁定、strict versions、舊路由不變、新路由 hash、seal tampering、fixture 無法宣稱 real selection、相同 fixture 的 source-frame 切換不改變生成與評審 request bytes。這些測試不是來源語義或模型品質證據。

## 9. 完成門檻、保存與後續比較界線

readiness 需要：240 列可審查處置；六案符合分層及 distinct 身分／事件；已知暴露與必要對手方／別名檢查；原始取得及逐 target 來源／範圍說明；共同任務／reference／Q/D 適用性；兩次行動可達性；分離來源內容覆核；新路由必要測試；已提交且乾淨的實作／方法；零 dispatch 的真實 native prepare；全部私有材料保存後實際讀回核對。未知或缺件保持可見，不填造成功 hash 或分數。

分離的同模型內容覆核不等於獨立外部真值，mechanical checks 也不等於正確性證明。actual provider snapshot、calls、tokens、cost、latency 等無實際收據者保持 null；來源準備不提高未改善計數、不構成成功或正式確認。

後續完整比較另立 protocol，固定候選政策與強直接 Astra、同樣新六案／來源／三階段／兩次行動／輸出上限，六份生成／更新加兩份匿名評審，八個必要 slots、零 spare。失敗與重試同樣消耗原八次額度；不能把後續排程當預算重置。仍要求每輪 Q 差至少 +0.5/12、D 差至少 +0.5/8、嚴格 ΔR>0 及原守門，不降低門檻、不開事後天花板例外。

本輪前瞻修正把研究／覆核時間窗與等待可得性分開。這是新 cohort 的共同 benchmark 條件，兩臂都採同一 90 日 horizon；不修改原 candidate filter、scorer 或 P309/P310 歷史資料。未來對照評估的是新政策在這個事前修正的共同條件下相對強直接 Astra 的表現。若與 P310 數字比較，差異同時涉及新 cohort、新政策與 horizon 設定，不能隔離歸因為 suffix 或政策單一成分。P311 已驗證兩案在原 raw stage 0 即為零候選，不能宣稱它們是日期 filter 刪除造成。

本方法提交時沒有新 cohort、模型分數、正式確認、production 啟用或勝過 Astra 的主張。發布只含方法、工程、數量與 hash；原始案例身分、內容、source excerpts、私有選案／參照、回答及評審映射保持私有。
