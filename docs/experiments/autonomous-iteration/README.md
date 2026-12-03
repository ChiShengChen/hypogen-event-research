# Hypogen 自主迭代規約

這份規約讓例行研究、實作、驗證、開 PR 與符合工程條件的合併可以接續執行。目標是在明定的事件研究任務、強 Astra 對照與未參與調整的案例上，證明 Hypogen 的假說品質、下一問深度及查證後更新能力有所改善。它不保證必然成功，也不代表在所有任務上優於 Astra。

**目前尚未達標。最新完整比較 [P3-10](../independent-antecedent-comparison/report.md) 已完成八份交付，但事前共同門檻未通過。** 六份生成／更新與兩份匿名評審全部 accepted；八次實際啟動與 terminal observations 均有紀錄，失敗、重試及 pending 均為零。這是完整交付下的品質與更新失敗，連續完整未改善計數由 **4 增至 5**。

| 本輪主要量 | 第一輪評審 | 第二輪評審 |
| --- | --- | --- |
| 初始品質 Q（直接 Astra／Hypogen，滿分12） | 10.1667／NA | 9.1667／NA |
| ΔQ（Hypogen − Astra） | NA，required Q 不完整 | NA，required Q 不完整 |
| 第一問深度 D（直接 Astra／Hypogen，滿分8） | 7.6667／8 | 7.5／7.8333 |
| ΔD | +1/3（約+0.3333），低於+0.5 | +1/3（約+0.3333），低於+0.5 |
| 共同目標完成案例 R（直接 Astra／Hypogen） | 4/6／3/6；ΔR=−1/6 | 4/6／3/6；ΔR=−1/6 |
| 正確共同 targets（直接 Astra／Hypogen） | 13/16／11/16 | 13/16／11/16 |

Q／D required 集合事前各固定為六案。Hypogen 只有四案提出初始假說，另兩案為零候選；既有兩輪同模型評審都將這兩案判為 unjustified。按原規則，完整六案的 Hypogen Q 與 ΔQ 保持 NA，不能填零或只平均四個有候選案例。兩臂各用了11次合法查證、invalid actions均為零；兩輪均未標出 circular_condition 或 Hypogen 新增 major-flag 類別，但每臂各有一個 scope_mismatch flagged case。E/F/U 必需值與 task/useful coverage 守門未過，零循環旗標不抵換有用候選或共同目標更新不足。此處的小數為顯示近似；精確 native 值及完整守門見[機器可讀結果](../independent-antecedent-comparison/execution-public.json)。

R 是3/6對4/6，並非兩臂都滿分的單純天花板情況；不改嚴格改善條件或新增例外。這是六案 archival development，兩輪評審來自同一模型家族，不是獨立外部真值；沒有第三個原政策 Hypogen 臂，不能宣稱識別了 suffix 的獨立因果效果。正式確認啟動零，`confirmation_ready=false`、`scoped_success=false`；實際 provider telemetry 維持 null。完整重播封存已於17:52:27（Asia/Taipei）實際保存後遠端讀回，CRC與全部462份payload hashes核對通過；保存hash與依賴見[本輪保存紀錄](../independent-antecedent-comparison/persistence.json)。

先前 [P3-07](../sealed-handoff-comparison/report.md) 的兩輪 Q 差−0.25／+0.0833、D 差+0.25／+0.50、R皆6/6對6/6及其循環條件／有用覆蓋負結果完整保留。P3-03／P3-05的不完整失敗另列。[P3-08](../independent-antecedent-policy/report.md)工程與[P3-09](../independent-antecedent-source-preflight/continuation-report.md)來源準備均為歷史已完成工作；P3-09的240列處置、六案、16 targets、18 receipts、Q6／D6、五包來源保存及模型輸出前選案修正不變。先前「第四次後策略檢討已完成」保留為歷史；涵蓋 P3-10 的完整失敗歸因已由 P3-11 續作完成，原始負結果與評分不變。

**P3-10 完成時的歷史排程觀察：** 排程於 **2026-12-03 17:31:32（Asia/Taipei）** 實際讀回為 active／is_enabled=true，每六小時設定保留；當時下一設定時點為18:45（flexible schedule）。本次手動比較沒有修改排程。先前13:57 paused及16:14 active觀察保留歷史；14:12更新的操作者仍未查明。最後可驗證排程執行仍是12:45的部分來源預檢，沒有新的排程執行紀錄或未來繼承環境驗證。下一唯一工作單元為 **P3-11：零新增模型的失敗歸因／方向檢討**；counter五不是自動暫停條件。

