# P3-09 固定下一段來源框與選案規約

日期：2026-12-03（Asia/Taipei）。來源框 `p309-sec-q1-next240-v1`；runner opt-in `source_frame_policy=p309_next240_v1`；選案 manifest contract `version=2`。

本文件延續已公開的第 241–480 筆 metadata 框，不宣稱原始文件已取得、240 筆已完成語義篩選、六案已備妥或新模型比較已啟動。原七份 payload 封存的恢復／保存狀態另見本輪紀錄；重建 metadata 不等於恢復該封存的原 bytes。

## 1. 不可移動的候選框

使用先前保留的 [SEC 2025 Q1 master.idx](https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/master.idx) UTF-8 原始 bytes，其 SHA-256 固定為：

```text
0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f
```

沿用[原來源框規約](../fresh-generation-check/source-selection.md)的 exact `8-K`、2025-01-01 至 2025-03-31 日期、十位 CIK、canonical `.txt` URL 及 `(published_date, source_url, record_id)` 排序規則。僅取排序後第 **241–480 筆，含首尾**，共 240 筆；不跳過已暴露或取得失敗的列再補滿。`8-K/A` 不作 anchor。日期、路徑或記錄不合法、重複 filing、缺少完整 480 筆或原 index hash 不符，都拒絕。

這是有界 archival development 框，不是市場代表性抽樣，也不證明模型預訓練未見。已讀候選保留暴露記錄；更名、重建封存或未入選都不恢復成未見資料。

## 2. 語義篩選與歷史暴露

完整記錄 240 列的讀取／取得失敗、分層、事件群組、納入排除及理由。部分 metadata/pending 檔不是完成態 selection manifest。不得把 pending 填為已篩選，或把單次下載失敗當成文件不存在。

沿用原規約的三層定義與重疊優先序 **availability → transmission → mechanism**。依真實輸入結構分類，不依已知 Astra 結果或預期兩臂優勢分類。每層取前兩筆 eligible，共六個 distinct issuer/event；按 `(stratum_order, published_date, source_url, record_id)` 排序。重複發行人或同一實際事件須依固定順序排除後續代表，不能由模型分數挑選。

在選案前凍結完整已知暴露 manifest，包括原系列封存、P3-03 已讀候選、後續沿用案例及 E8 的發行人、別名、實際事件和交易對手方。保守的別名命中不是已完成身分裁定；暫定補表不能宣稱排除完整。缺少必要封存或身分／事件仍不明時，保持資料準備未完成。

任何一層不足兩個可誠實建立共同任務的案例，就記錄不足，不移動窗口、不補框外案例、不縮減分母後沿用六案協議。

## 3. 六案共同任務與收據

其餘來源與任務條件沿用原規約：每案初始證據包含被選 anchor 的 canonical URL；case notes 綁定 record ID、issuer 及 event key；固定共同研究問題、task targets/reference、Q/D eligibility 與理由、cutoff/horizon、兩臂相同來源範圍與 action menu。

每份證據有實際來源取得收據、發布日、本次取得時間及 excerpt hash。歷史 `available_at` 是 publication proxy；不可偽造歷史取得時間。一次查證同一原文提供本案預定相關內容，不以切段製造行動成本。等待須有已知公開公告支持，採公告次日 12:00 UTC 的既定 checkpoint，不洩漏後來實際發布時間。

共同參照須在既定兩次 check/wait 內可達；合理 unresolved 與停止依事前任務及來源界線裁定。來源語義、對手方暴露與 Q/D 適用性須另做分離內容覆核；字串、hash、布林自我聲明與程式通過都不是獨立真值。

## 4. 新 manifest 與執行器綁定

新 manifest 保留原欄位集合：`version`、`frame_id`、`source_frame_sha256`、有序 `case_ids`、`output_blind`、`records`、`index_snapshot`、`eligibility_exclusion_manifest_sha256`。本版本要求 `version=2`、上述固定 frame ID、`output_blind=true`，以及**本文件**的實際 SHA-256。exclusion manifest 仍為原 `version=1` 格式；其原 bytes hash、index 收據 hash 與完整 ledger 一併驗證。

新公開 validator 嚴格要求原 index SHA，再檢查 240 筆身分、metadata、排序、排除、配額、六案順序、distinct clusters 及初始證據綁定。內部 pure parser／ledger helper 僅供軟體 fixtures；公開 API 沒有忽略 hash 或自選窗口的旗標。

runner 缺省 `source_frame_policy=original` 保持原第一段 validator 與舊方法文件。只有 explicit `p309_next240_v1` 會封存新模組及本文件；trial seal 保存版本，載入時重新驗證，不能在 resume 換框。新來源框選擇不加入 worker requests 或匿名評審內容，也不改生成政策、行動契約、schema、預算或 scorer。

`--fixture` 可驗證 opt-in 封存與重播軟體，但不能附帶真實 selection artifacts，不能被報為六案來源 readiness。真實 prepare 仍須六案、全部私有來源快照、可達參照及已提交且乾淨的實作／方法文件。

## 5. 本階段完成與下一輪

P3-09 只準備資料與可驗證方法，實驗模型啟動上限零。完整取得、篩選、來源覆核、可讀回私有保存及機械準備通過前，維持 partial/blocked。

後續品質比較須另立事前協議，固定 candidate、strong direct Astra、共同資料與資源、盲評方式、分母和失敗判準後才開始。`independent_antecedents_v1` 需搭配 `action_contract_version=2`；來源框 opt-in 本身不代表啟用該生成政策。未量測效果保持 null，confirmation 與 scoped success 不因工程通過改為 true。
