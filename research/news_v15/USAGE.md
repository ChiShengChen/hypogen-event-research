# V15 使用方式

Core 與 Desk 都提供 POST `/api/hypogen/v15/scenarios`。Desk 需要 analyst 權限。請把營收及財測等比例縮放至最新季營收為 100。負毛利可保留負號。history 每列依序為當季營收、當時提供的下季財測下限與上限。metrics 各欄依序為前季及本季，沿用同一基數。note 填入當下可用的營運證據。

```json
{
  "history": [[92,93,96],[95,94,97],[96,96,99],[98,99,101],[100,101,104]],
  "sector": "電子代工",
  "metrics": {"庫存":[62,63],"合約資產":[12,14]},
  "note": "雲端訂單增加，但客戶驗收尚未完成。"
}
```

以上為示例。第一次請求回傳 prompt，供本機 CLI 生成答案。第二次以原請求另加 reply 字串，內容為三列 JSON，每列依序含正整數百分點、營收指數及條件解釋。API 本身不呼叫模型，也不替使用者檢查外部資訊的公開時間或執行預算。extra_terms 可加產業詞彙。回傳 v15 為最終機率分布，各列為機率及營收，statistical 為關閉 AI 的配對基線，ai_weight 為 AI 權重，reason 是採用或放棄的原因。

## 重現結果

在專案根目錄安裝原有相依套件及 tiktoken。下列指令不會呼叫模型。

```sh
python -m research.news_v15.score > /tmp/v15-replay.json
cmp /tmp/v15-replay.json research/news_v15/results.json
python -m research.news_v15.transcripts > /tmp/v15-answers.md
cmp /tmp/v15-answers.md research/news_v15/TRANSCRIPTS.md
python -m unittest discover -s tests -p 'test_news*.py'
```

數值來源是 releases.json 內各 SEC 連結的財報附件。依 exhibits.json 所列檔名保存 HTML 後，使用 beautifulsoup4 執行以下核對。原始檔位元組可因網站更新而變動。

```sh
python -m research.news_v15.verify_sources /path/to/cache
```

trial.py 的 freeze 與 collect 僅供獨立新研究使用。既有 manifest、seal 和原始回答保留。使用新資料時需要新目錄、重新確認欄位和樣本數，避免覆蓋原實驗。
