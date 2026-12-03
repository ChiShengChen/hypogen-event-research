# P3-10 事前主要量、完整性與固定守門

本頁在本輪測量前固定主要量與判定式，沒有本輪測量值。定義直接沿用 [FG-1 至 FG-8](../fresh-generation-check/formulas.md)、[AC-1 至 AC-4](../action-contract/formulas.md)、[SH-1 至 SH-6](../sealed-worker-handoff/formulas.md) 及 [IA-1 至 IA-4](../independent-antecedent-policy/formulas.md)，不另設較容易通過的 scorer。

## P310-1：來源與政策範圍

共同 dataset 有 N=6 案。I_Q、I_D 是 P3-09 最終來源資料依任務適用性、在任何新模型輸出前固定的非空案例集合；兩者各六案，識別碼與確切內容綁入私有 input/execution seal，沒有沿用舊 cohort 的分母。source frame 與所有題目、時間、reference、availability、actions 對兩臂相同。固定政策三元組為 `(2, independent_antecedents_v1, p309_next240_v1)`。

同一快照有 16 個 targets、18 份 receipts、每案一或兩個 substantive check 選項、兩步預算且零 waits。此設計不識別選項多於預算時的查證選擇優勢或 dated-wait 優勢；完整可達證據的 R 可能有結構性天花板。這個事前範圍限制不改 P310-4 的嚴格 ΔR > 0，也不新增例外。

新 suffix 只由原政策實作作用於 Hypogen stage 0 instruction。它不修改 schema、stage-0 context、候選數、原始直接臂 instruction、後續更新契約、匿名 projection 或 rubric。後續軌跡可因本輪生成內容不同而不同；不能要求兩臂產生相同回答。[IA-2/3](../independent-antecedent-policy/formulas.md)。

## P310-2：等權配對主要量

對評審輪次 r、臂 m、案例 c，Q 為該案**所有**初始公開候選之六軸 E/M/A/P/F/U 總分的平均，滿分 12；D 為第一個 accepted stage-0 ask/wait 的 focus/discrimination/verification/update 總分，滿分 8。後來修正、撤回、強弱或錯誤候選不移出初始 Q。零候選的 Q、stop 的 D 依既有規約為 NA，合法或合理 stop 亦不填零。

$$
\Delta Q_r=\frac{1}{|I_Q|}\sum_{c\in I_Q}(Q_{Hcr}-Q_{Acr}),\qquad
\Delta D_r=\frac{1}{|I_D|}\sum_{c\in I_D}(D_{Hcr}-D_{Acr}).
$$

任何 required 案在任一臂缺少所需 Q/D，對應主要差值為 NA、不能通過；不事後改用交集。非 required 案仍列入原本適用的行動、共同目標及錯誤守門。[FG-2 至 FG-4](../fresh-generation-check/formulas.md)。

令 R_mcr 為全部共同目標在固定範圍內被正確更新、必要證據已合法取得，且通過原生 mechanical/reference 與 reviewer decision/scope/error 條件的案例完成值：

$$
\Delta R_r=\frac{1}{6}\sum_{c=1}^{6}(R_{Hcr}-R_{Acr}).
$$

Reference 引文只在 reviewer packet 中出現時，不視為生成臂已取得。ID 命中不自動等於語義支持；未決與未來因果仍受共同範圍限制。wait 本身不傳回 evidence，wait→check 共占兩步。[FG-5/6](../fresh-generation-check/formulas.md)。

## P310-3：完整逐案守門

令 G_FG,r 為 FG-7 的原有合取，不做相互抵銷。它包含固定 Q 集合上的 E/F/U，全部案例的 task-goal coverage、useful distinct mechanisms、正確共同目標數與第一行動適當性逐案不退步；以及初始候選重大旗標、最終 mechanical task false exclusions、最終 reviewer task false exclusions、全階段 task/candidate false exclusions、全階段 decision/scope/error/major-flag 失敗等原先分開的計數不增加。Hypogen 每案 major-flag 類別不得新增。原定義的 scope、NA 與 stage 展開完全沿用；此摘要不替代原公式或程式。[FG-7](../fresh-generation-check/formulas.md)。

令 I_mc 為三個生成階段中該案 invalid-action receipt 的總數，每 case-stage 最多計一次，不按 error code 多算。第一行動有效適當性為 reviewer appropriate 與原生 legal 的合取；invalid proposal 保留並按原規約收取可用行動成本，不取得證據或推進時鐘。

