# 第 5 輪前置檢查：P3-05（受阻，尚未開跑）

日期：2026-12-03。讀取 main `4ad42fc9af631445fec5488d6ab916dde24c11e8`；以最新 P3-04 狀態接手，不回到舊的 0001 分支，不接管另一路 E8 draft PR #13。

## 實際完成

從私人 Library 重新取回兩個封存，在隔離容器中重新計算完整 ZIP SHA-256、CRC、全部成員的安全路徑、精確 manifest 覆蓋、個別 bytes 和 SHA-256。兩包均符合 main 的 persistence.json：

| 封存 | SHA-256 | payload 數 |
| --- | --- | ---: |
| P3-03 source cohort replay | 742c078f2eef424327c64ae4c9f36b99039192050b7d2047d05ed4142e0569e3 | 566 |
| P3-04 action contract audit | c72467ace0c584a59b1029c410293b5bc1349e7528cc14b45466ed5ff1bd9d16 | 10 |

原 source snapshot 包含六案、17 筆收據，檔案 SHA-256 為 `18fd2bc5fa742f691f4ef67f8d495d16174d9a4e999d587ab9eccf49a2af5531`。原兩份失敗紀錄仍在封存。未重新取得第三方原始公告（封存不含全部原件），未執行原 trial verifier 或重新測試新版，不能把完整性核對當成語義驗證。P3-04 的 260 項測試是既有紀錄，不是本輪 CI。

## 前瞻比較規格（未建立可執行 trial seal）

明示重用原六案及十六個固定共同目標，只屬已暴露 archival development；不新增、替換或重新選案。兩個舊失敗啟動仍歸 P3-03，永不回填或修寫。P3-05 是共同行動契約 v2 的新比較，不是續接 v1 失敗分派或重置同一試驗預算。使用原封存的資料角色、來源、初始任務、適用集合與引用限制；模型輸出不得改動這些條件。

綁定 main 的 opt-in v2 方法及 FG 原協議、AC 守門，保留完整中性 direct_astra 與既有 Hypogen 分支流程。同一 requested model gpt-6.2-astra、同格式、相同可見選項及兩步上限；不宣稱完整 production V12 或等算力。每臂 s0/s1/s2 六個生成工作及兩個預先封存的盲評，共八個啟動。失敗也計入八次；如已無法完成，終止為不完整。不得重抽或匯入舊回覆。採用原 FG 與 AC 所有固定門檻：Q +0.5/12、D +0.5/8、R 嚴格改善、所有原守門及 v2 逐案合法性守門。各評審輪分開檢查，不以平均掩蓋失敗。正式確認仍不適用。實際 provider snapshot/calls/tokens/cost/latency 均 null。

## 阻擋及下一步

可用 shell 的 git ls-remote 無法解析 github.com；沒有原 checkout 或 Codex CLI；工具清單亦未提供可派發指定 Astra 實驗 worker 的入口。沒有建立模型試驗、沒有模型啟動、沒有新分數、沒有新確認開封；不更動連續未改善計數三。規格仍需在可用且匹配的乾淨 checkout 執行 prepare --action-contract-version 2，確認私有來源路徑／封存及重播，再由授權 worker 執行。原 P3-03 的重播必須使用原凍結 commit，不能用 v2 替代。無法執行實驗及分離內容審查，本 checkpoint 只作 draft，不合併。暫停排程以免重複基礎設施失敗。正式成功仍 false。
