# 公告原文怎麼改變單季 EPS

這個選用功能在 [Core 1.3](analyst-core-v1.md) 試算前核對補充證據。Evidence 1.1 將數字連回原文，1.2 根據尚未解決的問題追加查證。兩者共用 `POST /api/hypogen/v1/analyst/evidence`，回應為 `hypogen.evidence.v1.2`。原有財報 API、Desk 送審與實績登錄保持原有格式。

## 從 Desk 試一次

1. 使用分析師帳號開啟「新增預測」，展開「原文查核與補查試算」。
2. 選「載入查核範例」，按「查核並重算」。東嶼晶材為虛構公司。毛利率原文支持 14.9%，試算 EPS 為 0.0652 元。查得額外的稅後收益 1,200 萬元，EPS 變成 0.1852 元。出貨量來自上一季，留待核對。
3. 可下載含引文的私人紀錄，或只匯出已核對的試算輸入。後者可交給原財報 API 或股鏡。未被核對的候選不會出現在這份輸入中。
4. 使用自己的草稿時，展開「依草稿來源貼入原文」。先核實每個來源的網址、發布及取得日，貼入當時保存的原文，再加入核對清單。要查其他來源時，可另提供下方的 `archive`。Desk 限制整份請求為 256 KiB。

此功能獨立試算，不寫入工作區、不讀取使用者校準歷史，也不覆寫已鎖定的預測。原稿的「試算，不留存」仍使用原稿內容，正式送審前請核對差異。匯出檔含財務資料和來源，請保管於私人端。

## Python 與命令列

在完整專案根目錄安裝原有依賴。下例使用合成資料，不需要模型或金鑰。

```python
from research_app.analyst_core import analyze
from research_app.analyst_followup import Review, investigate
from research_app.desk.examples import example

demo = example()
review = Review(
    request={**demo["data"], "budget": 1},
    archive=[{
        "source": "https://example.org/fiction/gross",
        "locator": "合成法說第 2 頁",
        "published": "2025-09-12",
        "obtained": "2025-09-13",
        "text": "東嶼晶材 2025Q3 預期毛利率 14.9%。",
    }],
    policy={"max_queries": 1, "max_documents": 1, "max_units": 2},
)
r = investigate(review)
assert r["result"] == analyze(r["request"])
assert r["ledger"][0]["used"]
print(r["initial_eps"], r["final_eps"], r["usage"])
```

把 `review.model_dump_json()` 保存為私人檔案 `review.json`，可直接 POST 到新端點或使用下列命令。Desk 的 HTTP 入口沿用分析師身分與工作區網域限制。HTTP 入口只搜尋本機提供的文件，無法傳入檔案路徑或開啟網路。

```bash
python -m research_app.analyst_lookup review.json > review-result.json
```

在研究服務與 Desk 中，`request` 是原有的 AnalystRequest。回應的 `result` 是沿用該版本核心重新算出的 AnalystResult，`request` 是可重播的輸入。時間、來源與查核理由留在 `ledger`，每次查詢和 EPS 變化列在 `searches`。正式財報、月營收及既有財測指引的真實性仍需由使用者確認。這個入口只核對五種補充欄位。

## 原文與查核規則

- `documents` 最多 20 份，供核對已提交的 `evidence` 和 `catalog`。比對來源網址、日期、公司、目標季、指標、單位、正負號及數值。若未附原文，保留缺口。若原文不符，該提案留待覆核。
- `archive` 最多 60 份，供問題出現時搜尋。兩區合計上限 45 萬字元，每份最多 6 萬。只有日期合規的 `original` 可用。晚於截止日、日期不明、摘要、分析師估計與實績不得進入補查試算。請據實標記 `kind` 為 `original`、`summary`、`estimate` 或 `actual`。未提供時視為原始文件。文件來源及日期由提交方負責，離線模式無法確認遠端版本。
- 每份文件必填 `source`、`locator` 與 `text`。須滿足發布日 `published` ≤ 取得日 `obtained` ≤ 研究日。可額外指定 `quote` 或原始 UTF-8 文字的 `sha256`。核對時容許全半形與排版空白，保留原文。行號從 1 開始，`start` 與 `end` 為 Python 字元座標，原文切片採左閉右開。
- 只接受公司全名或代碼、季度、指標、單一數值可在同一完整句或有表頭的同列核對的格式。表格以直線或 Tab 分欄，表頭依序為「公司、季度、指標、數值、單位」。跨頁須重新出現表頭。範例如 `東嶼晶材|2025Q3|毛利率|14.9|%`。多家公司混寫、否定句、更正公告、過度簡寫、估計區間與欠缺上下文的段落請人工核對。此解析方式會漏掉部分合法自然語句。
- 若同一欄位出現互斥數值，暫停採用並顯示衝突。相同數字的轉載不增加權重。原始已知證據經核對後保留在 `evidence`，補查找到的新增資料一律進 `catalog`，仍受原有額度和算式檢查。通過文字比對不保證真實性或預測品質。

