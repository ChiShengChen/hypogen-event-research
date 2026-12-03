# P3-06：精確封存請求的工作者交接

日期：2026-12-03（Asia/Taipei）。這組文件是**工程設計與驗證紀錄**，在實作及合成測試後整理；不是在模型比較前登記的實驗協議。P3-06 的 live 生成、live 評審及新實驗工作者啟動均為 **0**。機器可讀界線見 [protocol.json](protocol.json)。

## 要修正的已觀察問題

[P3-05 報告](../v2-development-comparison/report.md)記錄：控制端交付了當輪精確絕對路徑，直接 Astra 工作者仍回報以萬用字元選到了歷史 P3-03 請求，沒有產生當輪有效回答。錯檔選取的細節來自工作者自述，沒有獨立讀檔軌跡可證明；可確認的是當輪回答缺件，以及兩次啟動後無法在原八次上限內完成六生成加兩評審。

這次只改共同交付介面：由控制端為已登記的單次分派建立固定工作包，讓工作者透過指定讀取器取得經驗證的那一份請求。工作者不必尋找請求，也沒有替代檔案、歷史包或重新取得 seal 的 fallback。它不提供較好的研究答案或 Hypogen 專屬品質提示。

P3-05 保持已結束且不完整；其失敗、已接受回答、來源、分數缺值及原始封存均不修改，不以新 helper 重啟或重算。P3-03 的紀錄亦不改動。

## 交付順序

1. 未來另行登記的比較先固定已合併程式、資料角色、方法、共同模板、helper 與 schema 雜湊，建立明確 `action_contract_version=2` 的全新 trial。此工作單元不建立 live trial。
2. 控制端為當下確定的 request ID 分配全新 worker identity，呼叫原生 `register_dispatch` 留下 pending 紀錄。先登記，再呼叫 `prepare_handoff`；helper 不自行建立 worker 或分派紀錄。
3. `prepare_handoff` 用完整原生 `trial.verify()`、當下 pending dispatch 與已封存 stage／evaluation request 驗證來源，獨占建立唯一 job。它複製原 request bytes，不重新產生或改寫研究請求。
4. 控制端保存回傳資料，把**字面 job 絕對路徑、外部 expected manifest seal、字元數、固定 response 路徑**與相同[工作者模板](worker-delivery.md)交付給對應 worker。expected seal 由控制端提供，不能讓 worker 從想讀的 manifest 自行取代。
5. 工作者只用給定 job 與 seal 呼叫 reader，以有界 Unicode 字元範圍讀完該包，再獨占寫出一份 UTF-8 JSON。reader 每次都重新確認目前仍是同一個 pending dispatch；錯包、改包、舊包或 copied job 在輸出內容前拒絕。
6. 控制端以 `response_path` 驗證固定輸出位置後，交給原生 `ingest_generation` 或 `ingest_review`。保留實際原始輸出與接受／失敗紀錄，不修補 JSON、不改 hash、不補答案、不重新評分。

helper、API、CLI 與 schema 對兩臂的三階段生成及兩份匿名評審相同；研究內容及評審規則仍由各自原封存包決定。匿名評審的 stdout 只包含已封存匿名包，不加上 worker identity、manifest、方法映射或其他控制端資訊。

## 具體封存與拒絕界線

每個 job 的固定檔名為 `manifest.json`、`request.json`、`response.json` 與 `reads/`。路徑由 trial、pending dispatch serial 及 request SHA 決定。manifest 綁定 trial seal 及其原檔 hash、implementation commit、v2、request ID／種類／body hash／file hash、stage 或 evaluation seal、dispatch serial／worker／dispatch file hash，以及 helper source hash。精確欄位列於 [protocol.json](protocol.json)。

job 建立採獨占方式；已存在或只建立了一部分的 job 都不能覆寫、重新指向、換 worker 或安靜重用。每次成功準備 range 另獨占新增一張收據。原 trial 的輸入、方法、request 及歷史結果保持原樣。完整原生 verifier 的檔案盤點不是替工作者搜尋另一份 request。

