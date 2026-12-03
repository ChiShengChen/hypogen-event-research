# 第10輪：P3-10 獨立前件政策開發比較（完整交付、門檻未過）

日期：2026-12-03（Asia/Taipei）。本輪使用既有 opt-in `independent_antecedents_v1`、action contract v2及固定 P3-09 六案；事前方法、資料、參照、Q／D適用性與預算均保留。結果釋出後只整理既有 native aggregates與守門，不新增語義評分或重寫回答。完整[方法](../../independent-antecedent-comparison/plan.md)、[protocol](../../independent-antecedent-comparison/protocol.json)、[公式](../../independent-antecedent-comparison/formulas.md)維持凍結。

## 交付完整性與計數

三階段兩臂共六份生成／更新及兩份匿名評審全部 accepted。八次 native registration、八次實際啟動與八個 completed terminal observations有紀錄；failed、retry及pending均為零，八次額度已耗盡。本輪是 **complete_nonimproving**，不是交付不完整。Q主值缺失來自零候選案例，不能據此刪除本輪或重置額度。

兩臂共用六案、16個task targets、18份source receipts。Q／D required集合各六案；沒有合法dated waits，每案一或兩個substantive check選項、兩步上限。兩臂各消耗11次合法查證、收到11次new_evidence，invalid actions均為零。上述worker與行動數不是provider calls，也不證明等算力。

## 實際主要量

以下為本輪既有兩份同模型評審與native derived結果，未另評一次；小數為顯示近似，精確值見[execution-public.json](../../independent-antecedent-comparison/execution-public.json)。兩輪分別判定，不取平均救失敗。

| 指標 | 第一輪：直接Astra／Hypogen／差值 | 第二輪：直接Astra／Hypogen／差值 | 固定判準 |
| --- | --- | --- | --- |
| 初始品質Q，滿分12 | 10.1667／NA／NA | 9.1667／NA／NA | 六案required值完整且ΔQ≥0.5 |
| 第一問深度D，滿分8 | 7.6667／8／+1/3 | 7.5／7.8333／+1/3 | ΔD≥0.5 |
| 正確完成共同目標案例 | 4/6／3/6／−1/6 | 4/6／3/6／−1/6 | 嚴格ΔR>0 |
| 正確共同targets | 13/16／11/16／−2 | 13/16／11/16／−2 | 與案例R不同單位，另受原覆蓋守門 |

直接Astra六案都有初始假說；Hypogen只有四案、另兩案零候選。既有兩輪評審都把兩個零候選案例判為unjustified。固定六案的Hypogen Q與ΔQ因此保留null／NA，不填零，也不縮為四案計算。這是required_quality_complete及Q改善門檻失敗，不是把零候選當高品質或把原始交付改列失敗。

D兩輪都改善1/3，但未達原始分數差0.5。R兩輪都從直接臂4/6降為Hypogen3/6，不能僅歸因於兩臂共同碰到滿分天花板。原protocol沒有ceiling exception，本次不增加例外、修改門檻、換案、改參照或重試。

## 守門與解讀邊界

兩輪native failed checks均包括：required Q完整性、Q改善、D改善、E/F/U逐案不退步、task coverage、有用候選coverage及嚴格共同目標完成改善。E/F/U的完整固定集合差值也為NA；不能把缺值守門失敗重寫成已量到某個負品質差。task/useful coverage各有兩案未達不退步守門。

兩臂的first action皆合法且被既有評審判為appropriate。invalid actions零、circular_condition flagged cases零；Hypogen相對直接臂沒有新增major-flag類別，但每臂各一個scope_mismatch flagged case。這些通過項不抵換缺少有用假說與共同目標更新不足，也不支持「所有研究內容無錯」的結論。

共同pilot gate兩輪都未通過。完整未改善計數 **4→5**；P2、P2b、P3-01、P3-07及本輪完整負結果均保留，P3-03／P3-05的不完整交付另列，工程／來源工作不增不減此計數。兩個評審是同模型不同上下文，不是獨立真值；目前只有整體Hypogen加既有政策對直接Astra的配對比較，沒有第三臂，無法單獨識別suffix因果效果。

`formal_confirmation_attempt=false`、正式確認啟動零、`confirmation_ready=false`、`scoped_success=false`。Provider snapshot、實際推論設定、calls、tokens、cost及latency未觀測者維持null；沒有以本機檢查或模型同意冒稱正式成功。

## 保存、公開與排程

本輪[完整報告](../../independent-antecedent-comparison/report.md)、[公開衍生結果](../../independent-antecedent-comparison/execution-public.json)與[保存／讀回紀錄](../../independent-antecedent-comparison/persistence.json)分別記錄解讀、aggregate及實際保存狀態。分離的aggregate算術／隱私覆核通過10組、1088項assertions，64份input hashes保持一致；覆核收據SHA-256為`64262fe015dcda39a7b99e6df00b01f19bf2bbebe731417f3274f4ece58dd152`。這是衍生資料覆核，沒有新增語義評分。

完整重播封存`Hypogen_P310_complete_replay_20261203.zip`為10,895,717 bytes、463 ZIP members／462 payloads，SHA-256為`d8ffb49ef61c1d573674fb40abf34341b86c1a67acec4d853080c007d55de2b0`。2026-12-03 17:52:27（Asia/Taipei）已實際保存後遠端讀回，CRC與全部payload hashes驗證通過。原始回答、逐案身分、引文、評審理由、私有mappings及所有收據留私有；公開只有方法、衍生數值及hashes。固定五份P3-10方法及所有先前迭代檔未修改。

2026-12-03 17:31:32（Asia/Taipei）的scheduler讀回為active／is_enabled=true，原每六小時設定未變，當時下一設定為18:45。最後可驗證排程仍是12:45的部分來源預檢；本次手動比較未操作排程，不代表新的scheduled execution或未來環境已驗證。先前paused／active觀察保留。第五次未改善按規約觸發策略檢討，不自動暫停仍可行的研究。

## 下一唯一工作單元：P3-11

本輪之前「第四次後策略檢討已完成」完整保留為歷史；**涵蓋P3-10的full attribution仍pending**。P3-11新增實驗模型啟動上限為零，先使用既有凍結結果完成兩項有界歸因：

1. 追溯兩個已被既有評審判為unjustified的零初始候選案例：分開檢視共同任務、原始來源限制、可提出的可檢驗候選與棄答理由；保留既有評分，不新增語義重評。
2. 追溯取得同樣11次合法查證後，Hypogen缺少或錯誤的共同目標更新：區分證據取得、目標覆蓋與最終更新完整性，不能僅靠「無循環旗標」作為成功替代量。

依這些具體追溯，先提出一個有來源根據的建設性替代做法、作用機制、預期幫助及失敗風險，再另寫後續測試提案。完整歸因完成前，不堆疊新提示或再跑一場比較；不改本輪來源、參照、Q／D分母、嚴格R或其他守門，不因新工作單元名稱取回八次額度。沿用既有自主研究、PR與符合條件的expected-head merge授權，沒有新增批准要求。
