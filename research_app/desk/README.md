# Hypogen Analyst Desk V22

## 核對補充證據

分析師在新增預測中展開「原文查核與補查試算」，載入查核範例後按「查核並重算」。觀察出貨量錯季時，系統如何保留待查項目。亦可選草稿來源貼入原文，或匯入含 documents、archive 與 policy 的 JSON。只在提交的本機文件中查找。下載的查核紀錄包含引文，請保存在私人端。需要重算時，可單獨匯出試算輸入交給股鏡。這些動作不會自動變更送審內容。

## 先試一筆合成案例

1. 登入分析師帳號，選「新增預測」及「載入 V13–V22 整合範例」。試算不會建立紀錄。
2. 展開 V14 兩條路徑，比較訂單縮減和替代轉單造成的營收與 EPS 差異。V15 上半部呈現未來四季的市場隱含門檻，下半部比較當年度共識。
3. 將歷史查證策略從 V13 換回 V12 再試算。觀察第二問是否執行。預設 V12，總次數仍受 budget 限制。
4. 從草稿匯出至股鏡。檔案包含選填的事件、傳導假設、共識與來源，只交給可信任的主機。既有預測與前瞻登錄不重算。

[配對回放與限制](../../research/hypogen2/desk_v15/README.md) · [欄位與合成範例](../../docs/analyst-core-v1.md)

## V22 個股超額報酬

在整合範例按「試算，不留存」，往下找到「V22　十二個月超額報酬」。範例推估比上市股中位數高 1.09 個百分點，比同業中位數高 2.41 個百分點。兩者相差 −1.32 個百分點，代表產業相對市場的差距。若同業跌 10%，跑贏 2.41 個百分點仍是跌 7.59%。這些是合成示範值。

「移除預估 EPS」使用另一組事先訓練的係數。可以對照模型對預估獲利的敏感度。保留月底 pricing 即可試算，移除 research_options.market 只會關閉 V19 到 V21 的市場分布。缺少 V16 估值條件時不顯示超額數字。已封存的報告保留原內容。

[同業與市場回放](../../research/hypogen2/desk_v22/README.md) · [共用 API](../../docs/analyst-core-v1.md)

## V19 到 V21

選「載入 V13–V22 整合範例」後試算。V19 顯示當月市場狀態、上漲家數比例與波動倍數。V20 顯示十二個月後股價的中位數、中央 80% 區間和上漲機率。V21 在模型方向機率達 60%、沒有高波動，且輪流排除每個訓練起算月仍維持同方向時才給方向。試把 research_options.market.turbulence 改為 1.25 再試算，可檢查高波動時停止判斷。

研究資料請提供月底 pricing 與同月 research_options.market。market 包含 month、breadth、prior_breadth、turbulence、n、published、obtained、source 和 locator。當期及前期上漲比例用 0 至 1。來源須在工作區允許的網域，樣本至少 600 檔。請核實交易日及當時資料是否已取得，系統不連線查證。省略快照會略過新估計，仍能產出既有報告。盤後 V18 仍使用獨立輸入。

機率未校準，名義 80% 區間在 540 筆回放中涵蓋 70.4%。選擇性預測只供研究。詳見[同案對照與六個額外起算月](../../research/hypogen2/desk_v21/README.md)。

## V16 到 V18

在 整合範例的研究區對照兩個十二個月估計。V16 直接估計價格，V17 拆開預測 EPS 與本益比。兩項都需要可比月底收盤、正的歷史與預估 EPS，以及基準月之前十一個月內至少五筆正本益比。2024 年 6 月以前不適用。兩者都未改善原來 200 筆的方向命中率。

財報已公布時，另開「新增預測」中的「V18　財報公布後的五日反應」，選「載入盤後合成範例」，再按「試算五日相對方向」。V18 只接受獨立的盤後資料。請核對台北時區、同公司去年同期 EPS 口徑、最近 21 個完整交易日的個股和指數收盤，以及各項 HTTPS 來源。提供的試算不發送外部請求，無法自行核實交易所休市日或來源真偽。僅有日期的公告須用當日 23:59:59，結果另列。

