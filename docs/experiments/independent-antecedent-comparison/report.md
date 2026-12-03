# P3-10：獨立前提政策對強直接 Astra 的完整開發比較

日期：2026-12-03（Asia/Taipei）。**本輪未通過，不能宣稱 Hypogen 優於 Astra。** 六份生成／更新及兩份匿名評審全部 accepted，八次 registration 與八次實際觀測啟動一致，零失敗、零重試、零 pending。兩輪的 Hypogen 減 Astra 提問深度差都為 +1/3 分，但初始假說缺兩案使固定分母 Q 為 NA；最終任務正確完成率由 Astra 的 4/6 降為 Hypogen 的 3/6。完整未改善計數由四增至五。

分離的算術／隱私覆核已通過；完整私有 replay 已實際保存並讀回，462 個內容檔案的 hashes 與 ZIP CRC 全部吻合。保存證據與精確雜湊見 [persistence.json](persistence.json)。

## 1. 方法與已完成範圍

本輪測量現有 Hypogen 加上 opt-in `independent_antecedents_v1`，相對同樣可生成、查證及更新的強直接 Astra。兩臂共享 P3-09 固定六案、16 個共同 targets、18 份來源 receipts、固定 Q6／D6、輸出 schema、工具及每案兩個行動機會。政策三元組為 `(2, independent_antecedents_v1, p309_next240_v1)`。這不是以舊 Hypogen 為第三臂的消融試驗，不能單獨識別新增 suffix 的因果效果。

