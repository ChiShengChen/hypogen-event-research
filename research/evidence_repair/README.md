# Evidence Repair Loop｜本機證據修復

[修復程式](../../research_app/evidence_repair.py) · [重播程式](replay.py) · [逐案結果與改寫紀錄](results.json) · [原始資料](../quality_cost_v1/README.md) · [V21 驗證規則](../verification_v21/README.md)

固定 286 張草稿與模型覆核決定，V21 通過 62 張，加入修復後通過 67 張。**100 張因數字或引文問題未通過的草稿中，5 張修復成功，95 張仍未通過。** 其餘 123 張遭模型否決、1 張覆核修補格式不符，均未進入修復。沒有新增模型呼叫。

## 啟用

在原本 live 或 codex 服務設定環境變數並重啟。預設關閉。適用於 V17 至 V20 交叉覆核流程。以下以 V20 為例。

```bash
export RESEARCH_HYPOTHESIS_VERSION=v20
export RESEARCH_EVIDENCE_REPAIR=on
export RESEARCH_REPAIR_MAX_ROUNDS=2
export RESEARCH_REPAIR_TOKEN_BUDGET=3000
export RESEARCH_REPAIR_LOCAL_RETRIEVAL=on
export RESEARCH_REPAIR_REWRITE=on
```

啟用修復會自動啟用 V21 數字驗證，並將參數加入快取身分。關閉修復後，獨立的 RESEARCH_EVIDENCE_VERIFICATION 開關仍然有效。若只想保留 V21，設定 RESEARCH_EVIDENCE_VERIFICATION=v21 與 RESEARCH_EVIDENCE_REPAIR=off。

- 每張最多 0 至 5 輪，預設 2 輪。所有立場共用單份報告的預算，預設 3,000。以每輪變更與相關引文序列化後的 UTF-8 位元組數作為保守的 token 上界，超過預算就不套用。這是本機處理的文字量限制，模型收費仍以各次實際收據為準。後續提問可能因保留內容不同而改變長度。
- 關閉 LOCAL_RETRIEVAL 時只做可驗算的局部格式改寫。關閉 REWRITE 時只能替正文補引文 ID。兩項都關閉便無可採用的修改。RESEARCH_REPAIR_EXTERNAL_SEARCH 僅支援 off，RESEARCH_REPAIR_NUMERICAL_VERIFICATION 僅支援 on。設定成相反值會明確報錯。
- 這一版採用規則式改寫。它不向網路查資料，不重新要求模型推論，也不重新決定多空方向。原來的自動提問流程保留。

## 哪些可以修

1. 先按 V21 檢查。僅處理覆核同意、數字或引文未過關的卡片。保留原始回答，在副本上修改。
2. 從截止日前已取得、非合成且明確標示為揭露的段落中尋找來源。數字必須至少兩位、在候選池只出現於一段、指標可對應，且該段須屬於草稿曾引用的文件。正文至多四個引文，不移除舊引用。覆核文字補引只作用於該欄。
3. 對特定帶括號的價量乘除式標明減數。當資料符合既定格式，可由合併營收和營業利益推得隱含費用，或用同一文件、同季的總費用及燃油費用拆解非燃油費用。這些格式取自航空資料，尚未驗證其他產業。
4. 每一輪都重新執行完整單卡檢查，含原始引文、期限、反證、算式和門檻。驗證失敗時保留原始淘汰理由。已通過的假說在去重時優先。沒有進展、到達輪數或預算上限就停止。

在報告的 `competition.evidence_repair` 可查詢各立場的修復嘗試、初始錯誤、每輪改寫、預算、停止原因及實際保留清單。原始草稿在 `competition.drafts`，成功修復前的覆核決定在 `attempts[stance].original_review`，最終卡片在 `stance_cases`。

## 逐版本結果

| 節省設定 | 送審 | V21 | 進入修復 | 修復後 | 淨增 |
|---|---:|---:|---:|---:|---:|
| 關閉 | 48 | 17 | 12 | 18 | 1 |
| V2 | 48 | 10 | 16 | 11 | 1 |
| V5 | 47 | 9 | 15 | 9 | 0 |
| V6 | 47 | 9 | 15 | 9 | 0 |
| V7 | 48 | 10 | 20 | 12 | 2 |
| 等段數隨機 | 48 | 7 | 22 | 8 | 1 |
| **總計** | **286** | **62** | **100** | **67** | **5** |

三張補強覆核欄位的引文，另兩張釐清乘式中的減號。按公司年度及完整呼叫序列去重後，239 張中從 53 張增至 58 張。V5 與 V6 共享同批回覆。這是開發樣本的離線重播，沒有重新生成，也沒有重新盲評。保留增加不能證明推理品質、預測準確率或投資報酬改善。

## 2024 AAL 的查核範例

V7 觀望卡原先用第一季資料檢查成本，但第二季營收門檻 14,055 缺少對應的上年第二季基準。修復在該欄補上 prior:a，並用同一份第一季披露的 q1:b 和 q1:f 拆解費用。金額單位為百萬美元。

| 項目 | 上年第一季 | 本年第一季 | 變化 |
|---|---:|---:|---:|
| 合併營業費用 | 11,751 | 12,563 | +812 |
| 燃油費用 | 3,167 | 2,980 | −187 |
| 非燃油營業費用 | 8,584 | 9,583 | +999 |

燃油費用減少 187，仍不足以抵銷其他營業費用增加的 999。這項拆解只能說明已披露的第一季。第二季是否延續，仍要查當季數據。

## 重現

沿用原評測環境與 study.zip，包含 tiktoken 及對應詞表。

```bash
python -m research.evidence_repair.replay
python -m pytest -q tests/test_evidence_repair.py tests/test_evidence_verification.py tests/test_competing.py
```

## 封存重播的版本差異

原始重播使用「隱含營業費用」。目前線上報告使用「隱含營業總成本及費用」，離線比對相差 12 個 token。兩次均為 286 張、62 → 67 張通過。獨立執行的 replay.evaluate() 固定原始名稱，仍逐案比對原封存 results.json，未修改原始評分或預期值。
