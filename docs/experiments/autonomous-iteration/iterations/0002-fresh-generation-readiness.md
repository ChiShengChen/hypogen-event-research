# 第 2 輪：完成新生成與查證的比較工具

日期：2026-12-03（Asia/Taipei）。起始 main：`9a87ba6c9cd2b7ae154a394f9caab6b4e92e8724`。本紀錄於工程工作後撰寫，對未執行的比較保留 prospective 狀態，不倒稱已完成研究的事前登記。

## 工作與結果

P3-02 完成既有分支假說生成、同批第一問、最多兩個查證／等待行動、候選狀態更新、全階段盲評與重播。兩臂使用相同 schema、來源、字數及行動上限；Hypogen 使用既有提示與驗證，直接 Astra 使用完整中性任務。沒有新增品質最佳化提示或 production 預設。

固定共同 `task_targets` 作查證完成率分母；初始 Q 納入所有已發布假說，Q／D required 案例集合在輸出前確定，零候選／stop 保留 NA。等待只依已知公告建立 checkpoint；真實參照需有兩步內可取得所需證據的路徑。公式與限制見[本輪報告](../../fresh-generation-check/report.md)、[八式](../../fresh-generation-check/formulas.md)及[引用](../../fresh-generation-check/references.md)。

## 實驗與工程分開

- 本輪新增真實案例 0、實驗模型工作 0、新 Q／D／R 效果皆未測。
- 合成 fixtures 驗證軟體，live gate 永遠為 false；工程協作不是生成或評審樣本。
- [驗證紀錄](../../fresh-generation-check/validation.md)與[機器可讀狀態](../../fresh-generation-check/readiness.json)保存測試、重播與缺件。
- 舊 P3-01 封存從新 checkout 重播通過，歷史方法與結果未改寫。

最新真實結果仍是 P3-01：兩輪 R@2 6/6 對 6/6，D +0.1667/8，事前共同門檻未通過；未測新生成 Q。沒有因本輪程式完成宣稱比 Astra 更好。

## 計數與驗收

連續未改善介入仍為 3（P2、P2b、P3-01）。P3-02 是無新分數的工程輪，不當作第四個失敗，也不重置計數。正式確認啟動 0，confirmation_ready=false，scoped_success=false。正式驗收要求維持原樣。

## 唯一下一工作單元：P3-03

**先完成有來源、事前固定的六案資料。** 依[來源選取規約](../../fresh-generation-check/source-selection.md)：

1. 取得並私有保存 SEC 2025 Q1 master.idx 原始位元組與真實取得收據，固定排序後前 240 筆 8-K。
2. 從過去 E1／E5／P1／P2／P2b／P3 私有封存整理已用發行人與事件家族排除表；缺件就先恢復，不能宣稱完整。
3. 對固定 240 筆全部保留篩選理由，按 availability、transmission、mechanism 優先順序分類，三類各取前兩個合格且不重複案例。
4. 保存來源、可得時間依據、實際取得收據，固定共同任務／參照、Q／D 適用理由與公告等待綁定；完成語義核對及兩步可達性。
5. 在乾淨已提交的實作上封存程式、資料、選案材料及階段 0 請求。只有先決條件完整時才執行兩臂各三階段與兩輪評審；總上限八次啟動含重試。

配額不足、封存缺失或來源無法取得時，交付可接續的資料準備進度。不能事後挑 Astra 失敗、變更來源窗口、以合成資料補名額或降低成功門檻。原始材料私有持久保存並驗證；公開 Git 只記方法、衍生數字與 hash。