「匯出盤後資料給股鏡」會下載此次輸入。編輯資料後須重新試算才能再匯出。此區不會建立、送審或修改案件。只將資料交給可信任的主機。獨立包內附 examples/reaction.json 與 schemas/ReactionRequest.json。

## V11 與 V12


開啟「新增預測」後選「載入 V12 查證範例」，按「試算，不留存」。先看 V11 的營業費用率，展開可見影響路徑、試算與失效條件。V12 先查前年同期營業費用率，再查毛利率。將總次數改為 1，或將 JSON 裡的 `query_cost` 提高到 1 再試算，觀察查證順序與停止原因。這是合成案例。

每案先處理原有候選證據，再用剩餘次數讀取歷史比率。V8 不另加查證次數。V12 只在 2026Q2 起符合 V7 條件時查詢。提供八季資料可取得前年同期值，假說圖與查證仍從最近四季起算。正式預測維持原估。詳見 [Core 1.1](../../docs/analyst-core-v1.md) 與 [配對比較](../../research/hypogen2/desk_v12/README.md)。

## V9 估值與 V10 方向

V10 只在三種 EPS 路徑搭配三種估值倍數都支持同方向時列出情境邊界，其餘暫不給方向。

[四季獲利與估值回放](../../research/hypogen2/desk_v9/README.md) · [比較規則](../../research/hypogen2/desk_v9/PROTOCOL.md)

登入後選「新增預測」和「載入 V9 估值範例」，再按「試算，不留存」。可比較首季變化消退、逐季減半與反向三條路徑，查看下一季判別門檻及十二個月情境價。V9 在五個起始季都落後股價持平，只做研究展示。正式單季預測、實績對帳與核准條件維持原樣。

一般資料只要送入原有歷史四季，就能比較 EPS。估值另用選填的頂層欄位 `pricing`，不傳入營運模型。請照合成範例填同一公司 `code`、與報告一致的曆月月底 `as_of`、當月最後收盤 `close`、近十二個月的正本益比 `history_pe` 和以四碼代號對應正本益比的 `peers`。必須有至少六個月跨三個曆季，以及五家同業且排除自己。附上允許網域內的 HTTPS 來源 `source` 和位置 `locator`。確認拆併股及每股資料口徑後才把 `comparable` 設為 true。服務不會代查市場資料或自動驗證同業資格。

## V7 與 V8

[V7](../../research/hypogen2/desk_v7/README.md) 顯示轉盈或轉虧排序分數與主要因素。[V8](../../research/hypogen2/desk_v8/README.md) 列出損平線、兩種情境與查核建議。請提供連續八季同口徑報表以試算前年同期比率。原版合成範例早於研究評估期，只展示情境。兩版均未通過正式升級門檻。

## 共用財報 API

試算與送審共用 Hypogen Core v1.5。可展開 V1 財務假說，對照追加證據後的單季 EPS。草稿的「匯出股鏡試算資料」只匯出財報封包、產業、已知及待查證據、次數上限、選填的查證成本、月底估值和研究選項。檔案含來源與財務數字，請在可信任的環境使用。股鏡無法讀取 Desk 的私人校準與覆核紀錄。

## V5 與 V6

CSV 核對會顯示三個月合計、季報、差額和容差。預覽與送審同步保存 V6 毛利率試算，當季已知兩個月且沒有獨立指引或成本證據時才計算。以原估、上季與去年同季毛利率的中位數重算 EPS。主報告、審核、轉折、校準與實績對帳仍用原版。既有紀錄不回填。

這是給台股研究團隊試用的本機研究台。分析師可以先試算，再交給另一人覆核。讀者只看已核准的報告。研究台可用合成案例走完流程，無須模型 API 或網路資料服務。主程式只監聽本機。未開放收費、下單、推送、公開託管或自動發布。

## 十分鐘試用

