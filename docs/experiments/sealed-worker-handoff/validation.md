# P3-06 實際工程驗證

日期：2026-12-03（Asia/Taipei）。此紀錄只含合成工程驗證，新增實驗啟動零次。

## 整合後的聚焦測試

```bash
PYTHONPATH=/tmp/hypogen-p3-pytest:. python -m pytest -q \
  tests/test_fresh_generation_handoff.py
```

在 P3-05 合併基底 `a0515dcd4472083b64d3b8b430e4521555c26427` 上執行，結果為 **42 passed，0 failed，1 warning，3.20 秒**。環境是 Python 3.12、Pydantic 2.13.4、pytest 9.2.0；暫存 target 僅用於當前驗證，不是專案安裝規格。警告來自既有 anyio plugin 使用 pytest `CallSpec2` 的棄用別名，未為此變更依賴。

測試覆蓋正常 Unicode 分段、seal 及 read receipt、原試驗檔不變；指定包缺失及被另一份有效請求替換時不 fallback；錯 worker／request／dispatch／外部 seal／型別；來源、packet 與 manifest 篡改；失敗、接受及重試後的舊 job；跨試驗複製；九個 symlink 邊界；exclusive 建立；範圍上限；從同一已驗證 buffer 輸出；私有錯誤與原生 stdout／stderr 抑制。

正常生成與匿名評審 fixture 均實際交給原生 ingest，驗證 UTF-8、CRLF 及尾端空白原樣保留。格式不合法的回答由原生 ingest 留存並判失敗，helper 不修補。這是原生功能的合成整合驗證，不能當成真實 Astra 比較分數。

## 分離工程覆核

未編輯 helper 的覆核工作者另跑九項合成檢查：Unicode 範圍與 hash、原試驗檔保留、真實 subprocess 的錯 seal 拒絕／空 stdout、改包拒絕、失敗後舊 job、重試的新舊 job 區分、原生 ingest 的原文保存、接受後舊 job、helper hash 不變。覆核未發現所述非隔離範圍內的阻擋缺陷，亦未讀取或評分 P3-03／P3-05 的私有語義輸出。

分離覆核留下的工具呼叫與 stdout 已照原文保存；其臨時 fixture 目錄及逐次 read receipts 在當時執行結束後已刪除，因此不宣稱保有完整原始 probe 執行包。整合後的 42 項重跑另有當場捕獲的 log 與執行收據，兩者來源清楚區分。

## 受測版本與紀錄

| 項目 | SHA-256 |
| --- | --- |
| helper | `34be31dfba8100a03ce1a474250ea95b60cfb1834f41c72ffd6d21dcea4a6628` |
| 42 項測試檔 | `6f739959a0faab6a9ca2b408af7dadc7685d9b7fe22fbf0630fbe9f41dfb15d3` |
| 整合後原始測試 log | `d4fe2b012313b3ca38bb7dc199c42270487f73c5340b68a7580b3588bb3417bd` |

收據、方法雜湊及保存資訊見 [engineering-status.json](engineering-status.json)與 [persistence.json](persistence.json)。本機測試與分離覆核不是 GitHub CI；遠端 checks、reviews、head／base 及合併結果需另以實際 PR 狀態核對。