> **P3-11 失敗歸因與方向檢討已完成。** [第11輪紀錄](iterations/0011-failure-attribution.md) 及[保存紀錄](iterations/0011-failure-attribution-persistence.json) 記錄從凍結來源重建的診斷、實際保存／讀回與分離內容覆核；原 AccessDeny 和未恢復原檔的事實保留歷史。最新品質比較仍是 P3-10 失敗，未改善計數維持五。下一工作單元 P3-12 為可選替換政策的工程實作，沒有新模型跑分或 production 採用。以下 P3-10 排程敘述為當時觀察；目前最新排程觀察仍為 paused，尚未聲稱恢復。

## 接手入口

- [進度 state.json](state.json)：目前階段、已知缺口及下一個具體任務。
- [每輪執行規約](runbook.md)：預算、工作順序、PR／合併條件與受阻處理。
- [驗收與公式](acceptance.md)：主要效果、不可抵換的守門量及確認試驗要求。
- [機器可讀政策](policy.json)：政策版本與尚未完成的確認先決條件。
- [第 0 輪紀錄](iterations/0000-bootstrap.md)：建立規約的依據與驗證。
- [第 1 輪紀錄](iterations/0001-verified-check-value.md)：P3 實際結果、三個未改善介入的方向檢討。
- [第 2 輪紀錄](iterations/0002-fresh-generation-readiness.md)：新生成與兩步查證工具、固定分母、軟體驗證及下一步來源資料準備。
- [第 3 輪紀錄](iterations/0003-fresh-source-cohort.md)：240 筆來源篩選、六案封存、兩次真實啟動與未完成交付。
- [第 4 輪紀錄](iterations/0004-action-contract.md)：逐案行動契約、原始違規及代價、版本封存、260 項整合測試與不計分原控制檢查。
- [第 5 輪紀錄](iterations/0005-v2-development-comparison.md)：v2 六案開發比較，兩次真實啟動、一接受、一輸入選取失敗及不完整終止。
- [第 6 輪紀錄](iterations/0006-sealed-worker-handoff.md)：固定工作包、外部 seal、完整原生驗證與不 fallback 的請求交接；42 項聚焦測試與九項分離檢查。

- [第 7 輪紀錄](iterations/0007-sealed-handoff-comparison.md)：八份完整交付、Q／D／R 實際差值、共同門檻失敗及循環條件診斷。

- [第 8 輪紀錄](iterations/0008-independent-antecedent-policy.md)：可選獨立前提政策、263 項整合測試、八項分離探測及當時未量測的品質效果；整體政策配對結果另見第 10 輪。

- [第 9 輪紀錄與續作](iterations/0009-source-frame-preflight.md)：保留初始 metadata 受阻／排程暫停歷史，追加完成態來源準備、分離審查、選案修正與零新分數。

- [第 11 輪紀錄](iterations/0011-failure-attribution.md)：重建32條軌跡／96筆階段紀錄、獨立追溯覆核及實際保存讀回；下一步為P3-12工程實作。

- [第 10 輪紀錄](iterations/0010-independent-antecedent-comparison.md)：八份交付完成；固定 Q 因兩案零候選為 NA，D 未達門檻、R 退步，計數增至五；下一步先做零新增模型的失敗歸因。

每次從 GitHub 的最新 `main` 讀取這些檔案，不依賴上一輪暫存目錄仍存在。使用隔離 checkout，保留原有工作。私有原始實驗封存若無法取得，先恢復所需資料或建立有來源的新開發案例，不能把缺件當成已重播完成。

## 起點與已知結果

