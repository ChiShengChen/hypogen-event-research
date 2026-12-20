# Hypogen Core v1.5 共用財報 API

Desk 與股鏡使用同一個 [analyze](../research_app/analyst_core.py)。研究服務提供 `POST /api/hypogen/v1/analyst`。Desk 也在相同路徑提供需要分析師憑證的無狀態試算。兩者接受相同 JSON，回傳 `schema_id = hypogen.analyst.v1`。API 版本與研究模型 V1 到 V21 分開管理。

[原文查核與補查試算](analyst-evidence.md)另設選用入口。可把查核後的 request 交給本頁的財報 API 重算。

## 用合成案例驗證

在專案根目錄使用 Python 3.12。研究服務只綁定本機，無須 LLM、行情金鑰或 Desk 資料庫。

```bash
python -m pip install -r requirements.txt
python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
```

在另一個終端執行下列範例。也可從 [本機 OpenAPI 文件](http://127.0.0.1:8000/docs) 檢視輸入格式。

```python
import httpx
from research_app.analyst_core import PATH, AnalystRequest, analyze
from research_app.desk.examples import example

demo = example()
body = {**demo["data"], "catalog": demo["catalog"], "budget": 3}
local = analyze(AnalystRequest.model_validate(body)).model_dump(mode="json")
with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False) as client:
    response = client.post(PATH, json=body)
    response.raise_for_status()
    assert response.json() == local
print(local["singleQuarter"]["v3"]["eps"])
print([step["field"] for step in local["research"]["rechecks"]])
```

本例依序查毛利率、業外與稅後增額、出貨量。原估每股約 −0.025 元，查完約 0.185 元。最後一項改變量價解釋，EPS 不變。這組數字只用來驗證流程。

## 請求與輸出

| 請求欄位 | 定義 |
| --- | --- |
| `packet` | 必填。公司、截止日、月營收、連續季報和來源。金額為百萬元，股數為百萬股，EPS 為元。選填的 `market` 僅用於四季估值。 |
| `sector` | 產業別，預設「未分類」。 |
| `evidence` | 試算開始時已採用的補充證據。 |
| `catalog` | 可追加查閱的證據。兩份清單合計最多五項，欄位不可重複。連未採用的項目也須通過公司、季度、來源與可見日期驗證。 |
| `budget` | 允許追加的總次數，整數 0 到 5，預設 2。先查 catalog，再由 V12 使用剩餘額度。 |
| `pricing` | 選填的 [V9 月底估值](../research_app/desk/README.md)。公司與月底須符合 packet，獨立於舊版 packet.market。 |
| `research_options` | 選填的查證策略 stopping、外部事件 chain 和同年度共識 consensus。未知欄位會被拒絕。 |
| `query_cost` | 選填。每次歷史查核須超過的預期絕對誤差減少量，單位為元 EPS。預設 0.001，範圍 0 到 1000。 |

每筆補充證據需有 `code`、`period`、`field`、`value`、`source`、`locator`、`published`、`obtained`。支援出貨量、單價、單位成本相對上季的倍數，以及毛利率百分點與稅後增額。日期須滿足發布日 ≤ 取得日 ≤ 研究截止日。服務只讀請求中提供的資料，不會開啟來源網址。

| 回傳欄位 | 用法 |
| --- | --- |
| `annual` | 原始報表的四季財務情境，含 `hypotheses` 的機制、數字主張、反例與查證條件。 |
| `singleQuarter` | 單季 V2、V3、驅動因素、損平線、風險與後續查證。正式單季 EPS 讀 `v3.eps`。其中 `budget` 沿用 V3 的已知月營收筆數。 |
| `driverEvidence` | 實際採用的證據，包含原有和追加兩部分。 |
| `research` | `rechecks` 記錄每次查證前後的 EPS 與解釋，`unused` 僅列未查的欄位名。V6 毛利率試算、V7 轉折排序與 V8 查證建議保留為研究結果。 |

### Core 1.5 研究欄位

`research.core_version` 為 `"1.5"`，原路徑與 v1 結構保留。[試驗與限制](../research/hypogen2/desk_v12/README.md) 說明為何維持原本的核准、校準、前瞻與對帳流程。

| research 欄位 | 解讀 |
| --- | --- |
| `horizon_v9` | 四季 EPS 情境和選填的十二個月估值。沒有月底資料仍可估 EPS。 |
| `guard_v10` | 若所有估值情境方向一致，取離期初最近的邊界。其餘回傳空的 target，status 說明原因。 |
| `graph_v11` | 用最近四季重算研究基準。nodes 與 edges 列關係，cases 含 EPS 敏感度、損平值和兩個假設等距的判別門檻。 |
| `acquisition_v12` | 讀取前年同期的歷史比率。每步列出當時的選項、預期淨改善、取得值和前後 EPS。status 記錄略過、缺資料、額度用完、效益不足或查完。 |
| `stopping_v13` | 本案策略、是否進入第二步及其校準公司數、估計改善與保守值。實際步驟共用 acquisition_v12，不重複消耗額度。 |
| `transmission_v14` | 一或兩段傳導、來源、到達日及條件式營收與 EPS 變動。不可累加。 |
| `expectation_v15` | rolling 的四季隱含門檻與 fiscal 的當年度 EPS。無市場資料仍可比較當年度共識。 |
| `repricing_v16` | 十二個月後的情境價 price、相對期初變化 change 與到期月份 due。 |
| `multiple_v17` | estimated_eps 乘 dynamic_pe 為聯合情境價。eps_only 與 pe_only 分別固定期初倍數與過去四季 EPS。 |

V16、V17 讀取原有 pricing。只使用基準月前十一個月內至少五筆正本益比。預測的基準月需在 2024 年 6 月或之後。兩者要求股數可用、EPS 正值、每股口徑可比。缺資料時只回傳 status 與 published。詳見[回放方法及結果](../research/hypogen2/desk_v18/README.md)。

V12 沿用 V7 適用範圍。限 2026Q2 起、當季前兩個月營收齊備、股數可用、上季 EPS 非零及無額外指引或營運證據的適用案件。V8 在此 API 只重用已取得的比率。若 V8 選到的比率未查，狀態為 `deferred`。V11 與 V12 用獨立四季起算，可能與原單季模型使用較長歷史的結果不同。

```python
from research_app.analyst_core import AnalystRequest, analyze
from research_app.desk.examples import strategy_example

case = strategy_example()["submission"]
req = AnalystRequest(**case["data"], budget=2, query_cost=0.001)
print(analyze(req).research["acquisition_v12"]["steps"])
```

### 研究選項

- `stopping` 可選 `v12` 或 `v13`，預設 v12。V13 將剩餘歷史查證限制為至多兩項，第二次要有足夠的校準支持。調整這個選項不影響正式查證的優先順序。
- `chain.event` 需指定外部 actor、event_day、change_pct 與 description。`chain.links` 的每段包含 origin、destination、product、kind、lag_days 與選填 exposure。orders 和 capacity 同向傳導，substitution 反向。exposure 取 0 至 1。選填的 incremental_net_pct 用百分點，供估計增量 EPS。
- `consensus` 使用 code、fiscal_year、eps、basis、analysts。公司、年度及 EPS 口徑需符合封包，至少三位分析師，截止日前 60 天內公布，取得日早於截止日。
- 事件、每段關係和共識均須附 HTTPS 的 source、locator、published 和 obtained，滿足公告日不晚於取得日。Desk 會逐項核對允許網域。使用者仍須核實內容與比例假設。模型沒有自動下載或核實公告。

```python
from research_app.analyst_core import AnalystRequest, analyze
from research_app.desk.examples import integrated_example

demo = integrated_example()["submission"]
req = AnalystRequest(**demo["data"], pricing=demo["pricing"],
                     research_options=demo["research_options"], budget=2)
result = analyze(req)
for key in ("stopping_v13", "transmission_v14", "expectation_v15"):
    print(key, result.research[key])
```

完整輸入可從 Desk 匯出，亦可用上例的 `req.model_dump_json(indent=2, exclude_none=True)` 產生。[試驗規則與結果](../research/hypogen2/desk_v15/README.md)。

## Desk 與股鏡的分工

- [Desk](../research_app/desk/README.md) 在試算及鎖定時直接呼叫相同的 Python API。只有工作區內符合時間限制的已結案紀錄可參與校準。預覽摘要、CSV 核對、角色權限、覆核與實績保存都留在 Desk。HTTP 請求無法注入這些資料。
- 若要對照兩端，從 Desk 草稿選「匯出股鏡試算資料」，在股鏡「分析師試算」匯入。相同資料、模型版本與校準條件應產生相同結果。若工作區已有校準樣本，可用 Desk 的無狀態 API 做對照，或檢查 `singleQuarter.weights.global_n`。
- 股鏡的運算主機可設定 `STOCKLENS_HYPOGEN_PORT=8000`，或直接使用經版本核對的本機 Hypogen 程式。設定連接埠時只會連到同一台電腦的研究服務。不要把 Desk 憑證交給股鏡。股鏡保留市場資料、估值與回測。
- 這一版統一財報試算與證據選查。既有開放式事件研究、歷史回放、收據查核與價量選擇器保留各自的入口。研究比較不會覆寫已鎖定的預測。

## 驗證

```bash
python -m pytest -q tests/test_analyst_core.py tests/test_analyst_desk.py tests/test_desk_shadow.py tests/test_desk_v7.py tests/test_desk_v8.py tests/test_desk_v9.py tests/test_desk_v12.py tests/test_desk_v15.py
python -m research_app.desk.schemas
```


## 獨立的盤後端點

研究服務與 Desk 都支援 `POST /api/hypogen/v1/reaction`。Desk 需要分析師權限，沿用工作區允許的來源網域。請勿把事件混入 analyst，也勿傳入案件紀錄、未來成交價或結算資料。兩個端點不互讀，盤後試算不寫入工作區。

```python
from research_app.desk.examples import reaction_example
from research_app.desk.reaction import ReactionRequest, forecast

payload = reaction_example()
report = forecast(ReactionRequest.model_validate(payload))
print(report["score"], report["direction"])
```

- `kind` 固定為 `hypogen.reaction.v1`。code、period、eps_basis、eps、source 表示本次公告。prior 需含同公司、同口徑、去年同期的相同欄位及 published 日期。
- published_at、obtained_at、as_of 須為同一台北交易日的 +08:00 時間，依序不得倒置，最早須晚於 13:30，最遲不得晚於現在。precision 為 time 或 date，僅知日期時使用 23:59:59，status 為 sensitivity。
- market_source 提供行情來源。bars 依序為截至公告當日的 21 筆 date、issuer 與 taiex，兩種收盤價皆須為正。來源須使用 HTTPS。呼叫端須核實來源、除權息及交易日完整性，試算不連線。
- direction 為 1、−1 或 null，分別指次日開盤至第五個交易日收盤的報酬高於指數、低於指數或不判斷。score 是方向分數，不代表預期報酬或機率。估計結果固定 published=false。


## V22 相對報酬

原有分析師請求只需符合 V16 的 pricing 條件，不增加必填欄位。無須提供大盤、同業的未來報酬或 V19 的廣度快照。兩個模型只使用三個估值比率。不能用事後報酬作為輸入。相對基準採上市股和同產業股各自的十二個月價格報酬中位數，均排除本公司。

在 `research.excess_v22` 讀取 `status` 和 `published`。狀態與 V16 一致。無法估值時只有這兩個欄位，沒有數字。狀態為 `research` 時，`due` 為到期月，`basis` 為 `tw_listed_ex_self_median_12m`。所有報酬差均以小數輸出，0.01 代表相差一個百分點。

| 欄位 | 意義 |
| --- | --- |
| `vs_market` | 個股相對上市股中位數的報酬。 |
| `vs_peers` | 個股相對同業中位數的報酬，已扣除市場與產業共同變動。 |
| `implied_sector_spread` | 前兩項相減，代表隱含的產業相對市場差距。 |
| `peer_without_eps` | 移除預估 EPS 比率後重新擬合的同業超額估計，仍使用本益比。 |
| `eps_delta` | vs_peers 減 peer_without_eps，反映兩種模型的差異。 |

試算僅供研究，沒有改變正式單季核准、既有估值或對帳。詳見[回放資料與誤差](../research/hypogen2/desk_v22/README.md)。

## 市場快照

分析師端點接受選填的 `research_options.market`。完整示例可用下列方式在本機執行。

```python
from research_app.analyst_core import AnalystRequest, analyze
from research_app.desk.examples import integrated_example

sub = integrated_example()["submission"]
request = AnalystRequest(**sub["data"], **{k: sub[k] for k in ("budget", "query_cost", "pricing", "research_options")})
research = analyze(request).research
print(research["regime_v19"], research["joint_v20"], research["selective_v21"])
```

- month 為 YYYY-MM，須等於 packet.as_of 的月底月份。published 為該月最後交易日，obtained 為取得日。兩者都不得晚於截止日。系統檢查日期順序、平日及距月底至多十天，呼叫端須自行核實市場休市日、來源與實際可得性。source 使用 HTTPS，locator 記錄口徑及位置。
- n 是當期可比較家數，至少 600 家。breadth 與 prior_breadth 是近三個月和再往前一段三個月的上漲占比。turbulence 是近期三個月與先前 24 個月的個股絕對月報酬中位數比值。先在當月跨個股取中位數，再在各期間跨月份取中位數，分母下限 0.001。
- regime_v19.state 回傳 advance、decline、mixed、reversal 或 stress。joint_v20 使用 V16 相同的估值條件，p_up 為嚴格高於期初收盤的模型機率，price 為中位數，interval80 為第 10、90 百分位。兩個對數變動與 correlation 只對正到期 EPS 分支有意義。
- selective_v21.direction 只在 selected 時為 1 或 −1。fold_range 表示逐月排除的上漲機率範圍，並非統計信賴區間。stress、unstable、low_confidence 分別表示高波動、排除月份後方向不一致與機率不足。缺市場快照回傳 missing_market，V20 和 V21 也可能沿用 V16 缺資料的原因。

[計算方式與回放](../research/hypogen2/desk_v21/README.md)列出估計限制。V18 仍走獨立端點。兩個端點的 core_version 都更新為 1.5，schema_id 維持不變。