請使用 Python 3.12。獨立包解壓後進入有 `requirements.txt` 的目錄。在完整專案內則從專案根目錄操作，套件清單改用 `research_app/desk/requirements.txt`。安裝套件需要可用的 Python 套件來源。以下是 macOS 或 Linux 的操作方式。

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m research_app.desk init
python -m research_app.desk serve
```

Windows 可使用 `py -3.12 -m venv .venv`，接下來將每個 `python` 換成 `.venv\Scripts\python.exe`，不需執行 source。首次使用前請確定僅目前使用者能讀取家目錄的 `.hypogen-desk`。試用包以 Linux 上的 Python 3.12 驗證。日後只需執行 serve。若埠號占用，請加 `--port 8732`。

1. 開啟 [本機研究台](http://127.0.0.1:8731/)。第一次初始化時，`~/.hypogen-desk/onboarding.json` 會有三把隨機金鑰。Windows 的路徑在 `%USERPROFILE%\.hypogen-desk`。請用本機文字編輯器開啟，不要放進網址或送到聊天工具。
2. 用 `analyst` 的值登入，按「用合成範例開始」。將複查次數從 0 調至 3，每次按「試算，不留存」。合成 EPS 由約 −0.025 元轉為 0.185 元。毛利率改變了盈虧方向，稅後收益又增加 0.12 元，補入量的證據只改變量價拆解。
3. 按「鎖定預測並送審」。以 `reader` 登入檢查案件不可見。再切換 `reviewer`，比對資料、核對各項風險、填寫至少六個字覆核意見。可先退回，讓分析師連回原稿修訂，再核准新稿。
4. 核准後讀者可以下載去除送審原文和內部意見的 JSON，也能列印。覆核者可再登錄一次實績。範例有合成實績 0.19 元。正式資料須自行核對原公告與 EPS 類別。鎖定後無法在介面內覆寫，錯誤實績的更正流程尚未開放。
5. 打開 `Hypogen-Desk-V4.html`，查 180 案的歸母口徑、股數與差異，切換月份或篩選未納入原因。
6. 舊版離線回測頁 `Hypogen-Desk-V3.html` 可直接用瀏覽器開啟。切換樣本、月營收可見數、績效指標和合成複查步驟。這個頁面沒有登入功能，也不連結案件資料庫。

## 小組作業

單機示範可由一人分別登入三個角色。真實試點須由管理員分別發給不同人，並停用示範帳號。曾經接觸共用初始金鑰的人不能因此獲得正式批准身分。建議另開全新的私人目錄，所有命令都加上同一個 `--directory`。研究台只接受本機連線，不應開放對外網路、隧道或與舊研究服務共用公開網址。

先停止服務，再執行下列帳號管理命令。新增和輪替會在私人目錄產生獨立的 `enroll-*.json`，只向相應的人交付 token 後移走該檔。停用時名稱永久保留。所有設定變更均須重啟。

```sh
python -m research_app.desk.admin issue --name chen --role analyst
python -m research_app.desk.admin issue --name lin --role reviewer
python -m research_app.desk.admin issue --name wang --role reader
python -m research_app.desk.admin revoke --name analyst
python -m research_app.desk.admin revoke --name reviewer
python -m research_app.desk.admin revoke --name reader
python -m research_app.desk serve
```

需要換發金鑰時，停機後執行 `python -m research_app.desk.admin rotate --name chen`。移走舊的 `onboarding.json` 與交付檔。程式每次啟動讀取 `settings.json` 的帳戶摘要、工作區資料網域和稽核金鑰。請加密備份設定檔並分開保管。不要覆寫 audit_key，否則舊紀錄無法通過驗證。可於 domains 增列工作區及核准的確切網域，再用 `--workspace` 建立該組人員。預設工作區 pilot。服務的權限隔離限於應用層，能直接操作資料庫、主機或設定檔的人仍受信任。

## 匯入財報 CSV

分析師按「新增預測」後，下載 CSV 範本，保留標題和欄位順序。可先將範本直接匯回，檢查八季資料，接著按試算。CSV 範本沒有另附 JSON 示範中的三項補查證據，結果會不同。支援 UTF-8 和 BOM，上限 64 KiB。請將四位代號設為文字，數字不含千分位。每列可填不同來源，不會下載或執行檔案內的內容。

| 欄位 | 要填的內容 |
|---|---|
| origin、code、issuer、sector、target、as_of、unit | 全檔一致。研究用 research，單季形如 2025Q3，日期如 2025-09-20，金額可選 TWD_k 千元或 TWD_m 百萬元 |
| kind、period | 首列 event 填預測季，month 填 YYYY-MM，quarter 或 ytd 填歷史季。歷史季按時間升序 |
| published、obtained、source、locator | 每列分開填公告日、取得日、完整 HTTPS 網址及頁碼或表名。取得日不能早於公告或晚於研究截止日 |
| revenue、news | 事件列為季初公告中的前季營收及摘要，月列填月營收，季表填該列的單季或年初累計營收。摘要只填事件列 |
| gross、operating、net_group、noncontrolling、net_owner、preferred | 毛利、營業利益、合併淨利、非控制權益損益、歸母淨利及特別股股利。後者不為零時暫停，須另核普通股分子 |
| basic_eps_q、weighted_shares_m_q | 一律是單季基本 EPS（元）及單季加權平均股數（百萬股）。即使選擇千元，股數仍以百萬股填寫。股數可留白，系統會標明反推或不可用 |

至少 24 個完整歷史月份、4 個連續歷史季。每季營收與該季三個月之和核對。年初累計只在同年度相鄰 ytd 間差分金額，不對股數或每股數做差分。累計列必須從 Q1 開始。每一列都要滿足合併淨利減非控制權益等於歸母淨利。若原始揭露精度造成差異，請查更細的來源，不能填補推測值。試算和送審會重新解析 CSV，比對公司、口徑和財報。修正原始數字請重新匯入。來源網域採工作區白名單。分析師和覆核者可讀原始 CSV，讀者只會看到報告中的查核表及出處。摘要對應送審的 UTF-8 文字，瀏覽器讀取時可能移除 BOM。對帳時請填同一單季歸母淨利和基本 EPS。

## 匯入與資料邊界

- 按「下載範本」取得合成 JSON。實際資料需將 `origin` 設為 `research` 並更換所有合成欄位。網域只接受清單中的完整 HTTPS 主機名。來源通過格式檢查不代表已驗證公告內容或取得授權。歷史月表只有年度來源，個別修訂時點須另查。
- `data.packet` 使用單一四碼公司、曆年季度、新台幣百萬元、百萬股、每股新台幣。`eps_basis` 可用 basic、diluted、reported，請在同案固定口徑。額外股價欄位 market 不得提供。quarters 至少提供連續四個單季，公告日在當季結束後且不晚於研究日。歷史月營收加總與季報容許差為 5 百萬元與月總和 0.1% 兩者較大值。查不到可靠股數時會阻擋核准。
- `sales.brief` 含同公司前季的事件、連續歷史月營收和目標季。`sales.observations` 為當季已見月報，另附可見日。V2 與 V3 共用此營收及股數基礎。正式核准及實績對帳只涵蓋單季損益。
- `data.evidence` 是已知的獨立證據。`catalog` 是可供查找的候選。兩者合計每個欄位只允許一個值，須附同公司、同季、來源、定位、發布日和取得日。當 `published ≤ obtained ≤ as_of` 才可用。補查上限由 `budget` 控制，0 至 5 次，與已知的月營收筆數分開計。系統依當下疑點選取可用證據再試算，不自行上網搜尋。
- `volume_ratio`、`price_ratio`、`unit_cost_ratio` 相對上季以倍數輸入。`gross_pct` 是毛利率百分點。`below_delta_m` 是相對原基準的業外及稅後淨增額。量乘價須與預估營收相容，若有衝突請先處理產品組合、匯率或認列差異。無獨立證據時保留多解。所有 EPS 拆分是條件假說。
- 所有來源與各步變化可以展開檢視。提交後的原始封包與覆核記錄分開保存。校準只考慮同工作區、同模型與月數、同日建立、公告前核准、後續入帳且對預測日可見的舊季度。合成與補登案例都不加入。服務不內建歷史回放的擬合結果，剛開始可能持續提示校準不足。

## 介面與驗證

同一主機的 HTTP API 使用 `Authorization: Bearer <個人金鑰>`。POST 只接受指定 Content-Length 且不超過 256 KiB 的 application/json。完整格式可用 `python -m research_app.desk.schemas` 在本機匯出。範本只含合成資料。

| 呼叫 | 用途 |
| --- | --- |
| GET /health | 最小化存活檢查，不回傳案件內容 |
| GET /api/me、GET /api/sample | 取得自己的身分和合成範本 |
| GET /api/intake/template | 分析師下載 CSV 範本 |
| POST /api/intake | 傳入 csv_text，取得 submission 與 audit，核對階段不寫入案件 |
| POST /api/hypogen/v1/analyst | 分析師無狀態試算。使用 AnalystRequest，保留來源網域檢查，不載入工作區校準，不寫入案件 |
| POST /api/preview | 分析師試算，不寫案件。取得 preview_digest |
| POST /api/records | 分析師以 request_id 登錄。介面附 X-Preview-Digest，若資料或試算變更會拒絕。相同 request_id 和內容重試只保留一案 |
| GET /api/records、GET /api/records/{id} | 依工作區與角色讀取。清單可設 limit 和 offset |
| POST /api/records/{id}/decision | 覆核者提交目前版本 seal、核准或退回、意見和逐項確認 |
| POST /api/records/{id}/settlement | 覆核者核對已核准版本、公司、季別、口徑與實績 |

分析師只能查看自己的案件。覆核者可看同工作區全部案件，不得核准自己送審的版本。讀者只能看核准或已對帳的版本，仍能查看必要的歷史數字、作者及來源連結，請勿放入敏感資料、授權憑證或有時效簽章的網址。匯出後檔案脫離系統權限，請按內部規則保管。

## 備份與復原演練

請在私人磁碟中選一個尚未建立的目錄，備份由 SQLite 取得一致快照。每案紀錄使用 HMAC-SHA256 串接，每份收據涵蓋完整案數、事件數及末筆摘要。請把收據另存到獨立受控的位置，設定檔與備份分開存放。驗證可檢出內容不符或與收據不符的截尾。掌握主機與稽核金鑰的人仍可重建紀錄，沒有外部可信時間戳或不可變存放保證。

```sh
python -m research_app.desk backup --snapshot "$HOME/hypogen-snapshot-01"
python -m research_app.desk verify --snapshot "$HOME/hypogen-snapshot-01"
```

還原演練請選沒有既有資料庫的新私人目錄，只從受控位置放回正確的設定檔。下列範例適用於 Linux，目標磁碟須支援硬連結。還原拒絕覆蓋現有資料庫。核對收據、案件數和最近案件內容後再決定是否切換。

```sh
mkdir -m 700 "$HOME/hypogen-restore-01"
install -m 600 "$HOME/.hypogen-desk/settings.json" "$HOME/hypogen-restore-01/settings.json"
python -m research_app.desk restore --directory "$HOME/hypogen-restore-01" --snapshot "$HOME/hypogen-snapshot-01"
python -m research_app.desk serve --directory "$HOME/hypogen-restore-01" --port 8732
```

獨立包可執行 `python -m pip install -r requirements-test.txt` 及 `python -m pytest -q tests/test_analyst_desk.py tests/test_analyst_intake.py`。完整專案另有模型與回放測試。

## 對外提供服務前

1. 補足原始公告與修訂時間、資料使用權、歸屬母公司損益和加權平均股數。建立獨立量價真值及前瞻評估，避免從總營收推定唯一量價。
2. 保存原先鎖定的預測，另開 V3 前瞻批次。逐案檢查轉折漏判、誤報、棄判、人工處理時間及區間寬度與涵蓋。回測的平均改善不足以保證穩定性。
3. 上線前另做身分整合、短效憑證、傳輸與儲存加密、外部稽核、帳號異動紀錄、資料保留與更正流程、負載與復原演練、安全及法遵審查。目前使用單機 SQLite、長效本機金鑰與手動來源核實，未提供網際網路服務的可用性保證。
