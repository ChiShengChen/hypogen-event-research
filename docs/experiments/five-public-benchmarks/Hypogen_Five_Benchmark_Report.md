# Hypogen V12 對 Astra：五套公開 benchmark 配對先導

36 組配對，兩臂各 36 份有效輸出。V12 使用固定提交 9a5bf888fbb6d3304237927e3f7fb66273532068；兩邊都以 gpt-6.2-astra 推論。V12 有 6 組須按原生驗證錯誤修復一次；其餘 30 組第一次通過。三個維度不能互換：選擇有資訊的行動、做出準確預測、找到能引用的證據。

| Benchmark | 規模與指標 | V12 | Astra |
|---|---|---:|---:|
| BoxingGym | 2 環境 × 10 種子，平均預期資訊增益（nats） | 0.29388 | 0.29355 |
| BoxingGym | 查一次後保留集 Brier 降幅，愈高愈好 | 0.00938 | 0.00998 |
| HypoBench | admission 三種設定，保留列分類正確 | 600/600 | 600/600 |
| HypoBench | 全特徵組合上等價於真實規則 | 3/3 | 3/3 |
| DiscoveryBench | 四題，平均 HMS，0–1 | 0.1242 | 0.2500 |
| BLADE | 三個問題，專家模型家族覆蓋率，逐題宏平均 | 73.3% | 73.3% |
| BLADE | 專家轉換步驟覆蓋率，逐題宏平均 | 21.8% | 21.8% |
| FinanceBench | 財報數字嚴格符合參考值顯示精度 | 1/6 | 1/6 |
| FinanceBench | 答對且引用任一標註頁 | 0/6 | 0/6 |

## 怎麼解讀

**BoxingGym**：兩臂有 18/20 次選擇同一動作。8 個候選的均勻隨機策略平均 EIG 為 0.12580，每次選最高 EIG 的參考上限為 0.29412。兩臂都靠近上限。試題反應環境的 Brier 改善 V12 0.00273、Astra 0.00183；延遲報酬環境 V12 0.01602、Astra 0.01813。模擬使用官方方程和先驗的 NumPy 實作、固定候選集合與共用 16,384 粒子預測器，並非官方完整環境排行榜。

**HypoBench**：三種設定皆來自同一個 admission 任務族。每種取 48 筆公開訓練樣本；完整測試集各 200 筆。條件合取形式限制了可描述的規則。兩組都找回真正的特徵與門檻，包括有干擾變數的設定，三題已飽和。

**DiscoveryBench**：兩個真實資料集各兩道公開開發題，共用 OLS 執行器。使用作者 eval/new_eval.py 的原始假說拆分、情境匹配與 HMS 加總函式，將評審推論改接 Astra。V12 的四題 HMS 依序為 0.247、0、0.25、0；Astra 為 0.5、0、0.5、0。兩份中間評分 JSON 缺少引號，以程式補引號並保留原文，無更動評分值。在公開開發集上的單次評審不能建立穩定排名。

**BLADE**：每組交三條分析路徑，依官方專家註記計算模型類別與資料轉換的覆蓋。模型家族精確率 V12 50.0%、Astra 55.6%。轉換由不知臂別的同一模型判斷是否明確提出，這是方案覆蓋診斷，沒有跑官方完整可執行分析評測。

**FinanceBench**：同一個字詞檢索器替兩臂各準備六段同樣的 PDF 內容，只有 1/6 題有任一標註頁進入候選，硬限制了引文分數。模型指到標註頁、答對數字且引用標註頁兩項均為 0/6。若只將三道貨幣題的較精確原表值也視為可接受，兩臂數字正確率均為 3/6。另跑一組共用 Astra、直接餵標註證據，嚴格數字命中 3/6；比對原表精度後為 6/6。例如 3M 原表是 8,738 百萬，題庫答案用 8.70 十億；Amcor 是 1,615.9 百萬對 1,616.00 百萬；American Water Works 是 389 百萬對 0.40 十億。此為事後精度敏感度檢查，不覆蓋主分數。

## 推論用量

| 階段 | 模型呼叫 | 輸入 tokens（含快取） | 輸出 tokens |
|---|---:|---:|---:|
| Astra | 112 | 1573093 | 31106 |
| V12 | 82 | 1749932 | 63109 |
| 正確證據對照 | 6 | 87181 | 114 |
| 評分 | 55 | 753111 | 7496 |

未按各臂 token 數配平。公開資料可能進入模型訓練；五套先導的題型與評分尺度各異，未計跨 benchmark 總分。建議下一輪先固定 V12，優先改善 FinanceBench 標註頁召回率，並在額外未用的 DiscoveryBench 任務採獨立評審重評。

## 來源版本

- [kanishkg/boxing-gym @ b43e38cb](https://github.com/kanishkg/boxing-gym/tree/b43e38cb03d09c13efa9cf4d9bae740d51157bfd)
- [ChicagoHAI/HypoBench-datasets @ 7e4bbc34](https://github.com/ChicagoHAI/HypoBench-datasets/tree/7e4bbc341ee90b7efaa607f67a81543cd68cdf2e)
- [allenai/discoverybench @ c31fcf01](https://github.com/allenai/discoverybench/tree/c31fcf011e070f021a5f5b906896d0821f6880e8)
- [behavioral-data/BLADE @ 6118fa8d](https://github.com/behavioral-data/BLADE/tree/6118fa8d5007b91aa8c91c518182db82446a4547)
- [patronus-ai/financebench @ cc39aeb4](https://github.com/patronus-ai/financebench/tree/cc39aeb4afdf33909ee1412188bf89035950c2eb)
