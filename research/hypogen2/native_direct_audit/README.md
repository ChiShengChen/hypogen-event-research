# 原生直接稿：錯誤盤點與下一步實驗

本階段要回答：目前直接生成的原生長稿，是否有足夠且可查證的實質錯誤，值得再投入專用校稿器？十二案先用於盤點與開發決策；若符合預先寫定的門檻，才另開十六案確認實驗。這裡不追蹤既有財報事前盲測。

## 2026-12-28 狀態

**原生執行受阻，尚無新增研究回答。** 本環境的 Codex CLI 已安裝且登入，但原生預檢在 app-server 初始化時回報唯讀檔案系統。十二案尚未選取或凍結；錯誤總數、受影響案例數及進階門檻均為 `null`，不以零表示。

這輪完成可重跑的入口、執行紀錄、區間與單位尺度的保守查核修正。封存案例回歸與模擬測試不算原生品質實驗，也不改寫既有 102/112 忠實度。

| 文件 | 用途 |
|---|---|
| [RESULTS.md](RESULTS.md) | 本輪完成項目、證據與限制 |
| [PROTOCOL.md](PROTOCOL.md) | 十二案選取、雙人獨立審核、裁決與停止規則 |
| [environment_check.json](environment_check.json) | 三種正常啟動設定的安全診斷摘要 |
| [native_preflight.json](native_preflight.json) | 正式入口的一次原生 runtime probe 結果 |
| [study_status.json](study_status.json) | 0 份研究稿、未選取案例及未判定門檻 |
| [range_regression.json](range_regression.json) | 封存案例與人工數值的工程回歸，與新研究分開 |
| [validation.json](validation.json) | 本輪實際測試範圍與結果 |

## 在可執行的原生環境接續

從 repo 根目錄執行，明確指定已授權的模型；這個入口沒有替代供應商。

```sh
RESEARCH_MODE=codex RESEARCH_CODEX_MODEL=gpt-6.2-astra \
  python -m research.hypogen2.native_direct_audit preflight --probe-native
```

只跑 `preflight` 會檢查本機版本與登入，不能證明模型可呼叫。帶 `--probe-native` 才會嘗試一次不帶工具的極小回覆；預檢不是研究案例，也不能證明搜尋工具已可用。

預檢通過後，依協定選取十二個未使用的事件，保存原始事件及基期文件、網址、時間與雜湊，再凍結清單。`run` 在研究呼叫前仍會重新檢查 runtime：

```sh
RESEARCH_MODE=codex RESEARCH_CODEX_MODEL=gpt-6.2-astra \
  python -m research.hypogen2.native_direct_audit run --manifest /path/to/cases.json
python -m research.hypogen2.native_direct_audit summarize --audits /path/to/audits.json
```

所有命令可加 `--output`。預設輸出在本目錄的 `output/`，已由 Git 忽略；不開產品資料庫、不啟動自動追問。不提供假案例清單，也不將重播或 fixture 計入原生分母。案例、來源與審核檔的完整欄位見協定。

## 決策門檻

十二案全部生成並完成雙人獨立審核、第三人裁決後，才計算已確認的重大錯誤 E 與受影響案例 A。

- E ≤ 2：停止擴充專用校稿器，個別已知程式缺陷仍可修正。
- E ≥ 3，但只集中在一案：先處理該案例，不直接擴大校稿研究。
- E ≥ 3 且 A ≥ 2：可規劃另一組十六個未使用事件，主要比較「普通自校」與「針對性校稿」，同時保留未修改原稿。

這是投入資源的操作門檻，不是樣本數檢定、模型優越性證據或論文接受保證。漏審、無法查證、缺少來源及失敗呼叫均須明列，不能被當成零錯誤。