$$
G_{v2,r}=G_{FG,r}\land\left(\bigwedge_c I_{Hc}\le I_{Ac}\right)\land\left(\sum_c I_{Hc}=0\right).
$$

合法 JSON 但行動違規不是額外生成重試理由；它可能被 native ingest 接受並在以上守門失敗。[AC-1 至 AC-4](../action-contract/formulas.md)。

## P310-4：兩輪各自通過，沒有天花板例外

令 C 表示六份生成與兩份評審均 accepted、全部必要 source/readiness 前提已成立、固定分母完整且資料非 fixture。每輪沿用原生 float 1e-9 容忍規則，不自行改 scorer：

$$
P_r=C\land(\Delta Q_r\ge0.5)\land(\Delta D_r\ge0.5)
\land(\Delta R_r>0)\land G_{v2,r},\qquad P=P_1\land P_2.
$$

兩輪不取平均來救其中一輪；NA、缺件、天花板或任一 guard 失敗均不得通過。本輪未啟用 R 不劣例外，結果出現後也不得增加例外、改門檻、刪案或換參考。P 是開發 pilot gate，不是正式確認成功。[FG-8](../fresh-generation-check/formulas.md)；[IA-4](../independent-antecedent-policy/formulas.md)。

## P310-5：八個 slots 的可完成性

固定完整設計 B=8、上限 K=8。令 n 為全部 native registrations，a 為 accepted distinct required requests，p 為尚未有結果的 distinct required requests。已知啟動失敗而尚未登錄 native failure 的 request 不作為可成功的 pending：

$$
n_{\min}=n+\max(0,B-a-p),\qquad \text{new dispatch allowed only if }n<K\text{ and }n_{\min}\le K.
$$

這是最樂觀的可完成性下界，假定所有可能 viable 的 pending 都成功；不是充分啟動條件或成果預測。任何缺少／unknown spawn 或缺少可信 terminal 觀測都另行阻擋新的 prepare/register，即使此下界仍為八。已可信觀測 failed／cancelled／not_started 的 slot 在 native failure 寫入前就不列入 p；未知並不被捏造成已知失敗。第一位可信 terminal 之前不能登記同 pair 的第二位；兩個已登記 workers 都 terminal 之前不能 ingest/fail/advance。兩份 packets 先封存，第二位不取得第一位內容。

一個失敗 consumed slot 已足以使下界為九。格式／運作最多兩次重試仍在八次內，因此本設計沒有可補救失敗且完成全部比較的 spare slot。不得釋放 failed registration、改名重開或分段重設額度。實際啟動與 registration 分開保存，未知值不推定為零。原生 I/O／partial commit 不明時保留檔案、停止並 reconcile；不能由外層 exception handler 另寫 failure 再繼續另一份。[SH-5](../sealed-worker-handoff/formulas.md)。

## P310-6：hash、觀測與正式確認界限

保留 canonical content digest、檔案 byte hash、manifest seal 三者的區別。外部 seal 由控制端提供，不能由 worker 對自身 job 重建為預期值。range receipt 只證明 helper 準備過該已驗證字元範圍，不證明傳輸完成、全讀、注意力、隔離或真值。原始回應在 native ingest 前後 byte hash 必須相同，且 native raw-text hash 相符。[SH-1 至 SH-4](../sealed-worker-handoff/formulas.md)。

本輪非正式確認，不開封新的 confirmation attempt，不計算可冒充有把握結論的臨時 p 值。仍保留[自主驗收](../autonomous-iteration/acceptance.md)的正式條件：Q/D 信賴下界至少 0.5，E/F/U/goal 點差不負且下界至少 −0.10，R 點差及下界均正，H confirmed major errors 為零且無新增類別、錯誤率差上界至多 0.02，completion/action 點差不負且下界至少 −0.02，以及完整資源限制與獨立真值。確認抽樣／群聚、樣本量、區間方法和家族均尚未設計。

未來正式確認仍沿用預分配 $\alpha_e=0.05/2^e$、$\alpha_{ej}=\alpha_e/m_e$，開封即消耗、不以失敗重置；本次六案或兩次同模型 review 不能拿來宣稱已實作 confidence sequence 或正式家族錯誤控制。實際 provider snapshot/calls/tokens/cost/latency/effort 未觀測時維持 null，不能宣稱成本公平已證成。