五份[事前方法](plan.md)、[protocol](protocol.json)、[公式](formulas.md)、[引用](references.md)與[交接規約](worker-delivery.md)於第一個實驗啟動前公開，固定於 commit `a607e83ab0fd5b42e0d8a4a9fc1887d9ee17b7e5`；結案不改寫這五份檔案。P3-09 來源準備先由 PR [#21](https://github.com/ChiShengChen/hypogen-event-research/pull/21) 合併，最後來源覆核、更正、保存及讀回證據均在本輪啟動前綁定。原始篩選排除集合與準備後供未來使用的暴露集合分開保存。

每臂使用三份 fresh requests，依序產生初始回答及兩輪更新。兩臂同階段均交付並通過原生接受後，才封存下一階段。六份生成接受後，兩份匿名正序／反序評審題包同時固定，再由兩個新的同模型上下文依序評分。第二位評審沒有取得第一位評審輸出。兩輪各自判定，沒有合併平均或挑選較有利的一輪。

## 2. 主要結果

所有差值都是 **Hypogen − direct Astra**。Q 為所有初始公開候選的六軸品質總分，滿分 12；D 為第一個問題的四軸深度總分，滿分 8。後續修正或撤回不移除初始候選。固定六案中有必要值缺失時，主要 Q 或 D 保留 NA，不填零，也不改用有交付的子集。

| 指標 | 評審輪次 | 直接 Astra | Hypogen | 配對差值 | 原定判定 |
| --- | --- | ---: | ---: | ---: | --- |
| Q：固定六案初始假說品質／12 | 1 | 10.1667 | NA | NA | 失敗：兩案缺必要 Q |
| Q：固定六案初始假說品質／12 | 2 | 9.1667 | NA | NA | 失敗：兩案缺必要 Q |
| D：固定六案第一問深度／8 | 1 | 7.6667 | 8.0000 | +0.3333 | 未達 +0.5 |
| D：固定六案第一問深度／8 | 2 | 7.5000 | 7.8333 | +0.3333 | 未達 +0.5 |
| R：正確完成全部共同目標的案例 | 1 | 4/6 | 3/6 | −1 案；率差 −1/6 | 未達嚴格改善，且觀察到退步 |
| R：正確完成全部共同目標的案例 | 2 | 4/6 | 3/6 | −1 案；率差 −1/6 | 未達嚴格改善，且觀察到退步 |

率差 −1/6 等於 −16.67 個百分點。這是六案的描述性差值，沒有正式區間或顯著性主張。兩次同模型評審不增加獨立案例數。

兩輪的初始假說交付均為 Astra 六案／六個候選、Hypogen 四案／四個候選。Hypogen 另外兩案交付零假說，兩位評審均將其評為 `unjustified`。這是既有評審的裁定，沒有新增第三位語義評審或把它稱為獨立真值。Q 的缺值意味固定主要比較不能成立，不能以剩餘四案的平均聲稱品質較高；它也不把已完整交付的試驗改稱運作未完成。

原生主要合取仍是每輪 ΔQ≥0.5、ΔD≥0.5、ΔR>0，加上全部逐案守門，且兩輪均須通過。本輪 `pilot_gate.passed=false`；`confirmation_ready`、`formal_success`、`scoped_success`、production adoption 全部為 false。精確數值與原生 check labels 見 [execution-public.json](execution-public.json)。

## 3. 逐案守門與更新結果

| 衍生量 | 直接 Astra | Hypogen | 解讀 |
| --- | ---: | ---: | --- |
| 有初始假說的案例 | 6/6 | 4/6 | Hypogen 的固定 Q 有兩案缺值 |
| 有用、不重複的初始假說 | 6 | 4 | useful coverage 逐案守門有兩案未過 |
| 最終正確共同 targets（每輪） | 13/16 | 11/16 | task coverage 逐案守門有兩案未過 |
| 僅機械條件正確完成的案例 | 5/6 | 3/6 | 不能取代加入評審 scope／decision／error 條件的 R |
| 第一行動合法且適當（每輪） | 6/6 | 6/6 | 此守門通過 |
| 全階段 invalid actions | 0 | 0 | 沒有藉重試修正違規 |
| 有重大旗標的案例（每輪） | 1 | 1 | 兩邊皆有一案 `scope_mismatch`；H 無新增逐案旗標類別 |
| `circular_condition` 旗標案例（每輪） | 0 | 0 | 僅支持本資料與本評審下的描述 |
| 全軌跡 task errors（每輪） | 3 | 2 | 此計數較低仍不能抵銷 R 與主要量失敗 |
| 全軌跡 hypothesis update errors（每輪） | 1 | 1 | 沒有改善 |

E／F／U 三個逐案守門各有兩案未滿足，且 required Q 缺兩案；不把缺值改寫成可量化的品質降幅。兩輪的 task coverage 與 useful coverage 也各有兩案未過。初始候選重大旗標、false-exclusion 類守門、目標對齊與行動適當性沒有新增退步。完整、分開的原生 error 計數及每個守門結果均保留於公開衍生 JSON，逐案內容留在私有 replay。

P3-07 曾觀察到循環條件旗標，但該試驗使用不同資料與固定 D 集合。不能把 P3-07 與本輪的旗標差或均值差當成政策效果。本輪可描述「兩邊皆零循環旗標」，不能推導「政策已消除循環」或「政策造成兩案棄答」。

## 4. 行動與資源

兩臂各使用 11 個查證機會：stage 0 六次 ask、stage 1 五次 ask 與一次 stop、stage 2 六次 stop。各有 11 次 `new_evidence` 收據，無 wait、重複查證、不可得收據或 invalid action。原生 gate 未改寫任何候選或問題。

| 三份生成請求／回答的文字大小 | 直接 Astra | Hypogen |
| --- | ---: | ---: |
| 封存請求 Unicode 字元總數 | 347,808 | 350,531 |
| 接受的原始生成回答 UTF-8 bytes | 44,048 | 42,596 |

以上是文字大小代理量，未包含外層交接訊息、工具讀取或評審回答，不是 tokens、費用、算力或推論延遲。requested generation/reviewer model 皆為 `gpt-6.2-astra`，`fork_turns=none`，沒有 reasoning-effort override。實際 provider snapshot、calls、tokens、cost、latency 及推論設定未觀測，維持 null。八個實際 worker 啟動不等於八次 provider calls，也不證明等算力或成本優勢。

## 5. 完整性、覆核與保存

所有八個 dispatch、實際啟動與可信 terminal observations、原始 bytes、native accepted 版本、匿名映射、兩輪評審及失敗紀錄均保留。原始回答在接受前後的 byte hashes 相同。完整原生 verify 通過，`integrity_verified=true`、`delivery_complete=true`、`pending_worker_records=0`，但 `semantic_verified=false`。

原生 `summary-public.json` 含逐案識別與內容，因此仍為私有。公開數值由確定性 allowlist projector 從原生衍生值轉出；主要 Q／D／R、門檻及 pilot 判定直接沿用，沒有改 scorer 或新增語義評分。固定分母、缺值、逐案退步清單的計數、實際啟動觀測與文字大小另作分離算術／隱私核對。分離覆核完成 10 組檢查、1,088 個數值／identity／hash assertions，64 個讀取檔案前後未變。完整 replay 為 462 個 payload 加一個 manifest，10,895,717 bytes；保存後重新讀回的 archive、manifest、全部 payload hashes 與 CRC 均通過。保存邊界、hashes 與實際讀回結果記於 [persistence.json](persistence.json)。

本次是既有執行器的新實際比較，沒有新的 production 程式修改。P3-08／P3-09 已有工程測試不充當本輪品質證據；分離內容與完整性核對也不提供獨立來源真值。

## 6. 限制與下一個工作單元

六案是固定歷史來源前綴建立的開發資料，不代表所有事件或模型訓練時未見資料；本輪輸出曝光後也不能作未見確認集。原始七個 payload metadata 包與舊 440-CIK 快照未恢復的界線，沿用 P3-09 的有界重建說明，不宣稱完整歷史排除集合已恢復。兩位同模型評審不等於獨立真值或兩批新樣本。

資料每案只有一或兩個 substantive check，預算為兩次且零 wait，因此沒有測量「選項多於預算」的選擇優勢或 dated-wait 優勢。這是事前限制，不提供事後 R 例外；本次觀察到的 R 為 4/6 對 3/6，不能以兩臂皆滿分的天花板解釋或挽救負差。

第五次完整未改善要求更新失敗歸因與策略檢討。下一個唯一優先工作 **P3-11** 先用既有凍結紀錄作零新模型的診斷：分清楚兩案零候選的形成路徑、合法棄答與必要交付缺口，以及 16 個共同 targets 的更新缺口；再形成一個有根據、可建構可驗證候選的替代介入。不得用強制每案產生假說來掩蓋合理棄答，也不繼續堆自查欄位或把未證實的政策因果猜測當結論。

下一個品質試驗仍需在輸出前固定介入、資料與對照，保留原 Q／D／R、完整分母及逐案守門。本輪不再啟動模型、重抽、調門檻或改寫原始輸出。正式確認與獨立真值／資源遙測等先決條件仍未完成；研究繼續，沒有成功停止或 production 推廣。
