# V16 · 研究 API 與重現步驟

## Analyst 操作

Core 與 Desk 皆提供 POST `/api/hypogen/v16/scenarios`。Desk 要求 analyst 權限。API 計算方案和機率分布，CLI 實驗另由 trial.py 執行。下方為示範資料。

```json
{
  "as_of":"2025-01-15",
  "sector":"設備",
  "field":"庫存",
  "history":[
    [88,89,91,55,47],
    [92,93,95,56,52],
    [94,95,97,57,51],
    [97,98,100,59,54],
    [100,101,105,60,51]
  ],
  "products":[
    {"name":"A","units":100,"unit_price":5,"unit_cost":2,
     "delivered":0.8,"recognized":0.5,"discount":0.1,"evidence":"示範假設"}
  ]
}
```

- history 是由舊到新的五季，欄位為營收、當時的下季財測下限、上限、營業成本及另一項營運數字。全部同尺度，最新營收為 100。可使用正毛利的季度。例中營業成本 60 對應毛利率 40%。
- 初次請求回傳八個 options。第二次以同一請求加入 reply，例如 `[[25,1,"折價壓力"],[50,4,"正常交付"],[25,8,"高毛利品項增加"]]`。每列依次是整數百分點、編號、解釋，營收需嚴格遞增。輸出 final 以 0 到 1 表示機率。相同營收可能由不同成本及毛利率造成，選入兩個相同營收會觸發退回統計分布。
- counterfactual 可傳入另一份遮蔽後回答，以相同政策權重計算預測均值差。不要提供被遮蔽數值或其衍生類比給遮蔽組。兩次模型生成的差異包含抽樣變動。
- records 接受先前已公開的評分紀錄，每筆含 published 日期、key 分組、gains 三個數值。依次為統計損失減去 AI 權重 0、0.5、1 時的損失。用 news_v16.settle 產生，資料需同尺度。API 拒絕當日及未來答案，呼叫端需自行核對公開時間與去重。無歷史資料時以 50% 開始。
- products 支援按品項加總銷量、單價、折扣、交付、認列與單位成本。認列數量為 units × delivered × recognized，淨收入為認列數量 × unit_price × (1 − discount)。示例認列 40 件、收入 180、成本 80、毛利 100。此為簡化情境試算，未納入會計準則的逐案判定。沒有產品資料時不估造銷量和單價。
- evidence_pool 可提供多個欄位，每項含五季數值。以較早資料比較相似季度與平均偏差，用兩個歷史驗證點排序。有正改善時另顯示最優先查看的欄位與可比季度。這是探索工具，沒有在主盲測內擴充輸入。

## 盲測重現

使用專案相依套件、tiktoken 及 beautifulsoup4。從 repo 根目錄執行。重算時不需登入模型，首次載入 o200k_base 可能下載字典。

```sh
python -m research.news_v16.score > /tmp/v16-replay.json
cmp /tmp/v16-replay.json research/news_v16/results.json
python -m research.news_v16.diagnostics > /tmp/v16-check.json
cmp /tmp/v16-check.json research/news_v16/diagnostic_results.json
python -m research.news_v16.transcripts csv > /tmp/v16-cases.csv
python -m research.news_v16.transcripts ENPH
python -m unittest discover -s tests -p 'test_news*.py'
```

releases.json 提供每份 SEC 財報連結及原始 HTML 的 SHA-256。將各附件按「股票代號_申報日.ex」命名，例如 CRM_2023-08-30.ex。以下指令驗證檔案、連續季度、來源唯一性及五個數字。網站若更新 HTML，雜湊可能改變。

```sh
python -m research.news_v16.verify_sources /path/to/cache
```

每個批次以 prompts.json 的識別碼配對 seal.json。results.json 的 pos 從零起算。實驗開始前固定算法與問題。trial.py 的 freeze 和 collect 不覆寫現有註冊檔。重跑生成需在另一份研究目錄進行，不能據此取代首答。
