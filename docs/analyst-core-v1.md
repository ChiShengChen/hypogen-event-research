# Hypogen Core v1 共用財報 API

Desk 與股鏡使用同一個 [analyze](../research_app/analyst_core.py)。研究服務提供 `POST /api/hypogen/v1/analyst`。Desk 也在相同路徑提供需要分析師憑證的無狀態試算。兩者接受相同 JSON，回傳 `schema_id = hypogen.analyst.v1`。API 版本與研究模型 V1 到 V8 分開管理。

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
| `budget` | 允許追加的次數，整數 0 到 5，預設 2。沒有可回答的問題就停止。 |

每筆補充證據需有 `code`、`period`、`field`、`value`、`source`、`locator`、`published`、`obtained`。支援出貨量、單價、單位成本相對上季的倍數，以及毛利率百分點與稅後增額。日期須滿足發布日 ≤ 取得日 ≤ 研究截止日。服務只讀請求中提供的資料，不會開啟來源網址。

| 回傳欄位 | 用法 |
| --- | --- |
| `annual` | 原始報表的四季財務情境，含 `hypotheses` 的機制、數字主張、反例與查證條件。 |
| `singleQuarter` | 單季 V2、V3、驅動因素、損平線、風險與後續查證。正式單季 EPS 讀 `v3.eps`。其中 `budget` 沿用 V3 的已知月營收筆數。 |
| `driverEvidence` | 實際採用的證據，包含原有和追加兩部分。 |
| `research` | `rechecks` 記錄每次查證前後的 EPS 與解釋，`unused` 僅列未查的欄位名。V6 毛利率試算、V7 轉折排序與 V8 查證建議保留為研究結果。 |

## Desk 與股鏡的分工

- [Desk](../research_app/desk/README.md) 在試算及鎖定時直接呼叫相同的 Python API。只有工作區內符合時間限制的已結案紀錄可參與校準。預覽摘要、CSV 核對、角色權限、覆核與實績保存都留在 Desk。HTTP 請求無法注入這些資料。
- 若要對照兩端，從 Desk 草稿選「匯出股鏡試算資料」，在股鏡「分析師試算」匯入。相同資料、模型版本與校準條件應產生相同結果。若工作區已有校準樣本，可用 Desk 的無狀態 API 做對照，或檢查 `singleQuarter.weights.global_n`。
- 股鏡的運算主機可設定 `STOCKLENS_HYPOGEN_PORT=8000`，或直接使用經版本核對的本機 Hypogen 程式。設定連接埠時只會連到同一台電腦的研究服務。不要把 Desk 憑證交給股鏡。股鏡保留市場資料、估值與回測。
- 這一版統一財報試算與證據選查。既有開放式事件研究、歷史回放、收據查核與價量選擇器保留各自的入口。研究比較不會覆寫已鎖定的預測。

## 驗證

```bash
python -m pytest -q tests/test_analyst_core.py tests/test_analyst_desk.py tests/test_desk_shadow.py tests/test_desk_v7.py tests/test_desk_v8.py
python -m research_app.desk.schemas
```
