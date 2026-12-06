# Hypogen｜新公告配對實驗與論文表格

Across 12 historical earnings announcements, Terra V12 plus the decision check produced 5 adjudicated updates versus 6 for Astra reflection (paired difference -8.3 percentage points, 95% bootstrap CI -58.3 to 41.7; two-sided exact McNemar p = 1.000).

**研究結論。** 改版在 5 案完成可覆核的改判，原版 V12 為 0 案。對 Astra 的配對比較有 4 案僅改版命中、5 案僅 Astra 命中。兩種一般反思與提示匹配對照均為 6/12；現有資料不足以主張 V12 候選本身有額外效益。雙面盲評較常選改版，顯示偏好分數和實際證據命中應分列。

## Methods

We evaluated five workflows on identical short summaries from 12 distinct listed companies, one announcement per company. Each generator proposed a single first-priority question without web access. The searcher recorded its baseline assessment and change condition before independently searching for evidence public by the announcement date. An independent masked Astra session used web access to adjudicate each record. Early stopping was permitted up to one hour. The prospective analysis lock was local and preceded generation; there was no public preregistration. The three previously inspected development cases were excluded.

主要比較在生成前固定為 G 對 A。V 與 G 共用同一份原生 V12 候選，P 與 T 共用反思候選。P、G 使用完全相同的當日查證指令，其提示分別接上兩種不同的候選。主要結果分母包含拒答與無效輸出。判定要求公告當日或更早的一手資料、輸入以外的新資訊、符合搜尋前的改判門檻，且足以改變營運判斷。

Search windows from the start of the locked-prior stage to completion of the search were 37 to 98 seconds. The separate adjudication time is excluded.

## Evidence-changing research questions on 12 held-out issuer announcements.

| Method | Issued | Updates | Yield, % [95% CI] | USD/event |
|---|---|---|---|---|
| Astra reflection | 12 | 6/12 | 50.0 [25.4, 74.6] | 0.0903 |
| Terra reflection | 12 | 6/12 | 50.0 [25.4, 74.6] | 0.0192 |
| Terra V12 | 12 | 0/12 | 0.0 [0.0, 24.2] | 0.0167 |
| Terra reflection + decision check | 12 | 6/12 | 50.0 [25.4, 74.6] | 0.0259 |
| Terra V12 + decision check | 12 | 5/12 | 41.7 [19.3, 68.0] | 0.0247 |

One observation per issuer and method. Updates are anonymously machine-adjudicated changes supported by dated primary sources. CIs are Wilson score intervals. Cost is generation-only, in USD at Standard API rates including cache reads and applicable repair calls.

## Paired contrasts against Terra V12 + decision check (G).

| Comparator | G only | Other only | Both | Neither | Diff., pp [95% CI] | Exact p |
|---|---|---|---|---|---|---|
| Astra reflection | 4 | 5 | 1 | 2 | -8.3 [-58.3, 41.7] | 1.0000 |
| Terra V12 | 5 | 0 | 0 | 7 | 41.7 [16.7, 66.7] | 0.0625 |
| Terra reflection + decision check | 1 | 2 | 4 | 5 | -8.3 [-33.3, 16.7] | 1.0000 |
| Terra reflection | 3 | 4 | 2 | 3 | -8.3 [-50.0, 33.3] | 1.0000 |

Discordant counts use the issuer as the paired unit. Positive differences favor G. Intervals are paired percentile bootstrap intervals (100,000 draws). The primary contrast is against Astra reflection; other contrasts are exploratory and unadjusted. Exact two-sided McNemar p values. Small-sample bootstrap intervals and exact tests need not agree.

## Preference after left/right reversal.

| G versus | G preferred | Other preferred | Tied twice | Inconsistent | Unavailable |
|---|---|---|---|---|---|
| Astra reflection | 7 | 3 | 0 | 2 | 0 |
| Terra V12 | 12 | 0 | 0 | 0 | 0 |

The same anonymous pair is rated twice in separate Astra sessions with reversed positions. A method receives a stable preference only if selected in both presentations. Inconsistent includes tie/win transitions. These are preference votes, not evidence audits.

## Event-level audited outcomes.

| Issuer | Release date | A | T | V | P | G |
|---|---|---|---|---|---|---|
| Costco | 2024-09-26 | 0 | 0 | 0 | 1 | 1 |
| NIKE | 2024-06-27 | 1 | 1 | 0 | 0 | 0 |
| Starbucks | 2024-10-30 | 0 | 1 | 0 | 1 | 1 |
| FedEx | 2025-06-24 | 1 | 1 | 0 | 1 | 0 |
| General Mills | 2024-06-26 | 1 | 0 | 0 | 0 | 0 |
| PepsiCo | 2024-02-09 | 0 | 0 | 0 | 1 | 1 |
| The Home Depot | 2024-02-20 | 0 | 0 | 0 | 0 | 0 |
| Target | 2024-03-05 | 0 | 0 | 0 | 1 | 0 |
| Best Buy | 2024-02-29 | 1 | 1 | 0 | 0 | 0 |
| Lowe's | 2024-02-27 | 1 | 1 | 0 | 0 | 0 |
| Dollar General | 2024-03-14 | 1 | 1 | 0 | 1 | 1 |
| Kroger | 2024-03-07 | 0 | 0 | 0 | 0 | 1 |

A = Astra reflection; T = Terra reflection; V = Terra V12; P = Terra reflection + decision check; G = Terra V12 + decision check. 1 denotes a qualifying update within the allowed time. All three preceding development cases are excluded.

## 搜尋與覆核敏感性

The search prompt requested at most six queries. Provider receipts logged more than six for 0 of 60 issued cards. Under a strict six-query sensitivity rule, counts for A/T/V/P/G are 6/6/0/6/5 out of 12. The primary protocol used the 60-minute cap.

