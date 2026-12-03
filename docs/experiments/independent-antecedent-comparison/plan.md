# P3-10：獨立前件政策的事前開發比較協議

本文件在任何 P3-10 生成或評審輸出前固定六案配對比較方法。P3-09 已經來源覆核、原生準備、私有保存與實際讀回驗證，並由 PR #21 合併為 `096aab93f836f752a91c00ef7dcf8244d563efb9`。本輪沿用該完成態資料；原始 bytes、normalized canonical digest、來源／暴露／保存收據及固定分母由 protocol 與外部 execution seal 共同綁定。公開方法時尚未啟動實驗；第一個 dispatch 前仍必須完成新 trial、外部 launch seal、分離啟動前覆核及持久讀回，不能把本文當成已生成或已評分的證據。

## 研究問題與界限

在 P3-09 依固定來源框與輸入條件選定的六個 archival development 案例、共同研究時點、可得來源和兩步查證預算內，啟用 `independent_antecedents_v1` 的 Hypogen，能否相對強直接 Astra 同時改善初始假說品質、第一問深度與共同目標完成，並守住原逐案控制？本輪評估既有 Hypogen 加該政策的整體配對表現；沒有第三個原政策 Hypogen 臂，不能單靠本輪識別政策 suffix 的獨立因果效果。跨輪案例與版本不同，歷史結果也不能充當本輪配對控制。[IA](../independent-antecedent-policy/formulas.md)；[FG](../fresh-generation-check/formulas.md)。

六案完全沿用 P3-09 最終封存資料，不因本輪任何答案、分數或直接臂表現重抽、換案、改共同題目、目標、參考答案、時點、證據、行動或 Q/D 適用性。兩臂共用 `source_frame_policy=p309_next240_v1`，不新增 anchor。P3-09 的已知歷史暴露及身分核對限制須隨最終輸入保留；新來源框、來源作者與 fresh worker 均不證明未曾進入模型預訓練，亦不構成正式未見確認樣本。[P3-09 來源規約](../independent-antecedent-source-preflight/source-selection.md)。

## 固定方法與共同機會

使用已合併原生 runner 與 sealed handoff，明確指定 `action_contract_version=2`、`generation_policy=independent_antecedents_v1`、`source_frame_policy=p309_next240_v1`。政策只由既有程式在 Hypogen stage 0 原指令末端加入已凍結 suffix；不在共同模板重複加入。直接臂在相同資料與歷史下沿用既有完整請求；兩臂有相同來源、任務、三個生成階段、最多三個初始候選、兩次 ask/wait 機會及字數上限。沒有新增 response fields、自評、模型通道、語義過濾、候選刪改、rubric 或 scorer。[P3-08 政策](../independent-antecedent-policy/policy.md)；[AC](../action-contract/formulas.md)。

每個生成與匿名評審 request 都要求同一 `gpt-6.2-astra`，使用全新 worker、`fork_turns="none"`，reasoning effort 不另設 override、沿用父層設定。實際 snapshot、effort 配置與 provider 用量若未被平台觀測，維持 null；相同請求名稱、worker 數及輸出上限不等於已證明等算力。兩臂和兩評審使用同一份既有 P3-07 精確模板，只替換字面技術路徑、外部 seal、字元數及回應路徑。[交付契約](worker-delivery.md)。

## 八次啟動與失敗

三階段乘兩臂需六次生成啟動，匿名順序／反序兩輪需兩次評審啟動。總上限八次，包含實際失敗與任何格式／運作重試；最多兩次格式／運作重試只是上限內的限制，沒有額外重試額度，語義重試為零。此完整設計本來就需要八個成功 request；任何已消耗而失敗的 slot 使完整比較至少需要九次，必須停止新 dispatch，不為補完提高上限或另開一輪取回額度。保留已啟動 worker 的完成或失敗與全部原始資料。[SH-5](../sealed-worker-handoff/formulas.md)。

登記數與實際觀測啟動數分開報告；native registration 即使之後準備或 spawn 失敗，仍占 native 上限。控制器不自行啟動 worker。每次登記前檢查當前 ledger、實際 spawn 與可信 terminal 觀測、待完成 request 及最小完整交付所需 slots。任何缺少 spawn 收據、明示 unknown，或缺少已登記 worker 的可信 terminal 收據，都阻擋下一個 prepare/register；不把缺收據推定為尚未啟動。已知 failed／cancelled／not_started 立即在只讀預算中列 nonviable，不等待 native failure 才停止新登記。合法格式但違反 v2 行動選單的回答按原生 action receipt 收取成本，不自動當成 delivery failure 或重試理由。[AC-2/3](../action-contract/formulas.md)。

## 封存與交付順序

