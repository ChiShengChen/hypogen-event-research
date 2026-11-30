# E1 固定候選池開發先導

這批有 12 個開發事件，8 正例、4 負例。模型為 `gpt-6.2-astra`。資料截至各案指定的公告日末代理時點。來源以發行人公開揭露或官方申報材料為準，段落保留原文摘錄與摘要標示。

生成啟動 36/36 次，S1／S2 選擇啟動 16/24 次。各案需有三份通過完整報告結構驗證的生成結果，建成共用池 8/12。

三組皆有結果的配對事件共 8 案。CLI 限流 4 次，模型容量不足 1 次。已啟動的試次照帳本計入。

全批記錄 25 條原始候選，24 條通過機械規則。個別可追溯的規則拒絕共 1 條。

S0、S1、S2 使用相同候選池。下面的差異統計比較選出的候選原文，品質指標待盲評校準。人工候選 A／B 已完成 0／0 張。完整盲評包含 25 張不同候選與 31 張缺件卡。零條選擇會記錄為已完成的選擇結果，負例的判讀仍需檢查內容和缺件。

[盲評包 ZIP](e1-blind-review.zip) · [執行帳本](e1-execution.json) · [逐案結果](e1-results.json)

## 呼叫與延遲

| 階段 | 分派 | 啟動 | CLI 成功 | 實測 P50／P95 | 輸入詞元 | 快取輸入詞元 | 輸出詞元 |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| v12 生成 | 36 | 36 | 31 | 104.9 秒／143.5 秒 | 624,842 | 64,512 | 128,261 |
| S1／S2 | 24 | 16 | 16 | 9.8 秒／15.7 秒 | 273,286 | 55,808 | 579 |

CLI 成功指取得可解析的回執。逐案紀錄另列逾時、未派發及資料內涵驗證結果。詞元為 CLI 提供的實際觀測。

## 選入結果

| 事件 | 試例 | 生成可用 | 原始／放行 | S0 | S1 | S2 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Sempra](https://semprainfrastructure.com/news-and-events/news-releases/sempra-and-conocophillips-extend-partnership-with-offtake-agreement-for-port-arthur-lng-phase-2/) | 正例 | 2/3 | 1／1 | 未完成 | 未完成 | 未完成 |
| [GE Vernova](https://www.gevernova.com/news/press-releases/ge-vernova-equip-two-rwe-wind-farms-texas-over-100-turbines-boosting-us-jobs-energy-security) | 正例 | 2/3 | 2／2 | 未完成 | 未完成 | 未完成 |
| [Cummins](https://investor.cummins.com/sec-filings/all-sec-filings/content/0000026172-24-000037/cmi-20240630.htm) | 正例 | 3/3 | 3／3 | 3 | 1 | 1 |
| [Digital Realty](https://investor.digitalrealty.com/static-files/70200a31-ee2c-42e6-84b1-bfd1af0433c0) | 正例 | 3/3 | 6／6 | 3 | 2 | 2 |
| [Rio Tinto](https://www.riotinto.com/news/releases/2025/rio-tinto-completes-acquisition-of-arcadium-lithium) | 正例 | 3/3 | 3／3 | 3 | 1 | 1 |
| [Merck](https://www.merck.com/news/daiichi-sankyo-and-merck-announce-global-development-and-commercialization-collaboration-for-three-daiichi-sankyo-dxd-adcs/) | 正例 | 1/3 | 2／1 | 未完成 | 未完成 | 未完成 |
| [Constellation](https://www.constellationenergy.com/news/2024/Constellation-to-Launch-Crane-Clean-Energy-Center-Restoring-Jobs-and-Carbon-Free-Power-to-The-Grid.html) | 正例 | 3/3 | 3／3 | 3 | 1 | 1 |
| [Unum Group](https://investors.unum.com/news-events/news/news-details/2025/Unum-Group-Closes-3-4-Billion-Long-Term-Care-Reinsurance-Transaction-with-Fortitude-Re/default.aspx) | 正例 | 3/3 | 3／3 | 3 | 1 | 2 |
| [Macy’s](https://www.macysinc.com/newsroom/news/news-details/2024/Macys-Inc.-Announces-A-Bold-New-Chapter--Challenging-the-Status-Quo-to-Fundamentally-Reposition-the-Company-Enhance-the-Customer-Experience-Deliver-Growth-and-Unlock-Shareholder-Value/default.aspx) | 負例 | 3/3 | 2／2 | 2 | 1 | 1 |
| [Baxter](https://investor.baxter.com/investors/events-and-news/news/press-release-details/2025/Baxter-Reports-Fourth-Quarter-and-Full-Year-2024-Results/default.aspx) | 負例 | 3/3 | 0／0 | 0 | 0 | 0 |
| [Johnson Controls](https://www.johnsoncontrols.com/media-center/news/press-releases/2025/08/01/johnson-controls-completes-sale-of-residential-and-light-commercial-hvac-business) | 負例 | 3/3 | 0／0 | 0 | 0 | 0 |
| [Roku](https://newsroom.roku.com/news/2025/06/amazon-ads-and-roku-announce-partnership-creating-the-largest-authenticated/qa0kuo8a-1749822791) | 負例 | 2/3 | 0／0 | 未完成 | 未完成 | 未完成 |

## 配對比較

- S0 固定順位 與 S1 一般排序 在 8 個已完成配對事件中，有 2 個事件選中相同內容集合。
- S0 固定順位 與 S2 財務終點與前提 在 8 個已完成配對事件中，有 2 個事件選中相同內容集合。
- S1 一般排序 與 S2 財務終點與前提 在 8 個已完成配對事件中，有 5 個事件選中相同內容集合。

## 盲評判定

兩位評審的判定一致時才計分，仍待覆核者另列。技術失敗留在整體正例與負例分母。負例成功須有完整選擇結果、第一個生成試次的缺件說明正確，且選入原文無錯誤歸因或重大錯誤。三種選擇方法共用該缺件說明。

正例原稿含主要路徑 8 案待覆核。機械放行後含主要路徑 8 案待覆核。

| 方法 | 命中主要路徑／正例 | 選擇遺漏／已確認可用正例 | 錯誤歸因／完成負例 | 任務成功／負例 | 重大錯誤／完成案 |
| --- | ---: | ---: | ---: | ---: | ---: |
| S0 固定順位 | 0/8（5 待覆核） | — | 0/3（1 待覆核） | 0/4（3 待覆核） | 0/8（6 待覆核） |
| S1 一般排序 | 0/8（5 待覆核） | — | 0/3（1 待覆核） | 0/4（3 待覆核） | 0/8（6 待覆核） |
| S2 財務終點與前提 | 0/8（5 待覆核） | — | 0/3（1 待覆核） | 0/4（3 待覆核） | 0/8（6 待覆核） |

| 方法 | 有效且不同的機制均數 | 選入候選的平均精確率 |
| --- | ---: | ---: |
| S0 固定順位 | 0.00（2 案） | — |
| S1 一般排序 | 0.00（2 案） | — |
| S2 財務終點與前提 | 0.00（2 案） | — |
