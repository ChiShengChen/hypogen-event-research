# E7 跨欄候選恢復與逐段引文介入

沿用 E6 兩組首稿與匿名模型覆核。每組至多選三條，附原有缺件說明。新增模型呼叫為零。

[逐案選擇與引文介入](selection.json) · [逐案評分與配對差值](e7-results.json)

| 方法 | 正例命中 | 負例成功 | 負例錯誤歸因 | 重大錯誤案 | 選入／可用候選 | 單段遮蔽影響多條的案數 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hypogen 跨業務欄 | 1/16 | 0/8 | 0 | 0 | 3/1 | 0 |
| Hypogen 跨欄固定順位 | 14/16 | 5/8 | 0 | 1 | 71/58 | 24 |
| Hypogen 跨欄重疊排序 | 14/16 | 5/8 | 0 | 1 | 50/38 | 22 |
| 純 Astra 跨欄固定順位 | 16/16 | 8/8 | 0 | 0 | 52/48 | 17 |

## 同案選擇

全候選池已有主要路徑而交付沒有命中時，可從逐案選擇追查失分。
○ 表示命中或負例成功，× 表示未達。

| 案例 | 發行人 | 正／負例 | Hypogen 池含主要路徑 | 跨業務欄 | 跨欄固定 | 跨欄重疊 | 純 Astra |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E5-01 | Pfizer | 負 | — | × | ○ | ○ | ○ |
| E5-02 | Paramount Global | 正 | ○ | × | ○ | ○ | ○ |
| E5-03 | NextEra Energy | 正 | ○ | × | ○ | ○ | ○ |
| E5-04 | J.B. Hunt Transport Services | 負 | — | × | ○ | ○ | ○ |
| E5-05 | Delta Air Lines | 負 | — | × | × | × | ○ |
| E5-06 | Salesforce | 正 | ○ | × | ○ | ○ | ○ |
| E5-07 | Mattel | 負 | — | × | ○ | ○ | ○ |
| E5-08 | Deere & Company | 正 | ○ | × | ○ | ○ | ○ |
| E5-09 | Walgreens Boots Alliance | 正 | ○ | × | ○ | ○ | ○ |
| E5-10 | The Hershey Company | 正 | ○ | × | × | × | ○ |
| E5-11 | The Walt Disney Company | 正 | ○ | × | ○ | ○ | ○ |
| E5-12 | The Wendy’s Company | 負 | — | × | × | × | ○ |
| E5-13 | Waste Management | 正 | ○ | ○ | ○ | ○ | ○ |
| E5-14 | Occidental Petroleum | 正 | ○ | × | ○ | ○ | ○ |
| E5-15 | Eli Lilly | 正 | ○ | × | ○ | ○ | ○ |
| E5-16 | Qualcomm | 負 | — | × | × | × | ○ |
| E5-17 | Equinix | 正 | ○ | × | ○ | ○ | ○ |
| E5-18 | Kroger | 正 | ○ | × | ○ | ○ | ○ |
| E5-19 | Chipotle Mexican Grill | 正 | ○ | × | ○ | ○ | ○ |
| E5-20 | Dominion Energy | 正 | ○ | × | ○ | ○ | ○ |
| E5-21 | First Solar | 正 | × | × | × | × | ○ |
| E5-22 | Royal Caribbean Group | 正 | ○ | × | ○ | ○ | ○ |
| E5-23 | Visa | 負 | — | × | ○ | ○ | ○ |
| E5-24 | Apple | 負 | — | × | ○ | ○ | ○ |

選擇和評分使用同一批已知首稿與 E6 單輪模型評分，屬探索性回放。引文介入量測的是引用完整性。