| 欄位 | 可辨識的同季數值例子 | 核心輸入 |
|---|---|---|
| `gross_pct` | 預期毛利率 14.9% | 14.9，不能使用變動百分點或營益率 |
| `below_delta_m` | 業外稅後增額為新台幣12百萬元 | 12，須核實與原基準一致 |
| `volume_ratio` | 同口徑出貨量季比1.03倍 | 1.03 |
| `price_ratio` | 實現單價相對上季0.98倍 | 0.98 |
| `unit_cost_ratio` | 單位成本季比1.02倍 | 1.02 |

## 補查如何停止

預設 `max_queries=0`，只查核已提交的資料。開啟後，從營運模型的問題選擇下一個缺口，每輪重算後重新排序，同一欄位最多搜尋一次。毛利率敏感度採營收的 1% 除以股數，稅後調整採前季淨利與營業利益差額的絕對值除以股數。量價拆解沒有直接 EPS 增益時記為 0。這些是情境敏感度，尚未校準成預期誤差改善。

| 限制 | 用途 |
|---|---|
| `request.budget` | 原有補充證據與 V12 或 V13 歷史查核共用 0 至 5 次。歷史查核只在最後執行 |
| `policy.max_queries`、`max_documents` | 最多 5 次查詢、20 份追加原文。文件超出剩餘額度就暫停該次判斷，避免只看前幾份 |
| `max_units`、`per_query`、`per_document` | 預設總額 10，每次查詢及每份文件各 1 單位。開始前檢查，失敗的嘗試也計入已發生成本 |
| `min_eps_swing`、`eps_cost_per_unit` | 敏感度低於最低門檻加一次查詢與一份文件的換算成本時停止。兩者預設為 0 |

額度以程式呼叫與讀取次數計算。它不能限制模型內部搜尋次數或保證美元花費。網路關閉、逾時、沒有答案或資料不完整時，保留已核對的試算與待查問題。

## 私人證據包與選用的網路搜尋

僅完整專案提供以下命令。用 `--pack` 匯入本機證據包，`--host` 可重複。只取指定網域且 `tier=primary` 的來源。讀取 `ledger.json` 內的 `sources` 與 `sources/*.txt`，核對文字摘要值，將有時區的實際取得時間轉成台北日期。保留本機證據包，避免提交全文、模型輸出或憑證。

```bash
python -m research_app.analyst_lookup review.json --pack /path/to/pack --host example.org
```

只有主動使用 `--live` 才會向已配置的本機 Codex 搜尋服務送出公司代碼、季度、指標及指定網域。限當日資料，須設定正的 `max_queries`，並清空 `archive`。使用服務可能產生成本。官方主機須符合既有擷取清單或由操作人透過 `RESEARCH_INTAKE_HOSTS` 明確設定。只接受搜尋紀錄中實際出現的指定主機連結。另行擷取原文，限可辨識的獨立發布日期行，例如「公告日期：2026-09-12」。日期不明、頁面截斷或無法取回時不直接採用。若服務提供用量，CLI 另列 `provider_usage`。

```bash
RESEARCH_INTAKE_HOSTS=www.twse.com.tw python -m research_app.analyst_lookup today.json --live --host www.twse.com.tw
```

## 驗證範圍

執行 `python -m pytest -q tests/test_analyst_evidence.py tests/test_analyst_core.py`。10 個刻意設計的錯誤案例皆未進入試算，兩個正確對照保留。另測試第二家公司、不同年份、跨頁表頭、來源衝突、預算、讀取失敗、工作區權限及重播。網路流程使用模擬搜尋與文件回應。這些是功能測試，不能估計實際公告涵蓋率或 EPS 準確率。
