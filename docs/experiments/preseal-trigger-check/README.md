# Hypogen 封存前改判條件檢查
正式版 #61。單一改動是在查證前檢查題面是否已決定完整改判條件。只有判定已決定時才改寫，其餘逐字沿用。

## 封存條件回放

24 條來自 #67 的條件。Terra 與獨立 Astra 都只看到原題面、暫判與條件。兩者都標記已決定 0 條，僅 Terra 標記 0 條，僅 Astra 標記 0 條，兩者都判仍需新資料 24 條。GEVI 的 Hypogen 條件，Terra 標記為 False，Astra 標記為 False。Astra 是模型參考標籤，沒有人工金標。[逐條原文與判斷](replay.csv)

## 新公司配對盲測

固定 12 家未用過的公司。Terra 使用 #61 產生每家公司共用的假說、三組問題與原始條件。候選版改寫 0/12 條。兩組以同一份當日 SEC 10-Q 為檢索範圍，最多六次查詢、一小時。逐字相同的輸入共用查證結果，以排除相同條件重跑的隨機差異。不同條件分開匿名查證，以 Astra 獨立檢索並盲審。

| 指標 | #61 原條件 | 加封存前檢查 |
|---|---:|---:|
| 有新證據支持的實質改判 | 3 | 3 |
| 有宣告改判但未獲封存規則支持 | 7 | 7 |
| 符合門檻卻未實質改判 | 0 | 0 |
| 研究員查詢次數 | 46 | 46 |
| 逐組歸屬的輸入與輸出 tokens | 1201835 | 1350677 |
| 每次成功改判的 tokens | 400,612 | 450,226 |

候選版獨勝 0 案，原版獨勝 0 案，配對差 +0.0 個百分點，雙側 exact McNemar p=1（無不一致配對時記 1）。樣本小，效果與安全性均未經確認。分母是公司數，雙臂共用的相同結果只提供一個公司配對。token 數包含各臂按獨立部署計入的共同生成、研究員查證與候選版檢查，不含獨立稽核；含快取輸入，不能換算為實付金額。

[逐公司結果與盲審理由](cases.csv) · [引用與 SEC 原文](evidence.csv) · [事先固定的設計](protocol.md)

## 重現

解開 audit.zip 後執行 python report68.py 以原始輸出重建報表。完整 10-Q 可透過 filings.py 重抓並核對 inputs/source_manifest.json 的 SHA-256。重跑模型需設定 Codex CLI、將 #61 research_app 加入 PYTHONPATH，使用相鄰的 q67 封存資料或直接讀取 replay/。模型輸出有隨機性。研究為歷史財報內檢索，沒有使用未來報酬或後續財報評估 180 天結果。

## GEVI and accounting scope

For the actual GEVI filing, revenue rose from $28,355 to $198,669 and total operating expenses rose from $445,641 to $1,106,073. Cost of revenue is one component of that total. Incremental expense minus incremental revenue equals $490,118, identical to the already disclosed increase in the operating loss. The original brief gave the two loss figures but omitted this classification. Another presentation could separately deduct cost of revenue, in which case the trigger depends on the unknown change in cost of revenue. Terra and the independent Astra reference both accepted these two possible presentations. Checking the statement establishes its classification, although the identity by itself gives little new information about the economic cause or persistence. The prior characterization of GEVI as unconditionally settled from the brief was too strong. [SEC statement of operations](https://www.sec.gov/Archives/edgar/data/894556/000164033424001286/gevi_10q.htm)

In a post-hoc diagnostic, adding an explicit inclusive accounting identity to the same GEVI brief triggered repair; adding an explicit exclusive definition with unknown cost-of-revenue change preserved the original. These artificial controls are excluded from both study cohorts. They check sensitivity to a stated assumption; they do not establish natural-case recall or real-world utility.

## Decision

正式版保留 #61。這 12 家沒有一條自然條件被改寫，無法估計改寫生效時的效果。每家公司額外執行一次檢查，使本輪部署口徑的 token 使用量增加 12.4%。下一步應測查證員如何處理反證與規則以外的新發現。7 次未獲原規則支持的改判涵蓋不同情形。Petco 的毛利降幅 $12.279m 低於規定的 $21.569m，卻仍朝原方向改判。CFN 的費用降幅同樣未過門檻，但查到毛利上升解釋了約 85% 的營業利益改善，支持另一個解釋。建議固定同一證據包，盲評「原門檻成立」「反證支持反向更新」與「其他發現」能否分別正確處理，保留有證據根據的新發現並避免錯算成原規則命中。
