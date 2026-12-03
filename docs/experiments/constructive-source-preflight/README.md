# P3-13：新來源框事前規約與準備

P3-12 已把 `claim_evidence_obligations_v1` 合併為可選政策。本工作先固定下一輪來源框、已知暴露、取得預算、六案選取與來源參照；尚未產生新的品質比較結果。

- [固定來源與選樣規約](source-selection.md)
- [機器可讀規約](protocol.json)
- [P3-12 實作與工程結果](../claim-evidence-policy/report.md)
- [既有品質公式與限制](../claim-evidence-policy/formulas.md)
- [既有參考文獻](../claim-evidence-policy/references.md)

## 固定條件

原始 SEC 2025 Q1 index 排序後第 481–720 筆，共 240 列；各分層依固定順序取最早兩個合格且獨立 issuer/event，恰好六案。先前暴露快照在首次新來源讀取前固定，本輪新增閱讀另記為未來排除材料。不得跳到框外補位或看過模型分數再換案。

每案共同研究 horizon 為初始 cutoff 加 90 日。合法 wait 仍須初始已有精確公告並落在固定 horizon 內；較晚 horizon 不自動提供未來資料。這項前瞻修正不改舊 P309/P310 資料與結果。

## 此版本界線

此方法首次提交時，新來源列舉、取得、選案、native real prepare 與模型 worker 皆為零。正式啟動須另核對已發布 commit、方法／暴露 hashes 及真實時間，之後完整記錄來源處置與保存證據。工程測試不代表來源 readiness；來源 readiness 也不代表品質提升。後續強直接 Astra 比較另行事前封存八次總 worker 預算，零 spare。