1. P3-09 完成分離來源／scope 審查、機械可達性、持久保存及合併。Root 核對最終 dataset bytes 與 canonical digest、selection/index/exclusion、來源與暴露收據、Q/D 固定分母及全部必要前提。未解限制仍須寫入準備結論，不能以 hash 代替語義裁定。
2. 在第一個模型輸出前，封存本輪公開方法提交、全部 native runtime/方法依賴、handoff helper、模板、controller、launch plan、最終 P3-09 inputs、native trial/stage-0 seals 與兩個 stage-0 request hash。方法提交必須包含已合併 P3-09 來源驗證器。公開方法提交的實際 commit/tree、隨後建立的 trial 與啟動 binding 寫入外部私有 execution seal，避免把 commit 雜湊寫入其自身檔案；任何未解 binding 均不得啟動。
3. 每個 request 先 native register，再以原 helper 建立單一 dispatch-bound job；保存 out-of-band expected seal 與完整 message binding 後，root 才能依已封存設定啟動 fresh worker。每階段固定依序為 direct Astra、Hypogen；兩個 review 依序為 review-1、review-2。**第一位 worker 已有可信 terminal 觀測，才可 prepare/register 第二位。** 第一位尚可能使用 reader 時，不增加 dispatch 檔案；缺失或矛盾觀測一律停止。這是外層交付時序修正，沒有新增 journal 或 native atomic-write 變更。
4. 兩份 stage packets 已在第一位啟動前封存；等待第一位結束不 ingest，也不把其答案、分數或內容交給第二位。兩個已登記 workers 均有可信 terminal 觀測後才 ingest/fail/advance。第一位已知失敗時，第二位不得再登記；保留單位真實結果，經明示 partial-pair 程序停止為不完整，不製造 partner 或收據。兩臂都 accepted 才由原生 runner 封存下一階段。六份生成全 accepted 後，一次凍結兩個匿名評審 packet 及私有 mappings，再依上述順序啟動評審。
5. 接受只使用固定 response path 的原始 UTF-8 bytes；不修復、不補欄位、不換路徑、不重繪答案。原生已完整記錄且狀態一致的 schema／contract rejection 可以原樣保留；任何 I/O 錯誤、accepted response/event/rating/result 的部分寫入或其他不明 mutation 結果，立即保留原檔、停止後續修改並核對實際狀態，不由 exception handler 補寫 failure，也不繼續修改另一份結果。兩輪完成後才產生私有 native derived report；公開另取經審查的 aggregate projection，不能直接公開含 case IDs 的 native summary。所有失敗、缺件及無法比較均保留。封存 readback/replay 與公開資料隱私檢查分開完成。[P3-07 方法](../sealed-handoff-comparison/plan.md)；[P3-06 完整性](../sealed-worker-handoff/formulas.md)。

## 事前主要量與守門

沿用 [FG-1 至 FG-8](../fresh-generation-check/formulas.md)、[AC-1 至 AC-4](../action-contract/formulas.md) 及 [IA-4](../independent-antecedent-policy/formulas.md)。Q 是所有初始公開候選六軸分數的平均，D 是第一個 accepted stage-0 ask/wait 的四軸分數；零候選或 stop 仍依原規則為 NA。Q/D 分母依最終 P3-09 任務適用性事前固定，不取事後 complete-case 子集，required 缺值使主差值不可估、不能通過。全部六案另外列入完成、行動及錯誤守門。

兩輪匿名評審**各自**必須同時達到 ΔQ ≥ 0.5（0–12 量尺）、ΔD ≥ 0.5（0–8 量尺）、ΔR@2 > 0、所有 FG 逐案 nonregression/major-error guards、v2 逐案 invalid-action 不退步且 Hypogen 全階段 invalid-action 合計為零。這裡的 ΔQ、ΔD 是原始分數差，0.5 不是除以量尺上限後的門檻。沒有事前或事後天花板例外；若直接臂六案全完成而 ΔR 不能嚴格增加，仍不通過。不得平均兩輪掩蓋其中一輪失敗。[本輪公式](formulas.md)。

## 可聲稱與不可聲稱

已從 P3-09 最終資料推導：六案皆為 Q/D required，共 16 個 task targets、18 份 evidence receipts；一案有一個、五案有兩個 substantive check 選項，每案最多兩次行動，wait bindings 為零。資料 byte hash、canonical digest 與此 aggregate action profile 記入 protocol，並在外部 execution seal 再核對。本 cohort 不測試「有用 check 選項多於預算」時的選擇優勢，也不測試 dated-wait 優勢；取得完整可達證據後的共同目標 R 可能有結構性天花板。這是結果前聲明的設計範圍，不能拿來改 ΔR > 0 或新增天花板例外。

這是最多六案的開發比較，case 為統計單位；候選、目標及重複同模型評審不能擴大樣本數。同模型匿名評審不是獨立真值，來源匹配與 mechanical reference reachability 也不是已驗證經濟因果。合理保留 unresolved 可以是正確決策，不能把其改稱取得新的支持證據。wait 只改變時鐘，不提供 evidence；需要未來資料的題目仍須在兩次行動內實際 check。[FG](../fresh-generation-check/formulas.md)；[自主驗收](../autonomous-iteration/acceptance.md)。

本輪 `formal_confirmation_attempt=false`、`confirmation_ready=false`、`scoped_success=false`。即使小樣本 pilot gate 通過，也不足以宣告自主成功停止。完整八份 delivery 未通過所需值／效果／守門時，既有 complete non-improvement counter 從 4 增加 1；不完整 delivery 另列，不清除歷史。正式確認仍另需抽樣／群聚與 power 設計、獨立來源真值、有效區間與預分配錯誤額度、完整實際資源收據。[自主 runbook](../autonomous-iteration/runbook.md)。

## 公開範圍與啟動條件

公開文件僅含方法、公式、程式引用、衍生統計及完整性 hash；真實案例身分、問題、引文、來源 packet、原始回答、逐條評審理由及 mappings 留私有。資料與分母已固定；只有實際公開方法 commit/tree、原生 trial/stage seals、完整九類輸入、控制器／模板／launch-plan hashes、分離覆核與私有保存均核對完成後，外部 execution seal 才能標為可執行。所有準備與首次啟動分開記錄，缺少任一必要 binding 即停止。
