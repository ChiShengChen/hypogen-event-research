# P3-12 實作報告

## 實際變更

基於 P3-11 對原始空候選與取得證據後更新缺口的診斷，本輪加入 `claim_evidence_obligations_v1`。只有明示選用且使用 action contract v2 時，Hypogen 才以新 common/stage 指令替換原 tree/suggestion/independent suffix 組合。Stage 0 要求具體可否證命題和有決策價值的下一問；stage 1 依新證據及仍相關的舊來源更新；stage 2 完整交付各目標及原候選，保留範圍限制。

結果預測仍須獨立前提與機制。比較／證據範圍命題也必須可能為假，資料需求、研究計畫或恆真式不直接算假說；沒有合適命題仍允許空候選。既有財務欄位可誠實記錄未知方向及缺少的連結，不要求編造預測。引用依實際支持、反證、比較、範圍角色選擇；政策／計畫／有條件權利不等於已實現結果。

新政策使用既有輸出欄位，不加模型回合、隱藏 reference、gold ID、自評欄位或自動答案修補。它沒有強制語義帳本，也不驗證來源一定支持結論。schema、scorer、candidate/question gates、匿名評審及 production 預設沿用。新程式只負責可選路由、確切文字及封存；模型是否做得更好仍待比較。

## 工程結果

修改前先保存 original v1/v2、independent policy 指紋及三階段 Direct Astra 完整 canonical requests。修改後舊請求／事件／重播／評審指紋保持一致；同資料與同歷史的直接對照 bytes 不變。Hypogen 原始回答／歷史與政策標記產物保持跨政策綁定；直接原始請求刻意相同，不宣稱相同 hash 可以區分其政策來源。

新政策 48 項加舊政策 52 項聚焦測試通過；九套相關整合測試共 **411 passed、0 failed、0 errors、0 skipped**。這 411 項已包含聚焦測試，不能相加成 511 項。另有分離覆核的 105 項相容性檢查。首次聚焦執行的 92 passed／8 setup errors 及原始測試碼完整保留；問題是測試 helper 在寫入回應檔前先驗證路徑，修正操作順序後通過，沒有因此改動政策或原生執行器。

覆核確認新政策專屬模組／方法檔進入新 inventory，舊 inventory 不擴張；政策嚴格值、三階段替換、原始回答逐字保存、完整八步 synthetic handoff、篡改拒絕與匿名邊界均通過。完整舊試驗仍應使用其原凍結 checkout；請求指紋相容不授權忽略舊 source-file hashes。實際日志、JUnit、基線與覆核已封存並遠端讀回，見[保存紀錄](persistence.json)。

## 品質結論與下一步

本輪新實驗 worker、語義評分、新開發案例均為零。Q/D/R 效果皆為 null；工程測試與模型輔助程式覆核不構成品質樣本。最新完整比較仍是 P3-10：Q 缺值、ΔD=+1/3、ΔR=−1/6，連續完整未改善計數五不變。沒有新確認試驗、scoped success 或 production promotion。

下一步 P3-13 先另定並驗證新的來源框與完整暴露排除，再準備恰好六案的 archival development cohort。舊 first240／next240 均已暴露；不得當作新確認集。資料準備後再另行封存八次總啟動、原 Q/D +0.5、嚴格 ΔR>0 與逐案守門的比較。整體新政策有多個階段，若之後勝出也不能直接歸因為其中單一段文字。
