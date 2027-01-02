# V01、V05、V12 原始資料與題卡抽查

## 方法與範圍

在盲評完成後，只讀核對三題凍結的輸入摘錄、各組輸出的題卡，並打開原始公司公告比對引文、時間與指標口徑。檢視題目是否能由所指公開資料觀察，以及其機制和更新條件是否能由指標支持。未重新生成、修改卡片或重評分，也沒有檢查全部 12 題；本抽查不是未來結果驗證或因果效應估計。

## V01：Owens Corning

原始來源：[2025-02-14 公司公告](https://investor.owenscorning.com/investors/stock-performance-and-earnings/press-releases/press-release-details/2025/Owens-Corning-to-Sell-Glass-Reinforcements-Business-to-Praana-Group/default.aspx)。題供「The business generated revenue of approximately $1.1 billion in 2024」是公告原文片段；11 億是玻璃增強材料業務 2024 年營收，不能當作 Owens Corning 全公司營收或該業務利潤。

新版交付卡問公告後一年內的交易生效日與交割後日數。若公司公告清楚說明同一範圍的實際生效日，數值可計算；但部分交割、控制權時點不明、資料未披露或沒有明確期末狀態時，不能強制判為零或正值。交割日只能界定期間，不能單獨證明營業利益變化。原生卡也明示缺少業務利潤、共用成本和交割日期，但其同口徑保留業務利益率查核依賴後續細項是否披露，不能先假設足以識別成本滯留。

## V05：CVS Health

原始來源：[2025-07-31 第二季業績公告](https://investors.cvshealth.com/news/news-details/2025/CVS-HEALTH-CORPORATION-REPORTS-SECOND-QUARTER-2025-RESULTS-AND-UPDATES-FULL-YEAR-2025-GUIDANCE/default.aspx)。題供「Second quarter total revenues increased to $98.9 billion, up 8.4% compared to prior year」與公告相符，指合併總營收。

新版卡問 2025 年第二季相對 2024 年同季合併 GAAP 營業利益差，並指示查看該公告的損益資料。這是對當時已公開資料的可查核問題，不是公告後一年才揭曉的前瞻預測；資料應核對單季、合併、GAAP 的一致口徑。收入變動減去同口徑成本費用變動等於營業利益變動，但僅憑合併數無法區分規模效益、業務組合與成本轉嫁。原生卡關心後續利潤率，能提出可比較的觀察，但各分部量價與成本是否足以公開拆解尚未驗證，不能將相關變動直接當成因果證據。

## V12：Verizon

原始來源：[2025 年第一季業績公告](https://www.verizon.com/about/news/verizon-delivered-strong-financial-growth-industry-leading-wireless-service-revenue-1q-2025)，發布日期 2025-04-22 也可由[公司原始公告 PDF](https://www.verizon.com/about/sites/default/files/1Q25-Earnings-Press-Release.pdf)核對。題供引文的 256 億美元及年增 2.2% 是 Consumer 部門總營收，不是全公司總營收，也不是全公司無線服務營收。

新舊 Hypogen 分支均因篩選未產生最終題卡；新版第一候選比較 Consumer 無線服務與部門總營收的年增率。原公告已列前者 2.6%、後者 2.2%，因此可在當時公告直接查得約 0.4 個百分點差距；不能當成公告後一年才出現的新證據，且應保留公告四捨五入誤差。新版第二候選因「中文數字寫法不明確」被篩除，本抽查不因此判定整個篩選器的錯誤率。原生卡提出服務收入與設備銷售的競爭解釋，分項和後續可比較資料能提供觀察，但即使收入增幅不同，也不能單獨證明換機需求提前或客戶行為的因果原因。

## 共同限制

封存 packet 的 `as_of`／取得時間為 2027-01-02，晚於 2024–2025 事件及其一年觀察期；雖然題供摘錄來自當時公告，無法排除模型訓練或其他既有知識含事後資訊。三組同樣受到此限制，故這不是能保證事後資訊隔離的嚴格前瞻盲測。來源時間、引文正確及資料可取得，也不能證明題卡在未來結果、因果判別、實際成本或人工可用性方面有優勢。