讀取器拒絕 symlink 與非普通檔案；相同 bytes 的 symlink 也不接受。指定包的 bytes 在記憶體中驗證後，直接從同一份已驗證 buffer 切出輸出，不再重開檔案、不經 JSON 重排再顯示。CLI 驗證失敗的 stdout 為空，stderr 使用固定訊息，避免原生 JSON／Pydantic 例外帶出私有輸入。輸出傳輸本身失敗另用不同錯誤，不能將可能已傳出部分內容的情形稱為「沒有輸出」。

共同契約、原生驗證及檔案開啟防護並不形成 OS sandbox。工作者仍可能違反指示讀其他可存取路徑；helper 無法證明沒有發生。多檔案盤點及原生驗證也不是對惡意並行改檔的原子快照。live job 絕對路徑刻意固定，複製 job 不會形成有效新交付；歷史 trial 的可攜重播仍使用原 runner。

## 收據的證據範圍

range 收據記錄同一個 manifest seal、request／packet hash、起點、要求長度、實際終點、總字元數及 range UTF-8 hash。預設每次 12,000 Unicode 字元，上限 24,000；不是 bytes、tokens 或使用者看到的字形數。區間以零起點、右端不含表示。

收據表示 helper 已驗證並準備該 range；它在傳輸前寫入，**不證明 stdout 已完整送達、工具沒有截斷、worker 讀完全文或真正注意／理解內容**。重疊讀取不能相加成 coverage，也不是額外獨立樣本。`response_path` 不要求或宣稱完整閱讀；輸出獨占寫入屬共同 worker 契約，helper 不推斷 worker 的全部寫檔行為。

## 工程驗證與評估不變量

新[測試](../../../tests/test_fresh_generation_handoff.py)使用虛構 fixtures，原始 focused run 為 42 passed、1 個環境套件 deprecation warning；獨立工程 probe 另通過 9 個檢查。覆蓋正確生成／評審交接、另一份合法 request 的誤置、缺檔不 fallback、seal／身分／dispatch 篡改、重試後舊包、跨 trial copy、symlink、原輸入不變、range、私有錯誤訊息抑制與 native ingest 的原始 UTF-8／CRLF／尾端空白保存。整合後執行結果由控制端另行記錄，不能把原結果改稱整合版執行。

原測試 stdout 及獨立 probe 原始程式／stdout 可由當時工具紀錄回復，必須標記為事後保存的 transcript evidence。獨立 probe 的 temporary trial 與單張 sealed range receipts 已清除，不能宣稱保留了原始完整 receipt archive。這些工程檢查不估計 live 交付成功率，也不產生 Q／D／R。

[FG-1 至 FG-8](../fresh-generation-check/formulas.md)、[AC-1 至 AC-4](../action-contract/formulas.md)及 [P3-05 固定分母與門檻](../v2-development-comparison/formulas.md)不變。兩輪各自要求原量尺 ΔQ ≥ 0.5（滿分 12）、ΔD ≥ 0.5（滿分 8）、ΔR > 0，並通過全部既有逐案守門、違規不退步及 Hypogen 零違規。合法交付、42 個測試通過或 helper 收據都不能替代這些品質條件。P3-06 的 Q／D／R 效果值為 null，沒有新的比較成功判定。

## 後續 P3-07 的獨立登記

P3-06 合併後，確認實際基底，再另行提交並發布 P3-07 的比較協議，且在取得任何新模型輸出前封存。可先準備未發布草稿；草稿不是實驗登記或啟動。P3-07 如重用原六案，須明示為已暴露的 archival development；P3-03、P3-05 的暴露、失敗與缺值不會被重置。

未來 private execution seal 必須明確綁定 helper source bytes、本文件組的 schema／protocol、共同 worker template bytes、實際已合併 commit、資料及當前暴露紀錄。這些新增檔案**未被偷偷加入原生 v1/v2 的 `SEALED_FILES`**；補充封存是控制端在新協議中明定的責任，不能假定 native trial seal 已自動涵蓋。每次分派還要保存實際模板／launch 設定與 job／external seal 的對應。

未來完整設計仍是六生成加兩評審，共八個必要名額；總上限八次，所有失敗與重試都入帳，不提供額外隱藏名額。只要確認剩餘必要交付已不能在上限內完成，就停止新分派並保存已啟動者的實際結果。P3-06 本身不登記、啟動或計分 P3-07，也不改變正式確認要求或 production 預設。