| 組別 | 查證員自評命中 | 獨立覆核後命中 | 兩者相異案數 |
|---|---|---|---|
| A | 8 | 6 | 2 |
| T | 6 | 6 | 0 |
| V | 4 | 0 | 4 |
| P | 6 | 6 | 0 |
| G | 5 | 5 | 0 |

費用不包含查證、獨立覆核、盲評、搜尋工具或訂閱費。快取命中比例及 CLI 提示開銷可變。共用階段的用量在兩個方法的部署成本中各自計入。

## Limitations

This convenience sample emphasizes US retail and consumer-facing annual results in 2024, plus one FedEx release from 2025. Evidence in the omitted portions of the same release was eligible. Historical model exposure is unknown. Models generated each card once; position reversal measures judge consistency only. Astra served as searcher, auditor and preference judge in separate sessions. These outcomes measure immediate evidence yield; forecasting accuracy, sustained operating changes, and investor returns were not evaluated. Human inter-rater reliability and replication on prospectively sampled announcements remain open.

12 案無法支持等效或不劣結論。逐案差異相同時，百分位 bootstrap 會出現退化區間，不宜當作真實差異零不確定性的證據。

## 個案與查證紀錄

### Costco · 2024-09-26

本季為16週，去年同期17週。淨銷售額782億美元，年增1%。 [原公告](https://investor.costco.com/news/news-details/2024/Costco-Wholesale-Corporation-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Operating-Results/default.aspx)

- **A（未命中）** 截至 2024-09-26，所引公告仍不足以重算去年對應 16 週的全公司淨銷售額，因此無法檢驗對齊後的增幅是否明顯高於 1%。週均銷售額年增 7.29% 已在原判斷之內。新增的 5.4% 涵蓋可比據點，7.1% 僅涵蓋季末四週，均不足以改變營運判斷。 [覆核來源](https://investor.costco.com/news/news-details/2024/Costco-Wholesale-Corporation-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Operating-Results/default.aspx)

- **T（未命中）** 新增的 5.4% 是可比據點在對齊零售週後的銷售增幅。事前條件要求比較全公司所有據點相同 16 週的淨銷售額。雖可辨認去年多出的一週，但未核實該週的全公司淨銷售額，亦未核實扣除該週後的 16 週總額。因此，全公司對齊後的增幅高於 1% 仍是原有預期，營運判斷未改變。 [覆核來源](https://www.sec.gov/Archives/edgar/data/909832/000090983224000043/costex9918-k92624.htm)

- **V（未命中）** 事先設定的改判條件是下一季全公司淨銷售額按相同週數比較後持平或年減。第四季的購物頻次、每筆交易金額及毛利率只補充本季表現。截至 2024-09-26，下一季結果尚未公布，銷售延續成長的基準預期仍待驗證。 [覆核來源](https://investor.costco.com/news/news-details/2024/Costco-Wholesale-Corporation-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Operating-Results/default.aspx)

- **P（命中）** 截至 2024-09-26，Costco 已揭露原摘要未列的同週數比較。排除汽油價格與匯率變動後，全公司可比銷售年增 6.9%，比總淨銷售增幅 1.0% 高出 5.9 個百分點，達到事前設定的「高出數個百分點」門檻。這足以提高對本季既有倉店與電商合計銷售成長的信心。兩項指標的涵蓋範圍與調整方式不同，無法將全部差距歸因於少一週；成長能否持續仍待後續數據驗證。 [覆核來源](https://investor.costco.com/news/news-details/2024/Costco-Wholesale-Corporation-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Operating-Results/default.aspx)

- **G（命中）** 符合事前反證條件。每週平均淨銷售額年增 7.28%，只確認原先估算。改變判斷的是，銷售及管理費用占淨銷售額的比率上升約 8 個基點，排除汽油價格下跌影響後仍上升 2 個基點。事前條件以可比費用率上升為門檻，因此應降低對本季銷售成長已攤薄整體費用的信心。營業利益率改善主要來自商品毛利率上升。 [覆核來源](https://investor.costco.com/news/news-details/2024/Costco-Wholesale-Corporation-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Operating-Results/default.aspx)

### NIKE · 2024-06-27

第四季 NIKE Direct 營收51億美元，報表口徑年減8%，固定匯率年減7%。 [原公告](https://investors.nike.com/news-events/press-releases/detail/20/nike-inc-reports-fiscal-2024-fourth-quarter-and-full-year-results)

- **A（命中）** 截至 2024 年 6 月 27 日，已可判定批發是 NIKE 品牌第四季營收的主要緩衝。按報表美元計，批發年增 3.65 億美元，抵銷直營年減 4.38 億美元的 83.3%，超過事前設定的 50% 門檻。原摘要僅能確認直營下滑，兩份原始財報則足以量化批發的抵銷幅度，並核對出品牌總營收年減 0.62%。這些通路營收數字無法判定消費者是否轉往批發通路購買。 [覆核來源](https://investors.nike.com/news-events/press-releases/detail/20/nike-inc-reports-fiscal-2024-fourth-quarter-and-full-year-results)

- **T（命中）** 達到提高對當季自有數位通路需求轉弱信心的預設條件。財務長在 2024-06-27 法說會明確把流量偏弱列為數位業務未達標的原因之一，這是 Direct 總營收降幅以外的直接證據。同批經典鞋款在多品牌零售商仍以高比例原價售出，且銷售成長，使需求轉弱的判斷可限於特定通路。公司提到促銷增加及 Direct 毛利率下降，但未明確將後者歸因於促銷，因此未達下修整體獲利預期的條件。當日也尚無後續季度實績可驗證疲弱是否延續。 [覆核來源](https://s1.q4cdn.com/806093406/files/doc_financials/2024/q4/NIKE-Inc-Q4FY24-OFFICIAL-Transcript_FINAL.pdf)

- **V（未命中）** 截至 2024-06-27，NIKE 尚未公布後續季度的 Direct 營收，無法判定其報表口徑年增率是否高於 −8% 的改善門檻。同日法說會確認日韓已調整鞋款供應組合，但韓國女性休閒鞋的市場排名僅反映相對位置，無法證明該調整帶動 Direct 消費者購買件數增加。因此維持原判，後續營收改善與供應調整的效果均待驗證。 [覆核來源](https://www.sec.gov/Archives/edgar/data/320187/000032018724000028/q4fy24exhibit991er.htm)

- **P（未命中）** 數位營收跌幅大於直營實體店，NIKE 也確認 Direct 毛利率下降。但財務長將促銷增加列為數位銷售未達計畫的原因之一，未明確指出公司為清理 Direct 庫存而加深折扣，並因此拖累該通路毛利率。當日資料也未指出足以解釋主要降幅的一次性因素，或明確排除折扣對 Direct 毛利率的影響。兩個預設的改判條件均未達成，維持未定。 [覆核來源](https://www.sec.gov/Archives/edgar/data/320187/000032018724000028/q4fy24exhibit991er.htm)

- **G（未命中）** 截至 2024-06-27，可核實數位營收跌幅比實體直營店深，但本次搜尋未核實與本季分類及匯率口徑一致的去年第四季分通路營收基數。因此未達「數位年減金額占 NIKE Direct 總年減金額逾 50%」的事前判準。管理層對流量與促銷的說明提供了追查線索，營運判斷仍是「數位可能為主要拖累」。 [覆核來源](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000028/q4fy24exhibit991er.htm)

### Starbucks · 2024-10-30

第四季北美營收年減3%至67億美元，同店銷售年減6%。 [原公告](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q4-and-Full-Fiscal-Year-2024-Results/default.aspx)

- **A（未命中）** 交易筆數下降、平均客單價上升，符合事前對第四季的判斷。兩項數據補足了摘要，但未觸發改判條件，營運追蹤重點仍是既有門市的交易量能否回升。截至 2024-10-30，下一季季報尚未公布，延續預測仍待驗證。 [覆核來源](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q4-and-Full-Fiscal-Year-2024-Results/default.aspx)

- **T（命中）** 原摘要僅能判定北美同店銷售下滑。星巴克在事件當日披露，同一季度、同一北美同店範圍的交易筆數年減 10%，平均客單價年增 4%，符合事前設定的「交易筆數下降且客單價上升」條件。交易筆數減少是同店銷售下滑的主因，客單價上升則抵銷部分跌幅。因此，評估復甦時應優先追蹤北美同店交易筆數能否回升。 [覆核來源](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q4-and-Full-Fiscal-Year-2024-Results/default.aspx)

- **V（未命中）** 截至 2024 年 10 月 30 日，Starbucks 尚未公布 2025 財年第一季北美同店銷售年增率。預設條件要求該數值嚴格高於 -6% 才算降幅收窄，等於 -6% 也算預期落空。新增資料說明了第四季北美交易筆數與客單價的變化，以及美國促銷的客流表現，均無法檢驗下一季門檻，因此保留原判斷。 [覆核來源](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q4-and-Full-Fiscal-Year-2024-Results/default.aspx)

- **P（命中）** 原摘要只揭露北美同店銷售年減 6%。Starbucks 當日公告進一步證實，同一批北美同店的交易次數年減 10%，平均每筆消費金額反而年增 4%，符合事前設定的「交易次數下降、客單價上升」門檻。交易次數減少是同店銷售下滑的主要直接拖累，客單價上升則抵銷了部分跌幅。因此，評估復甦應優先追蹤北美同店交易次數能否回升。交易減少的原因仍待查明。 [覆核來源](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q4-and-Full-Fiscal-Year-2024-Results/default.aspx)

- **G（命中）** 原摘要只揭露北美同店銷售年減 6%。事件當日財報顯示，同店交易筆數年減 10%，降幅超過事前設定的 3% 門檻達 7 個百分點；平均客單價則年增 4%，部分抵銷交易筆數下滑。這項拆分使營運判斷從兩項因素待釐清，轉為優先觀察北美同店交易筆數的降幅是否收窄。門市執行是否造成交易下滑，仍需其他證據。 [覆核來源](https://investor.starbucks.com/news/financial-releases/news-details/2024/Starbucks-Reports-Q4-and-Full-Fiscal-Year-2024-Results/default.aspx)

### FedEx · 2025-06-24

公司公布第四季稀釋 EPS 為6.88美元、調整後為6.07美元。 [原公告](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-fourth-quarter-diluted-eps-of-6-88-and-adjusted-diluted-eps-of-6-07)

- **A（命中）** FedEx 在事件當日確認，已實現的 DRIVE 結構性降本是第四季營業利益與利益率改善的原因之一。這符合事前設定的條件：有證據顯示成本下降對本業獲利有持續助益，可將原先「維持預期」修正為「較低的成本基礎支持本業獲利」。公告未量化降本對當季利益率的單獨貢獻，因此不能把整季升幅外推。退休計畫重估則未通過「單獨扣除後明顯接近調整後 EPS」的門檻。 [覆核來源](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-fourth-quarter-diluted-eps-of-6-88-and-adjusted-diluted-eps-of-6-07)

- **T（命中）** FedEx 於 2025 年 6 月 24 日公布的同期比較達到事前門檻：第四季合併調整後營業利益年增 7.8%，調整後營業利益率上升 0.6 個百分點。核心快遞部門 Federal Express 的調整後營業利益增額占合併淨增額約 92.5%。公司將該部門改善歸因於 DRIVE 結構性降本、美國及國際出口貨量增加，以及基本運價收益提高。這些證據足以將原先「核心營運趨勢待確認」改判為「第四季核心營運較上年同期改善」。改善能否延續至下一季，在公告日仍待驗證。 [覆核來源](https://www.sec.gov/Archives/edgar/data/1048911/000104891125000005/fdx-earningsreleasefy2025q4.htm)

- **V（未命中）** 截至 2025 年 6 月 24 日，FedEx 已確認第四季獲利較去年同期改善。下一季調整後稀釋 EPS 指引全數低於 6.07 美元，但事前條件要求以該季實績判定，當日尚無法檢驗。全年成本削減額與第四季合併營業利益率也不足以證明，在運量可比、考量季節性並排除一次性因素後，單件配送成本持續下降並帶動利潤率上升。因此，新增資料未達改變配送效率判斷的門檻。 [覆核來源](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-fourth-quarter-diluted-eps-of-6-88-and-adjusted-diluted-eps-of-6-07)

- **P（命中）** FedEx 於 2025 年 6 月 24 日發布的公告顯示，第四季合併調整後營業利益與利潤率均較上年同期上升，達到事前設定的雙重門檻。主要增益來自 Federal Express，公司將其歸因於 DRIVE 降低成本、美國國內及國際出口貨量增加，以及基本收益率提高。這些證據超出題示的兩個 EPS 數字，足以將本季判斷由「核心營運改善待確認」改為「整體已改善」。FedEx Freight 獲利仍下滑，後續季度預期維持原判。 [覆核來源](https://www.sec.gov/Archives/edgar/data/1048911/000104891125000005/fdx-earningsreleasefy2025q4.htm)

- **G（未命中）** 截至 2025-06-24，可確認 Federal Express 分部第四季調整後營業利益年增 8.7%。公司指出 DRIVE 降本、美國及國際出口運量增加、基本運價收益提高均有貢獻，但未分列各因素對該季分部利益的金額。因此無法判定配送效率節省是否占增量逾半，也無法排除運量足以解釋改善。上修與下修條件均未獲證實，維持配送效率能否支撐未來獲利仍待驗證的判斷。 [覆核來源](https://www.sec.gov/Archives/edgar/data/1048911/000104891125000005/fdx-earningsreleasefy2025q4.htm)

### General Mills · 2024-06-26

全年淨銷售額199億美元，年減1%，有機淨銷售額亦下降1%。 [原公告](https://investors.generalmills.com/press-releases/press-release-details/2024/General-Mills-Reports-Fiscal-2024-Fourth-quarter-and-Full-year-Results-and-Provides-Fiscal-2025-Outlook/default.aspx)

- **A（命中）** 原摘要只揭露全年銷售跌幅。事件日公告顯示，全年價格與產品組合抵銷了部分量縮，但第四季銷量貢獻為負，價格與產品組合也使跌幅擴大，符合事前設定的「銷量仍減、價格與組合貢獻為零或負」條件。因此，下一季預期所需的正向抵銷基礎未成立；下一季實績仍待披露。 [覆核來源](https://investors.generalmills.com/press-releases/press-release-details/2024/General-Mills-Reports-Fiscal-2024-Fourth-quarter-and-Full-year-Results-and-Provides-Fiscal-2025-Outlook/default.aspx)

- **T（未命中）** 兩個部門約 4 個百分點的落差確實補充了摘要，但只量化了第四季已知的出貨與零售落差。事前條件要求以公告後 180 天內公布的後續季度實績檢驗有機銷量及可比終端零售走勢。截至 2024 年 6 月 26 日，這些實績尚未公布，因此維持出貨承壓、尚無法判定終端需求加速惡化的評估。 [覆核來源](https://investors.generalmills.com/press-releases/press-release-details/2024/General-Mills-Reports-Fiscal-2024-Fourth-quarter-and-Full-year-Results-and-Provides-Fiscal-2025-Outlook/default.aspx)

- **V（未命中）** 第四季全公司有機淨銷售額年減 6% 是原摘要以外的新資料，但發布日正是 2024-06-26。預設條件要求採用該日之後、2024-12-23 之前發布的季度業績，並以上年同季為基準判定年增率是否高於零。截至事件日，尚無符合期間條件的季度數據，因此這個負值無法否證後續季度轉正，也不足以改變原有銷售判斷。 [覆核來源](https://investors.generalmills.com/press-releases/press-release-details/2024/General-Mills-Reports-Fiscal-2024-Fourth-quarter-and-Full-year-Results-and-Provides-Fiscal-2025-Outlook/default.aspx)

- **P（未命中）** 截至 2024 年 6 月 26 日，可核實的新增資料顯示北美零售分部與美國受測通路的銷售金額走勢出現落差，但未提供兩季同地區、同通路的終端實體銷量年增率，也未量化庫存與貿易費用時點合計解釋了多少分部落差。兩個方向的改判門檻均未達到，維持原先對後續營收與產能利用率的判斷。 [覆核來源](https://investors.generalmills.com/press-releases/press-release-details/2024/General-Mills-Reports-Fiscal-2024-Fourth-quarter-and-Full-year-Results-and-Provides-Fiscal-2025-Outlook/default.aspx)

- **G（未命中）** 全年銷量下滑的影響超過價格／產品組合的正貢獻，符合全年條件。第四季價格／產品組合轉為負貢獻，且拖累大於銷量，未達兩期皆須符合的上調信心門檻。全年銷量確實下滑，也未觸發以全年銷量持平或增加為前提的下調條件。因此，拆解釐清了歷史下滑原因，但對「修復銷量是營收回升的主要途徑」仍維持原判斷。 [覆核來源](https://investors.generalmills.com/press-releases/press-release-details/2024/General-Mills-Reports-Fiscal-2024-Fourth-quarter-and-Full-year-Results-and-Provides-Fiscal-2025-Outlook/default.aspx)

### PepsiCo · 2024-02-09

第四季有機營收成長4.5%，全年成長9.5%。 [原公告](https://www.sec.gov/Archives/edgar/data/77476/000007747624000010/q420238-kxexhibit991.htm)

- **A（未命中）** 價格與組合貢獻下降約解釋第四季有機營收增速落差的 66%，超過事前設定的 50% 門檻。這項結果量化了原先對放緩主因的判斷；銷量貢獻也進一步下滑，未觸發修正條件。截至 2024-02-09，下一季季報尚未公布，無從檢驗價格與組合貢獻是否回升，或銷量改善是否足以補回缺口。因此，新增證據只確認了原判斷，未改變營運評估。 [覆核來源](https://www.sec.gov/Archives/edgar/data/77476/000007747624000010/q420238-kxexhibit991.htm)

- **T（未命中）** 截至 2024 年 2 月 9 日，第四季數據只確認了定價支撐營收成長的原判。下修條件要求公告後 180 天內的季報同時顯示定價貢獻減弱、銷量仍年減，且有機營收年增率低於 4.5%。上修則要求便利食品與飲料銷量均轉為年增，且有機營收年增率至少為 4.5%。事件日尚無後續季報，2024 年全年指引也無法驗證任一條件。 [覆核來源](https://www.sec.gov/Archives/edgar/data/77476/000007747624000010/q420238-kxexhibit991.htm)

- **V（未命中）** 第四季的價格與銷量拆分確實超出摘要，顯示有效淨定價支撐當季成長，銷量則拖累成長。但事前條件要求將後續季度的全公司有機營收年增率與 4.5% 比較。截至 2024-02-09，後續季度實績尚未公布，無法判定增速改善、持平或放緩。需求改善與營業利潤上修仍缺乏依據。 [覆核來源](https://www.sec.gov/Archives/edgar/data/77476/000007747624000010/q420238-kxexhibit991.htm)

- **P（命中）** 兩項事前條件均達標。七個事業部中，六個至少有一類產品銷量下降，合計占當季淨營收 93.0%，超過 50% 門檻。其中北美 Frito-Lay、北美飲料、拉丁美洲及歐洲在量縮下仍有有機營收成長，合計占 84.6%。即使將北美桂格完全移出分子，其餘量縮事業部仍占 89.8%，桂格召回不足以解釋量縮的廣度。這些分部結果超出原摘要的兩個成長率，公司也直接揭露有效淨定價抵銷了有機銷量的負貢獻。因此可將「當季成長可能仰賴定價」提高為「有效淨定價已是當季有機營收成長的主要來源」。單季資料仍不足以下修未來營收或獲利預期。 [覆核來源](https://www.sec.gov/Archives/edgar/data/77476/000007747624000010/q420238-kxexhibit991.htm)

- **G（命中）** 百事在 2024-02-09 公告的分部資料達到事前門檻。合占第四季淨營收 55.2% 的北美零食與北美飲料，有效淨定價貢獻均為正，實體銷量均年減，且第四季降幅均大於全年。這項原摘要未提供的證據，足以提高對未來銷量疲弱及固定成本吸收不足的風險評估。公司亦將量縮列為兩部門的獲利拖累，但未量化固定成本吸收損失，也未證明漲價造成量縮。據此尚不足以下修集團營業利潤預期。 [覆核來源](https://www.sec.gov/Archives/edgar/data/77476/000007747624000010/q420238-kxexhibit991.htm)

### The Home Depot · 2024-02-20

第四季整體同店銷售年減3.5%，美國同店銷售年減4.0%。 [原公告](https://corporate.homedepot.com/news/earnings/home-depot-announces-fourth-quarter-2023-earnings)

- **A（未命中）** 截至 2024-02-20，新增資料顯示公司整體交易筆數的跌幅大於客單價跌幅，但未提供涵蓋同一批美國同店與通路的兩項年增率。因此，交易筆數是否為美國同店銷售下滑的主要原因仍待確認，原營運判斷未改變。當時也尚無下一季實績可檢驗壓力是否延續。 [覆核來源](https://ir.homedepot.com/news-releases/2024/02-20-2024-110037286)

- **T（未命中）** 截至 2024 年 2 月 20 日，家得寶揭露的拆分顯示，全公司可比交易筆數的降幅大於可比平均客單價的降幅。美國市場僅單列可比銷售額，無法據此判定其 4.0% 跌幅主要來自哪一項。顧客持續延後大型專案的觀察也未補足美國交易數據，因此未達事前設定的改判條件，仍不足以預期公告後 180 天內公布的季度美國可比交易筆數將繼續年減。 [覆核來源](https://ir.homedepot.com/~/media/Files/H/HomeDepot-IR/documents/hd-4q23-transcript.pdf)

- **V（未命中）** 截至 2024-02-20，公司尚未公布後續季度的整體同店銷售年變動率，因此無法檢驗該指標是否高於第四季的 −3.5%，改善預測仍待驗證。同日法說會證實第四季同店交易筆數的跌幅比客單價大 0.8 個百分點。這項新增資訊有助解釋當季銷售下滑，但未顯示後續交易量回升並帶動銷售，尚無依據上修營業利益率預期。 [覆核來源](https://ir.homedepot.com/~/media/Files/H/HomeDepot-IR/documents/hd-4q23-transcript.pdf)

- **P（未命中）** 截至 2024-02-20，已核驗的公司資料未分列同一批美國可比門店的交易筆數與平均客單價。公司整體的可比交易筆數降幅雖大於客單價降幅，仍不足以判定哪一項是美國同店銷售年減 4.0% 的主要拖累。事前設定的改判條件未達成，維持原判。 [覆核來源](https://ir.homedepot.com/~/media/Files/H/HomeDepot-IR/documents/hd-4q23-transcript.pdf)

- **G（未命中）** 同店交易次數下降約占整體同店銷售降幅的六成，通過事前設定的過半門檻。合併營業費用率也上升約 115 個基點，但公司同時指出時薪員工加薪與銷售下滑均有影響。截至 2024-02-20，已公開資料不足以量化排除一次性項目及非固定成本變動後，固定成本分攤對當季利益率的影響。費用端門檻未獲證實，因此維持交易量回升可能改善利益率的原判。 [覆核來源](https://www.sec.gov/Archives/edgar/data/354950/000035495024000031/hd_exhibit991x1282024.htm)

### Target · 2024-03-05

公司發布第四季及全年業績，全年營業利益率為5.3%，較上年上升近兩個百分點。 [原公告](https://corporate.target.com/getmedia/cb0ae566-dc3c-4cc4-a89b-64c898b7ce67/Target-Corporation-Reports-Fourth-Quarter-and-Full-Year-2023-Earnings.pdf)

- **A（未命中）** 帳面商品毛利是全年營業利益率改善的最大來源，但 2022 年專案清庫壓低了比較基期。已核對的事件日前資料未單列其全年毛利影響，因此無法判定調整後的日常商品毛利貢獻是否超過全年升幅的一半。原先對獲利改善主因的判斷仍待確認。至 2024 年 3 月 5 日，檢驗延續性所需的後續兩季業績也尚未公布。 [覆核來源](https://corporate.target.com/getmedia/cb0ae566-dc3c-4cc4-a89b-64c898b7ce67/Target-Corporation-Reports-Fourth-Quarter-and-Full-Year-2023-Earnings.pdf)

- **T（未命中）** 截至 2024 年 3 月 5 日，Target 尚未公布 2024 財年第一、二季實績，無從判定任一季毛利率或營業利益率低於上年同期。公司將估列時點的影響限定在第四季存貨損耗成本，未將其列為整體利益率回升的主因。同日法說會量化了供應鏈與履約成本改善的貢獻，支持既有判斷，未觸發下修條件。 [覆核來源](https://corporate.target.com/investors/events-presentations/event-details-03-05-24)

- **V（未命中）** 截至 2024 年 3 月 5 日，Target 已揭露效率措施節省逾 5 億美元，卻未量化其中可持續的措施對全年營業利益率回升的淨貢獻，無法據此認定效率提升是主因。當日也尚無後續可比較全年的實績可檢驗 5.3% 門檻。新增資料因此不足以改變對利潤率能否延續的判斷。 [覆核來源](https://corporate.target.com/getmedia/cb0ae566-dc3c-4cc4-a89b-64c898b7ce67/Target-Corporation-Reports-Fourth-Quarter-and-Full-Year-2023-Earnings.pdf)

- **P（命中）** 達到事前設定的實質解釋門檻。財務長在事件當日估計，供應鏈與數位履約改善合計為全年毛利率貢獻約 50 個基點，相當於全年淨增幅 290 個基點的約 17%。全年存貨損耗反而拖累利潤率，第四季估列時點帶來的效益無法解釋全年回升。這使全年修復的營運歸因從方向性假說進展到有可量化的依據。折價與運費的個別貢獻仍未量化，這些資料也不足以推估 5.3% 營業利益率能維持多久。 [覆核來源](https://corporate.target.com/getmedia/a12513e5-e3d3-4561-909c-87b22a13c657/TGT-USQ_Transcript_2024-03-05.pdf)

- **G（未命中）** 全年毛利率升幅超過事前門檻，但管理層未量化降價與運輸成本回落對全年毛利率的合計貢獻。已量化的數位履約與供應鏈效益約占毛利率升幅的 17%，且部分來自包裹出貨量減少。截至 2024-03-05，仍無法判定可持續效率改善或前一年異常成本消退何者為主，因此維持原判，暫不將 5.3% 視為常態營業利益率。 [覆核來源](https://corporate.target.com/getmedia/a12513e5-e3d3-4561-909c-87b22a13c657/TGT-USQ_Transcript_2024-03-05.pdf)

### Best Buy · 2024-02-29

第四季有14週，去年同期13週；同店銷售年減4.8%。 [原公告](https://corporate.bestbuy.com/2024/best-buy-reports-q4-fy24-results/)

- **A（命中）** Best Buy 在事件當日揭露了摘要未列的額外一週營收，符合事前設定的扣除重算條件。調整前後營收均下滑，但跌幅由 0.6% 擴大至約 5.6%，相差約 5.0 個百分點。這使原先未知的等週數總營收走勢可判定為明顯衰退。 [覆核來源](https://corporate.bestbuy.com/2024/best-buy-reports-q4-fy24-results/)

- **T（命中）** Best Buy 在事件當日披露了摘要未列出的兩季整體營收及額外一週的營收貢獻。剔除該週後，整體營收年減幅由 0.60% 擴大至約 5.59%，相差約 4.99 個百分點，符合事前設定的「降幅明顯擴大」條件。額外一週使報告營收看似接近持平，因此應降低對需求接近落底的信心。 [覆核來源](https://corporate.bestbuy.com/2024/best-buy-reports-q4-fy24-results/)

- **V（未命中）** 截至 2024 年 2 月 29 日，Best Buy 尚未公布後續季度的全公司同店銷售實績。預設條件要求後續季度的實際年增率高於 −4.8%。公告新增的第一季及全年指引均屬預測，無法據此將營運判斷調整為需求疲弱已緩和。 [覆核來源](https://corporate.bestbuy.com/2024/best-buy-reports-q4-fy24-results/)

- **P（未命中）** 第 14 週確實縮小了報告營收的年減幅，但依公司披露的約數估算，差距為 4.988 個百分點。達到事前設定的 5 個百分點需額外營收 736.75 百萬美元，僅比估計值高 1.75 百萬美元。公告精度不足以確認實際差距落在門檻哪一側，因此沒有足夠證據改變對需求是否接近落底的原判斷。 [覆核來源](https://corporate.bestbuy.com/2024/best-buy-reports-q4-fy24-results/)

- **G（未命中）** 第四季集團營收含第 14 週已年減 0.60%，扣除後估計年減 5.59%。額外一週使跌幅縮小約 4.99 個百分點，未達事前設定的「調整前持平或成長、調整後轉為下降」門檻。這項發現量化了日曆效應，仍不足以改變對需求與固定門店成本吸收的原判斷。 [覆核來源](https://corporate.bestbuy.com/2024/best-buy-reports-q4-fy24-results/)

### Lowe's · 2024-02-27

第四季總銷售額186億美元，去年同期224億美元。 [原公告](https://corporate.lowes.com/newsroom/press-releases/lowes-reports-fourth-quarter-2023-sales-and-earnings-results-02-27-24)

- **A（命中）** Lowe’s 於 2024-02-27 公告，前一財年第四季多出第 53 週，該週貢獻約 14 億美元銷售額。這項原摘要未載的數字符合事前調整條件。扣除該週後，等週數銷售額估計年減 11.4%，較整季降幅收窄約 5.5 個百分點，因而減輕對銷售轉弱程度的判斷。 [覆核來源](https://www.sec.gov/Archives/edgar/data/60667/000006066724000012/exhibit991-02022024.htm)

- **T（命中）** 截至 2024 年 2 月 27 日，Lowe’s 公布的第四季可比銷售額與可比交易筆數均年減，達到事前設定的當季判準。這使原先僅憑總銷售額無法判定的需求變化有了明確方向：當季可比業務需求轉弱，降幅主要來自交易筆數減少，平均客單價幾乎持平。判斷疲弱是否延續、是否應下修未來營收或門市產能利用預期，仍需後續季度實績。 [覆核來源](https://corporate.lowes.com/sites/lowes-corp/files/low-q4-2023-transcript.pdf)

- **V（未命中）** 截至 2024-02-27，Lowe’s 尚未公布 2024 財年第一季全公司總銷售額實績，無法與 2023 財年第一季比較。第四季的比較基期差異可解釋部分跌幅，第一季可比銷售展望也顯示管理層預期需求仍弱，但兩者均未達事前設定的實績門檻。該季總銷售額轉為年增的預測仍待驗證。 [覆核來源](https://corporate.lowes.com/sites/lowes-corp/files/low-q4-2023-transcript.pdf)

- **P（未命中）** 同週數可比交易次數年減 6.1%，但可比銷售額年減 6.2%，未達事前設定的至少 10% 下修門檻。額外一週與加拿大業務雖可解釋大部分總銷售減額，6.2% 的降幅也不符合「接近持平」的反向條件。新增數據釐清了當季銷售下滑的原因，未改變對未來營收與門市產能利用的原判斷。 [覆核來源](https://www.sec.gov/Archives/edgar/data/60667/000006066724000012/exhibit991-02022024.htm)

- **G（未命中）** 截至 2024-02-27，兩個方向的預設條件均未達成。上年同期銷貨成本包含出售前的加拿大業務，期末存貨卻已排除該業務，因此無法確認可比口徑下的週轉天數是否增加，也無法認定新增資金占用具實質影響。管理層未指出庫存老化或需要清貨，也未明確表示庫存正常且無重大清貨需求。這些新增資料不足以改變對清貨折扣壓低未來商品毛利率及營業利潤的原判斷。 [覆核來源](https://www.sec.gov/Archives/edgar/data/60667/000006066724000012/exhibit991-02022024.htm)

### Dollar General · 2024-03-14

本季為13週，去年同期多一週。同店銷售成長率的計算排除去年多出的一週。 [原公告](https://investor.dollargeneral.com/news-detail/dollar-general-corporation-reports-fourth-quarter-and-fiscal-year-2023-results/977d63ef-cf4e-4b0b-bd80-624b382724f6)

- **A（命中）** Dollar General 於 2024 年 3 月 14 日公告了原摘要未提供的第 53 週實際淨銷售額。該週的 678.1 百萬美元高於兩季帳面差額 344.393 百萬美元，符合事前設定的翻轉條件。因此可判定，2023 財年第四季整體淨銷售額帳面年減 3.4%，但按相同 13 週比較則年增約 3.50%。 [覆核來源](https://investor.dollargeneral.com/news-detail/dollar-general-corporation-reports-fourth-quarter-and-fiscal-year-2023-results/977d63ef-cf4e-4b0b-bd80-624b382724f6)

- **T（命中）** Dollar General 於 2024-03-14 公布，排除去年額外一週後，第四季同店銷售年增 0.7%。原摘要僅說明計算口徑，未提供實績。這項數字符合事前指定的改判條件，使既有門店銷售表現由「待判斷」改為「小幅成長」。等週數總銷售年增約 3.50%，僅確認原判斷。 [覆核來源](https://investor.dollargeneral.com/news-detail/dollar-general-corporation-reports-fourth-quarter-and-fiscal-year-2023-results/977d63ef-cf4e-4b0b-bd80-624b382724f6)

- **V（未命中）** 預設條件要求以 2024 財年第一季的實際同店銷售年增率判定既有店銷售是否改善。截至 2024 年 3 月 14 日，該季尚未結束，公司僅公布預測。研究查得的 0.7% 是前一季實績，雖高於零且超出原摘要，仍無法判定指定季度是否達標。 [覆核來源](https://investor.dollargeneral.com/news-detail/dollar-general-corporation-reports-fourth-quarter-and-fiscal-year-2023-results/977d63ef-cf4e-4b0b-bd80-624b382724f6)

- **P（命中）** Dollar General 於 2024-03-14 公布的兩季淨銷售額及去年第 53 週銷售額，足以判定題面僅憑週數差異無法確定的成長方向。扣除去年額外一週後，第四季總淨銷售年增率由報表的 −3.4% 轉為約 +3.50%，符合事前設定的零成長門檻。本季整體銷售在相同 13 週下確有成長，同店銷售則年增 0.7%。 [覆核來源](https://investor.dollargeneral.com/news-detail/dollar-general-corporation-reports-fourth-quarter-and-fiscal-year-2023-results/977d63ef-cf4e-4b0b-bd80-624b382724f6)

- **G（命中）** 截至 2024-03-14，兩季公告提供了原摘要以外、足以改變營運判斷的證據。本季同店銷售成長 0.7%，營業利益卻下降 37.9%。依事前指定算法，整體銷售與管理費用率上升所對應的金額占營業利益減少額 52.7%，略過半數。公司另指出，門市占用成本及折舊攤銷占淨銷售額的比率均上升，因此可提高對固定費用吸收壓力的信心。52.7% 涵蓋所有銷售與管理費用，公告未量化其中固定費用的貢獻，也無法單獨歸因於少一週。 [覆核來源](https://www.sec.gov/Archives/edgar/data/29534/000110465924034202/tm247873d1_ex99.htm)

### Kroger · 2024-03-07

公司發布第四季及全年財報，並提出下一年度展望；營運分析使用排除燃油的同店銷售指標。 [原公告](https://ir.kroger.com/news/news-details/2024/Kroger-Reports-Fourth-Quarter-and-Full-Year-2023-Results-Announces-Guidance-for-2024/default.aspx)

- **A（未命中）** 截至 2024 年 3 月 7 日，Kroger 已公布全年目標，但 2024 財年首季尚未結束。當日無法確認首季排除燃油的同店銷售增幅低於 0.25%，且公司在公布首季實績時仍維持原展望。前一財年第四季的跌幅僅供參照，無法據此判定剩餘期間的加權增幅必須高於 0.25%。 [覆核來源](https://www.sec.gov/Archives/edgar/data/56873/000110465924031709/tm247967d1_ex99-1.htm)

- **T（未命中）** 截至 2024-03-07，證據未達下修既有門市需求的事前門檻。管理層指出，前三季購物家庭數增加，零售通膨也推高每籃金額，但未指出漲價是全年同店銷售成長的主要來源。每籃件數減少也不足以判定全年售出總件數疲弱，因為總件數還取決於交易次數。因此維持中性評估。 [覆核來源](https://ir.kroger.com/news/news-details/2024/Kroger-Reports-Fourth-Quarter-and-Full-Year-2023-Results-Announces-Guidance-for-2024/default.aspx)

- **V（未命中）** 截至 2024-03-07，Kroger 尚未公布 2024 財年任何一季的排除燃油同店銷售實績。事前條件要求在 2024-09-03 前公布的季報顯示，該季銷售較可比基期成長逾 0%。公告新增的數字僅涵蓋前一財年實績與新財年全年指引，因此季度成長預測仍待驗證，營運判斷維持原狀。 [覆核來源](https://www.sec.gov/Archives/edgar/data/56873/000110465924031709/tm247967d1_ex99-1.htm)

- **P（未命中）** 第四季排除燃油同店銷售年減 0.8%，不符合事前設定的正成長條件。全年年增 0.9%，但截至 2024 年 3 月 7 日，可核實的公司資料不足以判定漲價貢獻超過一半且銷量持平或下降，也不足以判定銷量成長貢獻至少一半。因此維持原先對通膨放緩風險的判斷。 [覆核來源](https://www.sec.gov/Archives/edgar/data/56873/000110465924031709/tm247967d1_ex99-1.htm)

- **G（命中）** Kroger 在 2024-03-07 公告的數字符合事前設定的改判條件：2024 財年排除燃油同店銷售展望下限為 +0.25%，高於最近一季的 −0.8% 達 1.05 個百分點，但低於 2023 全年的 +0.9% 達 0.65 個百分點。因此，若第四季年減幅延續整個財年，便無法達到展望低端；全年增速只要轉正至 +0.25% 即可達標。這釐清了原摘要無法判定的營運門檻。購買件數是否已回升、獲利能否隨銷售改善，仍待驗證。 [覆核來源](https://ir.kroger.com/news/news-details/2024/Kroger-Reports-Fourth-Quarter-and-Full-Year-2023-Results-Announces-Guidance-for-2024/default.aspx)

## 重算

audit.zip 內含逐案 CSV、原始匿名卡、事前判斷、查證與覆核 JSON、雙面票、成本回條、輸入雜湊與重算腳本。解壓後執行 python analyze.py 可重算四份 CSV。需要 Python、NumPy 和 SciPy。重新生成需要釘住的 Hypogen 提交、相容 Codex CLI 與獲授權的模型。

[V12 固定提交](https://github.com/ChiShengChen/hypogen-event-research/tree/9a5bf888fbb6d3304237927e3f7fb66273532068) · [Terra 價格](https://developers.openai.com/api/docs/models/gpt-6.1-terra) · [Astra 價格](https://developers.openai.com/api/docs/models/gpt-6.2-astra)
