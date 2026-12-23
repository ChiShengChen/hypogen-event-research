# 長篇假說

貼上一則公告，模型自己上網查資料，寫成一份假說。寫完自動存檔，之後可以在網頁回頭看。

## 開始

```bash
codex login status        # 先確認 Codex 已登入
RESEARCH_MODE=codex RESEARCH_CODEX_MODEL=gpt-6.2-astra \
  python -m uvicorn research_app.api:app --host 127.0.0.1 --port 8000
```

打開 <http://127.0.0.1:8000/workbench/briefs>，貼上公告標題或內文、網址，按「開始寫」。標題和網址填一個就能開始，盲測時兩個都有給。

- 寫作在背景進行，頁面可以關掉。一份最久 45 分鐘，超過就算失敗。
- 失敗會寫明原因，可以按「再寫一次」。服務中途關掉的，約兩分鐘後會標成中斷。
- 點內文的來源編號，會看到那一頁的網址和摘要。
- 同一則公告正在寫的時候再送一次，不會多跑一份。

這個服務沒有登入機制，請只開在自己的電腦上。

## 程式做什麼

每份假說只呼叫模型一次。指示是盲測用過的那一段，一字未改，全文在 `research_app/briefs.py`。模型可以開任何公開網站。

程式只做不需要模型的事：

- **附上官方數字。** 內文有 `2330-TW`、「股票代號：7907」這類寫法，或填了股票代號，就先讀公開資訊觀測站的月營收、股數與最近一期損益，編成 T1、T2 交給模型。美股代號則讀 SEC 財報的產品與部門營收，要先設定 `SEC_USER_AGENT`。讀不到不會擋住寫稿，頁面會寫原因。
- **標出可疑的引用。** 引用了卻沒列出來源的編號，以及網址沒有出現在搜尋紀錄裡的來源，會列在內文上方。
- **存檔。** 公告、內文、來源摘要、沒讀到的文件、官方數字和使用的模型，都存進 `RESEARCH_DB` 指定的資料庫，預設是 `output/research.sqlite3`。

程式不改模型寫的任何一個字。

## 為什麼這樣做

同一段指示在 12 個新事件的盲測裡，全部勝過原本分成十多次呼叫的流程，在那次測試裡用量約四分之一。[結果](../research/hypogen2/head_to_head/RESULTS.md)。舊流程還在 `POST /events/deep`，留著作比較，說明見[這份文件](../research/hypogen2/deep_brief/README.md)。

## 還不確定的事

- 盲測的寫手和評審都是 Claude。用 Codex 寫的品質還沒測過。
- 附上官方數字是盲測之後才加的，沒有比較過加了有沒有更好。
- 可疑引用只看編號和網址，看不出數字抄錯。關鍵數字請點開來源核對，尤其是法說會的 AI 摘要。
- 只適合現在的事件。模型會查到公告之後的消息，所以不能拿來回測。

## API

```bash
curl -X POST localhost:8000/briefs -H 'Content-Type: application/json' \
  -d '{"text":"公告標題或內文","url":"https://...","ticker":"2330"}'   # 馬上回傳編號
curl localhost:8000/briefs                                            # 全部，新的在前
curl localhost:8000/briefs/<編號>                                     # 內文在 brief，附來源的全文在 markdown
```

`status` 是 `running`、`done`、`failed` 或 `interrupted`。