起始 main：`e57baf8f766c192ac3c523b1a2ef3ef6c46b9295`，PR [#9](https://github.com/ChiShengChen/hypogen-event-research/pull/9) 已合併。

| 既有觀察 | 對下一輪的意義 |
| --- | --- |
| P2 觀測契約相對一般修訂，H 四案 F＋U 差 −0.5833/4 | 多一層契約不等於較好的研究內容 |
| P2b 目標版相對一般修訂，G +0.0694/2、U 0、F −0.125/2 | 已知四案的共同主要門檻未通過 |
| P2b 共同兩案，H 目標版相對 A 目標版，Q −0.25/12、U −0.25/2 | 仍未勝過同樣有修訂機會的 Astra |
| 舊 E3 六個合成案例，必要前提策略與 VOC 策略均 6/6，行動成本均 0.55 | 復用查證執行器，但不能把 VOC 當成已證實的優勢 |
| P3 六個真實來源開發案，兩輪 R@2 皆 6/6 對 6/6，D +0.1667/8，行動相同 | 已補乾淨對照與來源輔助更新，但仍有天花板，且未生成新假說 |
| P3-07 六案新生成，Q −0.25／+0.0833，D +0.25／+0.50，兩輪 R 皆 6/6 對 6/6 | 交付問題已跨過；品質無穩定優勢，先修正已見循環條件，保留全部失敗門檻 |
| P3-10 完整八份交付，兩輪 ΔQ 為 NA、ΔD +1/3、R 3/6 對 4/6 | 兩案零候選使固定 Q 不完整；先歸因有用候選缺口及共同目標更新不足，不能僅以 R 天花板解釋 |

來源：[P2 報告](../observation-contract/report.md)、[P2b 報告](../goal-completeness/report.md)、[E3 報告](../hypothesis-improvement/e3-voc-pilot/e3-voc-report.md)、[P3 報告](../verified-check-value/report.md)、[P3-10 報告](../independent-antecedent-comparison/report.md)。每個試驗有自己的分母與量尺，不跨試驗直接相減。所有已被本系列看過的案例只能作開發資料；過去曾名為 holdout 的資料也不能因此恢復成未見確認集。

## 目前優先順序

1. **P3-12：實作一個可選替換政策。** 以可否證命題及相關可見證據義務指導三階段生成／更新，保留既有欄位、直接 Astra、舊政策和 production 預設。
2. **先完成必要工程驗證與分離程式覆核。** 檢查新政策路由、舊請求／重播指紋、封存、盲評與行動契約；synthetic fixtures 不作品質分數。
3. **另行準備新來源與比較。** 舊兩個來源框均已暴露；先固定新的來源框與完整排除，再固定案例、Q/D 適用集、八次總預算與原主要門檻。
4. **維持正式驗收邊界。** 原有五次未改善、獨立真值、抽樣／區間及實際遙測要求不變。

## P3-10 後最初的優先順序（歷史）

1. **P3-11 先做零新增模型的失敗歸因與方向檢討。** 使用已凍結 P3-10 結果，追查兩個被既有兩輪評審判為 unjustified 的零初始候選案例，以及共同目標更新缺口。保留既有評分、全部候選、來源、Q／D 固定分母及負結果，不重評或重跑以救分。
2. **先提出有來源支持的建設性替代做法。** 將缺少有用候選與取得證據後未完整更新目標分開分析，形成一個具體替代方向、作用機制及失敗風險。完整歸因記錄完成前，不堆疊新提示或啟動另一場比較；本單元新增實驗模型啟動上限為零。
3. **另行凍結後續比較協議。** 只有有根據的下一介入已確定，才另定公平對照、資料角色、預算與事前判準。P3-10 的八次額度已耗盡，不能以新名稱或分段取回；原始 Q／D 各至少 +0.5、嚴格 R 改善及全部逐案守門不因本次失敗降低。
4. **補齊公平性與可觀測性。** 實際模型版本、推論設定、calls／tokens／費用／耗時未觀測時維持 null。相同模型名稱、11 次查證或八個 workers 不等於已證明等算力與成本公平。
5. **正式確認另行準備。** 版本、抽樣／群聚、樣本量理由、獨立來源真值、區間與誤差配置、實際資源限制須先完成。所有已閱讀案例仍屬開發，不能改稱未見確認資料；pilot 未通過與同模型評審一致都不是正式成功。
6. **依既有授權續作。** 有界研究與正確負結果可經原 PR／expected-head merge 流程整合。計數五觸發策略檢討，不自動暫停可行研究；實際阻擋、取消及正式成功仍按原 runbook 處理。

P3-01、P3-07 與 P3-10 的完整負結果均保留；P3-03／P3-05 的不完整交付另列。P3-08／P3-09 的工程及來源工作不增加或重置完整未改善計數。本輪測的是整體政策配對表現，沒有第三個原政策 Hypogen 臂，不能單獨識別 suffix 的因果效果。

## 授權與結果的界線

例行研究工具、測試、方法、公式、引用及衍生數值可以經 PR 整合。實驗失敗不妨礙合併正確的 opt-in 研究工具與負結果。改動 production 預設需要另外滿足完整品質／整合驗證，且本規約不自動授權外部部署、付費資源擴增或修改權限。

原始候選、問題、證據包、模型請求／回覆、逐條評審理由及私有映射仍留在私有封存。公開 Git 只保存可公開的方法、程式、衍生統計與完整性雜湊。公開來源的連結可以引用，但不能因為新排程而放寬原始封存的公開範圍。
