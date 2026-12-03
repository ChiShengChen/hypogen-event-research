# P3-14: evidence_exclusion_v1 配對狀態診斷及預註冊草案（部分完成）

2026-12-04。基準 main `55349cbc9ae5c6cb7b32e27702e79de9810b6d7b`，PR #27 已合併。PR #26 仍為獨立未完成的 P3-13 來源順序紀錄，不取代、不合併其未覆核成果。main 的自主 state 仍指向 P3-13；本紀錄依更新的使用者研究指示準備後續工作，不把 P3-13 標為完成。

## 預先固定的試驗順序

唯一生成介入是 PR #27 的 evidence_exclusion_v1，相對 claim_evidence_obligations_v1；本輪不再增加提示或改 scorer。以下分析規則先於新模型輸出記錄，尚非可啟動的完整 seal。

1. **已曝光回歸對（開發）。** 從原探索凍結的 native replay 選唯一舊 Hypogen 誤排 unresolved 的 target 及唯一正確 ruled_out 的 target；如無法重建身份、原始回覆、合法行動、可見證據與來源語義，阻擋，不能以其他案例代換。兩臂以原完整上下文對齊，新策略應將前者恢復 unresolved，後者仍 ruled_out，並有語義正確引用。所有舊六案仍曝光且帶來源順序偏差。此回歸不能充作未曝光測試或因果優勢證據。若新模型重播需要啟動，另封存該回歸工作單元總預算；不與新六案共享或事後重置。
2. **新六案舊版對照。** 新框需先固定來源索引、完整已曝光發行人／別名／對手方及事件家族排除、取得預算、嚴格來源順序與確定性選擇順序，然後才篩選。三層各二：文件明示披露／未披露之範圍命題；事件是否發生但可見來源尚未定論；有明示矛盾證據的必要條件。以輸入與事先來源真值分層，不以模型錯誤分層；不足六案、零 U 或 R 分母即阻擋，不能事後補案。完整 source receipt、時點、身份、口徑及披露／發生的分別需經獨立來源覆核。新舊兩臂同任務／證據／工具／輸出／預算，兩步 check/wait，三階段各一份批次生成（六次）及兩次盲評（八次），無備用重試額度。須實作並驗證雙 Hypogen policy 的封存路由：現行 native runner 的 direct_astra 不可改名冒充舊 Hypogen。取得模型回覆前固定新舊版本及共同 targets、Q/D eligibility、references、映射、資源限制與盲評。
3. **狀態分類子門檻。** 對事前固定的全部 targets，F=誤排 U 數/參照 U 數，Recall=正確排除 R 數/參照 R 數；共同分母不變。F_new<F_old 且 Recall_new>=Recall_old。兩臂 F=0 判 indistinguishable；任何零分母或不完整／非法預測不得通過。逐目標配對列 old/new/reference、移除及新增 ruled_out、實際 reference-status 修正與退步。若把錯誤 ruled_out 改成錯誤 supported，F 可改善但仍不是語義修正。需保留所有其他品質／重大錯誤／範圍／交付及資源守門；狀態 gate 單獨不准 promotion。私有逐目標列不公開。
4. **強直接 Astra。** 只有新六案舊版對照與回歸、必要守門均通過才凍結相同候選版本並另取未曝光六案，沿原 Q/D/R 指標與守門；兩輪盲評均要求 delta Q>=0.5、delta D>=0.5、delta R@2>0。一般修訂控制如適用另事前設計；不借舊版對照替代直接 Astra。正式確認獨立未見資料、有效區間及實際遙測尚待。
   
## 本輪實際結果

從私有 Library 恢復兩個既有 P3-13 來源 checkpoint，ZIP CRC 無錯、SHA-256 實算如下：
- preflight_order_review: d09f0369cf0a70865fe389eec8c808b060743ef9f4f3aea6691d3fc81248e9ae（1034 members）
- support_checkpoint_510: 3ae2fb4245b8a68098d74531f2f0e2cefb94a784f85969d89f48022aa8bf1818（477 members）

在 preflight archive 三份 provisional cases.json 中確定共六案、18 個參照 targets：supported 10、unresolved 7、ruled_out 1。分母與 PR #27 公開探索統計相容（兩臂 F=1/7、Recall=1/1）；此非身份或模型回覆的證明。未找到探索的凍結模型 request/response/native replay；兩份來源 checkpoint 不能代替。尚未鎖定 U 回歸 target；無新模型啟動，無新回歸或品質分數。

新增 standalone paired status diagnostic 與 4 個本機 pytest 測試（含 729 個合成三 target 狀態組合）；均通過。它只處理經 seal/native replay 確認的狀態 maps，不讀 raw 資料、不改生成策略、不接入 production。測試不是完整 checkout、CI、獨立 review 或真實品質驗證。程式未整合雙 policy runner。來源檔案原樣不改。

GitHub clone 再次 DNS 失敗；只以 connector 固定 main snapshot 與新檔案的隔離 Python 測試工作。既有曝光框與來源取得順序問題未解除，探索原始回覆及新來源/獨立裁定缺件。新六案未選，所有新效果與 provider telemetry 為 null。原完整未改善計數仍 5，正式確認次數不變，confirmation_ready=false、scoped_success=false。暫停理由為重複環境阻擋及必要回歸原文不可得，不是成功；本 PR 待分離工程覆核、封存輸入及 runner 整合，保持 draft。
