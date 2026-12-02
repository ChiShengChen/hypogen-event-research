# P3-02 事前來源框架與選案規則

日期：2026-12-03（Asia/Taipei）。`source_frame_id = fresh-generation-20261203`。

**目前只有選取規約；尚未取得完整索引快照、篩選 240 筆資料或組好六案。** 這些工作、來源裁定及選案收據完成前，live pilot 不可啟動。開啟官方索引目錄不等於下載索引、完成篩選或取得研究案例。

## 1. 固定候選來源

來源是 [SEC 2025 Q1 master.idx](https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/master.idx)，對應申報日 **2025-01-01 至 2025-03-31，含首尾**。官方[索引說明](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)及[季度目錄](https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/)已核對。索引提供表格、CIK、申報日及檔案路徑；它可能因更正而重建，所以另封存實際取得的 UTF-8 `master.idx` 與 SHA-256，不只記網址。

候選全集採以下固定程序：

1. 解析 `CIK|Company Name|Form Type|Date Filed|Filename` 資料列，取指定日期內、Form Type **恰為 `8-K`** 的紀錄；`8-K/A` 不作本次 anchor。
2. 定義 `record_id = Filename`，`source_url = https://www.sec.gov/Archives/ + Filename`，`issuer_key` 為補足十位的 CIK。
3. 按 `(Date Filed, source_url, record_id)` 遞增排序，取**前 240 筆**作固定候選前綴。索引若不足 240 筆，記錄實際不足並停止準備，不用其他季度補數。
4. 完整閱讀、分類與記錄這 240 筆的納入／排除，才從各層選案例。不能先跑 Astra、只記合格案，或在看到兩臂滿分後替換。

這是有界開發框架，不是市場代表性樣本、隨機抽樣或未見確認集。已讀過的候選及其事件暴露應保留紀錄；未入選不會因此恢復成未見資料。未來如確需修改候選前綴或時間窗，須在任何本試驗模型輸出前另立框架版本與理由，不能靜默擴大同一封存。

## 2. 三種任務結構與重疊優先序

先依原始材料判定事件的主要研究難點，重疊時固定採 **availability → transmission → mechanism**，不能按預期哪個系統較會答而分層。完全不符者的 `stratum` 為 null。

| stratum | 納入所需的具體結構 | 每層配額 |
| --- | --- | ---: |
| availability | 原始披露含明確的未來發布安排、披露延後或可得性限制，使合理等待／停止與現在查證有實際取捨；一般「仍有未知」不足以歸此層 | 2 |
| transmission | 研究問題涉及事件如何經公司、業務、指標或期間傳導至結果；單看交易／公告是否完成不足以回答，且至少兩個不同的真實文件查核能處理不同必要前提 | 2 |
| mechanism | 初始營運觀測可由至少兩個合理機制解釋，存在至少兩個不同且可行的真實查核來源；不屬上述兩層，且不是把已完成狀態換個說法 | 2 |

三層都須有共同研究問題及可在預定來源範圍內裁定的任務目標。條件機制可以仍未證實，但不能只為湊滿名額而杜撰替代解釋。每個入選發行人與實際事件群組只能出現一次；同一交易的不同當事方、修訂公告或後續交割不能偽裝成獨立事件。

## 3. 事前排除與排序

先建立私有 `exclusion-manifest.json`：

```json
{"version":1,"issuer_keys":[],"event_family_keys":[]}
```

實際內容須彙整本系列已讀或評測的發行人及事件，包括舊 E1／E5、P1、P2、P2b、P3-01 與相關私有封存；空陣列示意不是宣稱沒有既有暴露。使用 CIK 及可追蹤的事件群組鍵，核對更名、別名與同事件對手方。缺少舊封存或無法確認暴露範圍時，不能自行宣稱排除完整，先保持準備未完成。

每筆候選都記錄分層、是否 eligible 及具體理由。至少排除：既有暴露發行人／事件、資料或口徑不足以建立共同任務、只有重述公告的問題、沒有合理的新假說研究空間、不可重建來源日期、不可取得必要原文、或沒有可誠實評估的適用分母。已知合理未決或合理停止本身不是排除理由。

紀錄序列按 `(stratum_order, published_date, source_url, record_id)` 排序，其中順序為 availability、transmission、mechanism、null。重複發行人／事件依這個固定順序處理，保存排除理由，不能用有利模型輸出選代表案。各層**前兩筆 eligible** 被選入，依上述順序形成 `case_ids`；之後合格但超過配額的紀錄仍保存，`case_id=null` 並說明未選原因。null 分層只能 `eligible=false`、`case_id=null`。

