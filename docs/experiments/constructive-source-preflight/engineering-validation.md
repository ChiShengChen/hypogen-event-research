# P3-13 來源框工程驗證

本輪新增 `p313_481_720_v1`、manifest v3 與獨立的來源框檔案清單。原 first-240／P309 241–480 validator 和方法 bytes 保留。

新 validator 固定原 index SHA、481–720 邊界及完整 240 列；全域 eligible issuer/event 先去重，再依各層前兩案選取。它驗證初始 anchor、案例身分、申報日 23:59:59 UTC 的 cutoff，以及精確加 90 日的 horizon。trial 僅新增明確路由與 CLI 選項，沒有改生成器、scorer 或 production 預設。

## 實際結果

| 驗證 | 結果 | 範圍 |
| --- | --- | --- |
| 聚焦測試 | 139 passed；0 failures/errors/skips | 新框68、P309 source-frame40、原 selection31 |
| 影響範圍整合 | 510 passed；0 failures/errors/skips | 11 suites，包含上述139；不得相加 |
| 分離相容性核對 | 95 checks passed | 舊8組依賴清單、16份實際請求檔、70份未改舊檔、方法hash |

整合 pytest 108.29 秒；完整測試程序 108.71 秒。79 份代碼／測試／方法檔的 before/after hashes 相同；僅有既存 anyio plugin 的 pytest deprecation warning。測試未呼叫模型、未讀真實新框來源；本工作後續的真實來源準備另記。

相同 synthetic fixture 在三個來源框政策下的六份生成與兩份 review request bytes 符合修改前基線。新框測試驗證錯誤窗口／index/hash／ledger／version／暴露／身分／配額與 seal 竄改拒絕，以及 UTC、微秒、90日期限、無 wait 時未來資料仍不可見。

## 證據與界線

聚焦 receipt SHA-256：`0321ec392529b0a4c7e7ca6c09cf5d1e93fb6f2bea31fb42b7b69ac7f2b37178`。整合 receipt：`bf4309582d6d0b862b653d8ea718efe013db049e71284d67466ba7b0a501db99`。分離工程覆核：`39bf0550d2b2ea3bbd26d260b23498c1bb31e24a5efa8e7e865154d05504e2e9`。

原始 stdout、stderr、JUnit、修改前基線與覆核保留在私有研究材料。這些結果證明上述工程行為，沒有證明 source/reference 語義、完整歷史未見、六案 readiness 或模型品質。Native runtime 仍以原三份 selection snapshots 驗證；私有 protocol／metadata 的實際檔案另由外部 preflight seal 綁定。

來源方法已在讀取候選之前以 commit `18b4fcb7db9448fe39a1ea9e412a813d953d9cd3` 固定；後續工程追加未修改該規約的 bytes。實際來源進度及保存收據另行更新，不回寫規約或舊結果。
