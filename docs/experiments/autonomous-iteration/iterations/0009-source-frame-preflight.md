# 第 9 輪：P3-09 來源框預檢（部分完成）

日期：2026-12-03。基底 main 87162d67756a4fcf50b7957834c685a78041fbca。本輪僅來源資料準備；零模型工作、零新案例、零分數。最新完整比較仍為 P3-07；P3-08 政策未測，原規約及所有歷史資料不改。

## 事前選樣規格（未進入語義選樣）
同一已保存 SEC 2025 Q1 master.idx 的原始 bytes，精確 8-K、日期範圍與排序沿用 P3-03。固定有序第 241–480 筆（不跳過已暴露者後補、不使用任何模型輸出）。原前 240 筆和舊 selection 身分完全一致。此選擇是為避開已讀前綴，不是代表性抽樣。三層 availability → transmission → mechanism，各取兩個經來源核對合格且互異發行人／事件的最早紀錄，固定排序及全部 240 筆篩選結果；未滿配額保持 pending。共同任務、固定參照、可見時間、兩步可達性及 Q/D 適用性需在生成前封存。所有內容只供 archival development；不得據對照失敗選案。下一個實驗維持 P3-08 opt-in policy、強直接 Astra、原 Q/D/R 及資源守門。

## 實際驗證
- 重新取得私有 P3-07 與 P3-03 ZIP，與 main 公布 SHA-256 一致，CRC、完整 manifest 與各檔 hash 通過（222 + 566 = 788 payload）；兩包中的後續 exposure manifest bytes 相同：409 個 issuer keys、316 個 event keys。
- 原 SEC 索引 hash 0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f；16,723 筆 8-K 中取 240 筆新 metadata，230 個不同 CIK。12 筆匹配恢復的既有 issuer keys。未讀取 240 筆原文。
- 另讀 PR #13 pinned head 01ef7f71ad7ba4fdb2a0ba5a8fc1193006fa4be1 的 E8 case-input 以補暴露（24 個已知事件鍵）。依原私有 SEC CIK lookup 保守匹配名稱與候選別名，不把歧義視為已確認唯一發行人；暫定排除 440 個 CIK、340 個 event keys；新框 13 筆 issuer 排除、227 筆尚待篩選。對手方及跨名稱事件仍需核對，不能宣稱排除完整。
- 第二段獨立計算程式核對八項 metadata／集合／順序／零選樣不變量通過；這是機械檢查，不是分離人類內容審查。既有 runner 的 first-240 常數尚未調整，不能假裝新框通過 prepare。
- 私有 frame／排除資料與腳本已製成本機 ZIP，CRC 及 7 payload hash 通過。Library upload 返回 AccessDeny，持久保存未確認。不得把 scratch 或公開 Git 當私有封存。

## 受阻與決策
隔離 checkout 重建的 git ls-remote DNS 失敗；SEC 原始來源直接取得也 DNS 失敗，首個待篩文件的 web exact fetch 不可得。未完成語義選樣或獨立來源裁定；零模型啟動，Q/D/R/資源遙測 null，gate 未通過，連續完整未改善仍 4，confirmation_ready=false，scoped_success=false。保留前次負結果與 production 預設。此次是部分準備，未把第 9 輪標成完成。分離內容審查、整合測試與新框可執行驗證未做，無新 CI 主張，不合併。依規約暫停排程（工具回執 success、enabled=false、paused）。恢復條件：可取得原始文件、可重建隔離 checkout、可驗證私有存放、補對手方暴露與版本化新框驗證。之後續接同一 P3-09 框，不重抽或改名。


## 後續文件合併覆核追加

使用者後續要求合併。本次只整合上述部分準備與受阻紀錄；前段「不合併」等敘述保留為初次自動工作結束時的狀態。P3-09 未標成完成，沒有新來源語義篩選、案例或模型分數。

分離的 PR 內容覆核確認原三檔只含公開方法／衍生數量／雜湊與狀態，原品質結果、已完成序號 8 及未改善計數 4 均保留；另由保留原檔核對原 SEC index hash、16,723 筆精確 8-K 與 222 + 566 個舊封存 payload。這項文件覆核不是來源語義裁定，也沒有獨立重驗新的 frame／排除 hash 或七份 payload 本機 ZIP；本次環境未恢復該私有 ZIP，保存仍未確認。

本次手動工作已取得 PR head 並建立隔離 checkout。這項成功不推定前次排程環境、SEC 原始來源取得或私有保存阻擋已解除。排程工具再次讀回 paused／is_enabled=false；12:45 的排程工作有 completed 紀錄與部分受阻結果，舊 active 觀察移至明示歷史欄位，README 與目前觀察同步更新。18:45 為停用期間的下一個設定時點，並非已安排執行。

沒有程式或原試驗資料變更，因此未重跑模型與測試套件。原 `independent_content_review=false` 仍按來源準備的初始快照保留；本次公開文件覆核與來源語義裁定分開記錄。合併仍須核對遠端 head／base、差異、checks、reviews 與規則，使用 expected head guard 並讀回結果。


## 同一來源框的手動續作完成追加

日期：2026-12-03（Asia/Taipei）。以上部分完成／阻擋／暫停段落均保留為當時歷史。本次接續同一第 241–480 筆框，沒有重抽；完成 240 列處置、六案共同資料、來源語義及暴露範圍分離覆核、170 項相關工程測試、版本化 next240 原生準備與可讀回的私有保存，現將 P3-09 記為完成。

共同 targets 16、evidence receipts 18，固定 Q／D 集合各 6／6 案。所有參照在兩次 check/wait 以內可達；這六案的合法 dated wait 為零。分離來源覆核更正兩筆名稱誤標及 provenance，並發現較早觀測未獲同等前期來源查核的排除不一致；重開、補查後依原順序換入一案，全部發生於任何模型輸出前，舊版本完整保留。

原七 payload 小封存與原 440 排除表仍未恢復；沒有用新 hash 冒稱舊包已找回。已實際重驗歷史原始來源、409/316 舊底表及 E8 pinned bytes/角色，支持這次有限的已知暴露重建；不代表全面未見資料或獨立外部真值。最終資料、來源、覆核與工程收據依五份私有封存重播，各包均保存後實際讀回核對 archive／payload hashes 與 CRC。

新實驗啟動及 dispatch 零，沒有新增品質評分；最新實測仍為 P3-07，完整未改善計數維持四、confirmation_ready／scoped_success=false。排程另讀回 active；13:57 paused 保留為歷史，本手動續作沒有操作排程，也沒有查明 14:12 更新的操作者或驗證後續排程環境。

完整方法、公式、衍生數量、修正界線及保存 hash 見 [續作報告](../../independent-antecedent-source-preflight/continuation-report.md)、[狀態](../../independent-antecedent-source-preflight/continuation-status.json) 與 [保存紀錄](../../independent-antecedent-source-preflight/continuation-persistence.json)。接著另立 P3-10 完整事前協議，才可使用這六案跑強直接 Astra 對照。
