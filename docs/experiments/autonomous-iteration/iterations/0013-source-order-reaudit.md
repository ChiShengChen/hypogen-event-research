# P3-13 續作：來源取得順序檢核與未完成 readiness

日期：2026-12-04（Asia/Taipei）。基於已合併 PR #25、main `fd8318519205aed2e2065d0a3528d95042d97b24`。既有規約及工程驗證已發布；510 項整合測試是原 PR 的紀錄，非本輪重跑。沿用其固定 481–720 框及原預算。未重開來源框、未開始模型比較。

## 實際離線驗證

由私有 Library 恢復 order-review、engineering-activation 封存。前者 1034 ZIP members、CRC 正常且完整檔案 SHA-256 等於 PR #25 公布值；後者 175 payload 的 inventory、bytes、SHA-256 全核對。核對 240 筆 anchor ledger complete（本輪未逐份重驗 anchor raw）、240 筆初步處置與43筆 metadata-only 排除、678 issuer／561 event 的固定暴露原檔 hash。67 筆補充取得的 receipt 與 raw body hash 逐一通過；全為 HTTP 200，三筆 projection incomplete，不可稱為 HTTP 失敗。補充來源 metadata 24/24、content 43/120，累計邏輯嘗試 307/768；已關閉92筆 ordinal decisions，仍非240筆最終資格裁定。

## 順序缺陷與決策

實際已記錄的補充 reservation ordinal 單調不減，卻不證明所有較早候選必要來源已先處理。直接從兩份較早取得、投影失敗的原始 amendment HTTP body 找到相同兩個原始核心文件連結；兩筆 receipt 完成均早於該候選關閉，也早於後續一筆實際保留。兩個連結不在已保留文件集。按凍結規約，必須先裁定較早候選的必要來源。反事實補入兩份時，每 anchor 2→4／上限4，整框43→45／上限120，metadata 不變；不會因配額排擠已觀察的後續保留。**容量成立不表示歷史順序已恢復，更不證明選案結果不變。** 先前暫定六案的三份輸入 hash 核對通過；17 receipts 及兩次行動內可達性是先前 checkpoint 報告，本輪未重跑 native prepare。選案影響仍 null。規約未見允許事後重寫取得順序的條款，因此保持 readiness blocked，待分離來源／方法裁定，不直接批准暫定六案或改寫規約。

## 保存與界線

原 order checkpoint hash `d09f0369cf0a70865fe389eec8c808b060743ef9f4f3aea6691d3fc81248e9ae`；engineering activation `02329c7166dbd318357765502ae8aa37623814ce6c999a4e351a7cf299041e8b`。本輪離線腳本、結果及依賴清單打包 hash `6bf2e004b77e7ed1183497605d1e9b4a3403594279fe5f7ccc14ed6886249716`，Library upload 實際 AccessDeny，持久保存未確認。Git ls-remote DNS 失敗，採 GitHub 固定 commit connector 讀取與文件交付，未完整 checkout、未重跑工程測試、未獨立外部語義裁定。排程暫停更新成功。公開僅衍生數量、方法、hash 與限制。

零新網路來源取得、零新模型啟動／語義評分、零正式新選案，Q/D/R 新效果未測，實際 provider telemetry null。P3-10 原負結果及五次未改善計數不變，最新已完成工作單元仍 P3-12。正式確認啟動零，confirmation_ready=false，scoped_success=false。

下一步：分離來源／方法覆核先裁定順序偏差是否在原凍結方法內有合法恢復路徑；如無則保留該框失敗、將已讀資料記入暴露，另行前瞻固定新來源框，不能重置本框預算。未完成之前不啟動比較。
