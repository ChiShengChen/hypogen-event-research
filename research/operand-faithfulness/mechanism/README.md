# 跨公告誤差抵消的機制對照

本輪先還原歷史 benchmark，再用相同公告比較直接作答與舊 Harness。對每份 Harness 擷取，固定其他取值與算式，分開替換前次累計、最新累計或兩者，以檢查哪個位置造成差額失真。

歷史 12/12 組回傳重現，九次可計算回覆中精確抵消六次，替換兩側累計後 9/9 三數全對。同公告對照完成 14/14 次。舊版六家都少算 Q1，兩邊金額同額高估，差額正確；GoDaddy 因單位核對暫緩。只替換前後累計後，舊版由 0/7 回到 7/7，和純 Astra 同分。這批用先前評過的發行人隔離流程影響，獨立保留集仍待跑。

- [歷史重播報告](historical-report.md) · [來源和程式版本雜湊](results/historical-provenance.json)
- [固定公告對照](comparison-report.md) · [預註冊](bridge-protocol.md) · [發行人、完整公告與封存請求](results/bridge/sealed.json)
- [原始歷史回傳](historical/receipts.json) · [歷史逐案重播](results/historical.json) · [同公告對照帳本](results/bridge/execution.json)

## 離線重播

從本資料夾以 repo 的 Python 環境執行以下命令。需要本機 Git 歷史中的 `91ea253`。完整公告轉寫、原始擷取和還原 patch 已保存在此。

```bash
python replay.py
python bridge.py report
python render.py
```

歷史重播從指定 commit 匯出程式到暫存目錄，套用封存 patch，核對版本雜湊、公告、請求與台帳，再執行原算式。固定公告對照的原始回覆個別保存在 `results/bridge/calls/`。其正式啟動入口是 `python bridge.py run`，只派發封存且未啟動的呼叫。
