# P3 工程驗證與實驗重播

日期：2026-12-03（Asia/Taipei）。本頁將軟體驗證與真實實驗結果分開；fixtures 不算 Astra 跑分。

## 軟體測試

封存前完成以下四個測試模組：

- `tests/test_verified_check_core.py`
- `tests/test_verified_check_trial.py`
- `tests/test_hypothesis_evidence_e3.py`
- `tests/test_hypothesis_evidence_e3_live.py`

合計 **82 passed**，約 29.83 秒；有一項既有 anyio／pytest 9 的棄用警告。核心及原 E3 相關測試 45 個，新 runner 測試 37 個。使用專案已宣告的 pytest 版本範圍；執行環境的測試相依套件以臨時路徑提供，沒有改動專案 dependency 規格。

涵蓋共用兩臂輸入與 schema、未取得證據隔離、兩次行動上限、等待後取證、停止、既有重問驗證、原始／accepted 保存、來源收據 hash、逐階段與評審封存、匿名映射重建、嚴格評分型別及完整性、逐案／逐輪守門、NA 深度、兩種錯誤計數分開守門、資料竄改、失敗預算與已接受答案不可重抽。

測試中的八工作階段全流程使用明示的合成 fixtures，僅用來驗證接受／拒絕與計算邏輯。本輪實際八個 Astra 工作的資料另行封存。

## 真實資料重播

全部六個生成請求與兩個評審請求已依序派發、接受，無格式／運作重試。執行：

```bash
python -m benchmarks.verified_check_trial report --out output/verified-check-20261203
python -m benchmarks.verified_check_trial verify --out output/verified-check-20261203
```

`verify` 回傳：

```json
{"integrity_verified": true, "semantic_verified": false}
```

它重建封存請求、已接受行動與證據、兩份匿名映射及評分摘要。程式與方法在封存後保持不變。來源發布日與摘錄內容另外經原始來源核對；歷史可得性是 publication proxy，非歷史取得證明。

## 分離工程審查

未參與本輪實作的唯讀工程審查核對兩臂公平性、封存、無重抽、盲評投影、型別／分母、六個公式、公開範圍及測試對應，未發現阻擋 opt-in 研究工具整合的問題。該審查不是新的品質評分，也不計入實驗模型工作數。

審查特別要求保留兩個界線：匿名包沒有中間結論文字，故不能宣稱全過程無錯；runner 驗證 canonical accepted 資料，不是獨立 provider 出處認證。完整限制見 [report.md](report.md)。

第二位工程稽核者從 accepted 回答、實際 ratings 及匿名映射重新聚合，沒有使用 runner 的 `summarize` 作為算術依據。確認兩輪 A 深度總分 46、H 47，共同分母各為 6；兩臂 R@2 各 6/6，唯一差是 P3-03 的 verification 軸。逐案／逐輪門檻、行動計數與公開摘要一致。

該次額外稽核也確認 8/8 份 `attempt-raw.response_text` 解析後等於相應 accepted response／review，十二份 sealed files 同時符合 trial seal 與封存本機 commit，三個 stage seals、trial／evaluation seals 可重新計算。這是本次另做的讀取比對，不是把未實作的原始位元組驗證宣稱為 runner 功能，亦不構成 provider 認證。

公開文件另經獨立唯讀覆核：表格、失敗項、資源未知值及來源目錄一致；對私有問題、主張、引文與理由的長字串掃描沒有發現完整原文。公開摘要與私有衍生摘要逐位元組一致，SHA-256 為 `8acfeaa8f4ba0a6df35bd3161375239e1c2a7657e353d432fe9c40bfa1bc8b70`。依覆核建議將六案描述為描述性分母，避免暗示已證明統計獨立性。

本機測試與重播不等於 GitHub CI。遠端 required checks、review、head 與 base 在實際合併前另行核對，以該次 GitHub 回傳為準。