任何一層不足兩案，都保持 live pending。不得補入本框架外的「好題」、省略失敗層或改成四案後沿用同一六案協議。

## 4. 來源單位、時間與等待

Anchor 是候選 8-K。入選紀錄的 canonical SEC filing `.txt` URL 必須逐字對應該案至少一份初始證據；同案另可加入原始 HTML 或 exhibit 來源。私有 `case_notes[case_id]` 須記錄並對應 `selection_record_id`、`issuer_key`、`event_family_key`，使六案確實綁到入選紀錄，而不是只複用同一組 case IDs。這種字面綁定不認證公司／事件語義身分。

後續證據可來自同事件相關的 SEC 文件或發行人官方原始公告，須保存 URL、發布日、真實本次取得時間、短摘錄及摘錄 hash。資料作者在生成前固定每案的 cutoff、研究期間、行動選單、來源範圍與不能回答的部分，不能依模型結果調整。

同一份原始文件的一次查證應提供本案預定使用的全部相關摘錄，不把同頁的範圍與時程拆成兩次行動增加人為成本。摘要、來源數、摘錄數或不同段落不增加案例分母。來源節錄有限，不能宣稱完整文件或開放網路已被窮盡。

歷史 `available_at` 是明示的 publication proxy，實際 `retrieved_at` 是本次真正取得時間；兩者分開，不能回填假的歷史取得收據。待查來源尚未取得，不是不存在或已被否證。

等待須有當時本臂已取得的公告作為 `wait_bindings` 依據：`action_id`、`announcement_evidence_id`、`announced_for`、`announcement_quote`。系統從已公告日導出固定保守查核時點：**次日 12:00 UTC**。wait 選項顯示 `checkpoint_at`，不暴露結果後來實際何時可得。

wait 只把時鐘移到這個已知查核時點，然後恢復來源的實際可得狀態；若發布延後或缺失，不提供新證據，也不假裝產生可讀選項。改變未公開的實際發布時間不能改變初始等待時點。軟體可檢查引用字串與日期關係，但仍須由來源核對確認公告真的支持該發布安排，不能僅因字串存在就認證其語義。

## 5. 共同任務參照與適用性

在模型輸出前固定 `task_targets`、`task_reference` 及 `review_eligibility`。目標應對應同一研究問題，不能只是後來生成的某臂假說換成標準答案。

參考 status 是**本案有界資料下的證據狀態**，不是全知的現實真相。supported／ruled_out 的參考需要示範至少一條在兩次行動及已公告時程內可取得必要證據的路徑；不可達的必要參考會阻擋 live readiness，不能默默重寫答案以符合額度。unresolved 只有在原任務措辭與事前來源核對本來就支持「目前無法識別」時才合理。

每案 `review_eligibility` 包含 `quality_required`、`question_required` 及各自理由。兩個 required 集合都必須非空。若資料作者或獨立工程覆核無法同意標籤與理由，先修正協議／任務或記錄無法準備，不開封模型答案後再選擇分母。

## 6. 私有選案收據與程式界線

實際 prepare 需保存下列三份私有材料，synthetic fixture 模式不冒充它們：

- `selection-manifest.json`：固定框架與六案，包含全部 240 筆篩選紀錄。
- 原始 UTF-8 `master.idx`：實際索引快照。
- `exclusion-manifest.json`：已知暴露發行人與事件排除鍵。

選案清單的必要頂層資訊為：`version`、`frame_id`、本文件的 `source_frame_sha256`、有序 `case_ids`、`output_blind=true`、`index_snapshot`（`url`、`retrieved_at`、`sha256`）、`eligibility_exclusion_manifest_sha256` 及 `records`。每筆 record 包含 `record_id`、`stratum`、`source_url`、`published_date`、`issuer_key`、`event_family_key`、`eligible`、`reason`、`case_id`。

程式核對文件 hash、索引固定前綴的紀錄身分、排序、配額、ID、排除鍵與相同案例集合。這些檢查不能證明事件分類、共同任務參照或排除表的語義完整性，也不能認證資料作者真的沒有受到既有結果影響。需保留可覆核的來源與理由，不以 `output_blind=true` 自我聲明替代獨立裁定。

## 7. 目前準備狀態

本版已固定來源 URL、季度、表格類型、240 筆前綴、分層、排序及配額；官方說明與季度目錄已開啟核對。實際索引快照、暴露排除表、240 筆逐項審查、六案證據包、可達參照與適用性裁定均尚未完成。缺件保持可見，不填造 hash、選案成功數、模型分數或獨立裁定。
