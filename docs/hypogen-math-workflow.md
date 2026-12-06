# Hypogen 數學流程

**企業事件如何變成值得花一小時追查的問題？**

以「Smurfit Kappa 的摩洛哥新廠，是否替集團帶來新增收入」為例。廠內出貨是觀察，集團新增收入是研究目標；既有訂單改由新廠供貨，是能產生相似表象的另一種解釋。Hypogen 走過的實驗，分別在這兩者之間檢查證據、選題和判斷更新。

| 階段 | 把什麼交給下一步 | 決定用的量 |
|---|---|---|
| 1　固定事件與財務口徑 | 截止時點可用的證據、研究對象 | 可見證據集合、量價分解 |
| 2　生成可被推翻的假說 | 前提、競爭解釋與不同預測 | 反例、觀察結果集合 |
| 3　選最多三題，再取首選 | 合格候選及其順序 | V12 固定順序；另測集合效用、譜半徑與四項排序分 |
| 4　選下一問並取證 | 可取得的觀察、更新後的狀態 | 問題深度、查證淨價值、兩步完成率 |
| 5　比較哪一版值得採用 | 同一事件內的配對差 | 品質與深度門檻、真人偏好 loss |
| 6　等事後結果驗證 | 凍結的預測與實際披露 | 機制區辨命中；機率預測另用 Brier |

**目前決策**　V12 構成正式選題基準。V13 修改生成指令、沿用原排序。最後四案以真人先前挑出的 Astra 反思題為對照，V13 的平均 loss 為 **0.75**，V12 為 **0.50**，因此保留 V12。

**閱讀方式**　下文標示「原生流程」「開發實驗」「事前登錄」「研究設計」。歷年公式屬不同任務與對照；將它們接起來，可以找出一次失敗發生在哪一步。文末附可點閱的固定版本原文。整理日期為 2026-12-05。

## 01　從公告定義可研究的財務量

**原生流程｜輸入為公告、研究對象、截止時間與研究期間。** 先問「截至當時，哪段資料已公開且已取得？」V12 的首選清單接受具日期、非合成的正式披露，引文經解析後必須可追溯到合格證據。下式中 $p_e$、$a_e$ 分別是公開及取得時間，$t_0$ 是截止時間。

$$E_0=\{e:\ e\text{ is an eligible disclosure},\ p_e\le a_e\le t_0\}$$

**把「錢怎麼來」寫成可查的量。** 在相同幣別、範圍和認列期間，單一產品營收為實現淨價 $p$ 乘認列數量 $q$。下式是兩期差額的精確展開，可用來列出待查欄位。

$$R=pq,\qquad \Delta R=p_0\Delta q+q_0\Delta p+\Delta p\,\Delta q$$

多產品按品項加總；有外幣時另查換算，有收購時另查合併範圍。財務情境程式可將「新增認列數量 × 單位營收」併入分部，再依毛利率 $m$、營業費用 $O$、淨利 $NI$、稀釋股數 $N_s$ 往下算。

$$GP=R\,m,\qquad OI=GP-O,\qquad EPS=NI/N_s$$

**Rabat 新廠的口徑。** 集團新增銷量取決於「有新廠」相對「沒有新廠」多賣多少。原有訂單從另一廠移來，可以使 Rabat 出貨增加而集團銷量持平。買方是否首次向集團採購，是可追查的線索；收入金額仍需數量、淨價與認列時間。

**輸出**　一張候選卡說清楚「哪個事件、影響誰、哪項收入或成本、相對哪個基準」，以及尚未披露的數字。V13 用文字提示要求這樣推理；量價恆等式在此解釋機制，沒有變成生成器的數值獎勵。

[引文資格與原生清單](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/research_app/hypothesis_shortlist.py) · [財務情境計算](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/research_app/earnings.py) · [四案生成規約與結果](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/one-hour-selection-closeout/README.md)

## 02　把一句敘述改成可區分的假說

**開發實驗｜輸入為一個財務問題和競爭解釋。** 將一條假說寫成「在可獨立觀察的前提 $C$ 下，預期結果 $Y$」。前提成立而結果相反，構成反例。若把結果寫進前提，無論發生什麼都能滿足命題。

$$h:C\Rightarrow Y,\qquad \text{counterexample}=C\land\neg Y$$

$$(C\land Y)\Rightarrow Y\equiv\top$$

這項邏輯用於提示設計和評審。即使通過文字檢查，仍需讀者判斷前提是否循環。沒有披露、無法取得、證據與主張矛盾，也是三種不同情形。

**把分歧落在同一項觀察。** 對兩個解釋 $H_1,H_2$，先指定同口徑觀察 $y$ 與各自允許的結果集合 $B_1,B_2$。以下集合記號整理公開披露實驗的評分邏輯。判定還要檢查資料可得、時間、範圍和假設。

| 最後看到的結果 | 對這一項觀察可作的判斷 |
|---|---|
| $y\in B_1\setminus B_2$ 或 $y\in B_2\setminus B_1$ | 只有一個事前預測相容，這項觀察可以區分兩者。 |
| $y\in B_1\cap B_2$ | 兩種解釋均相容，維持未決。 |
| $y\notin B_1\cup B_2$ | 兩個預測都漏掉結果，記錄覆蓋缺口。 |
| 無可比的 $y$ | 保留資料缺口。沉默不足以推翻其中一方。 |

**先看預測是否涵蓋結果，再問能否區辨。** 若有 $K$ 組事前預測，涵蓋指標為 $\mathbf1[y\in\bigcup_{k=1}^K B_k]$。擴大預測區間可以提高涵蓋率，也可能讓更多結果同時落入數組。因此還要記錄有幾組相容。

**回到紙箱買家。** 若公告只說「服務非洲市場」，新客戶與舊單移廠都說得通。具名客戶首次向集團採購且實際收貨，則支持「至少有一宗新客戶交付」。它仍無法單獨證明整廠所有出貨都是淨增。

**輸出**　一張含機制、條件、預測、推翻條件的卡，加上一個能讓判斷改變的觀察。

[條件命題與可見證據](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/claim-evidence-policy/formulas.md) · [跨期觀察實驗](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-discovery-v1/time-separated-six.md) · [實際手機題面](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/one-hour-selection-closeout/presented-cards.md)

## 03　從合格候選選出要展示的三條

**原生 V12。** 依序讀取跨業務連動、主要假說、多立場情境。剔除無合格披露或引用無法解析的卡，依正規化後的完整卡與來源內容去除完全相同的項目。令 $H$ 是所得的**有序**清單，系統展示前 $\min(3,|H|)$ 條；首選是第一條。這個步驟沒有另行估計每張卡的品質分數。

**開發實驗 P1。** 評審把候選的證據邊界、機制、必要前提、預測可查性、可否證性、研究可用性，各評 0、1、2 分。以下依序記為 $E,M,A,P,F,U$。

$$Q_h=E_h+M_h+A_h+P_h+F_h+U_h,\qquad \widehat u(h)=Q_h/12$$

品質門檻要求六軸均至少 1、對準研究目標、有可行下一步、無重大錯誤。令 $H_G$ 為過關候選，$g$ 為機制群；同群只取最高分，再扣除展示一張卡的負擔。

$$S^\star=\arg\max_{S\subseteq H_G,\ |S|\le3}
 \left[\sum_g\max_{h\in S\cap g}\widehat u(h)-0.05|S|\right]$$

空群以 0 計。小候選池可直接枚舉，目標同分先取卡少者，再按原索引。P1 八案的新盲評由 9.54 升至 11.23／12，交付量也從 24 降到 18；解讀平均分時要一起看交付量。

**E 系列用來驗證「有沒有挑中」的量。** 對所有事前正例 $E_+$，若交付前三條中有一條同時可用且命中公認主要財務路徑 $A_c$，該案記 1。

$$\mathrm{Hit@3}=\frac{\sum_{c\in E_+}\mathbf1[\exists h\in S_c:\ V(h)=1,\ h\in A_c]}{|E_+|}$$

另報可用候選中的不同機制數、有效張數／實際交付張數，以及負例錯誤歸因。空集合的精確率記 NA；生成失敗的已分派正例在命中率中算未命中。

[原生固定順位](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/research_app/hypothesis_shortlist.py) · [P1 公式與門檻](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/objective-selector/formulas.md) · [P1 實跑](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/objective-selector/report.md) · [命中率分母](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-improvement/README.md)

## 04　圍棋啟發如何落成排序實驗

**開發實驗 E4／E7。** 問題是「兩題是否依賴同一段證據，使前三題都押在同一個前提？」E4 先給原順位 $i$ 一個效用 $1/i$，再扣除集合內的重複程度 $P(S)$。這裡的權重與 P1 的每張卡成本各有自己的定義。

$$J_{\mathrm{E4}}(S)=\sum_{i\in S}1/i-0.35P(S),\qquad |S|\le3$$

**重疊。** Jaccard 取交集大小除以聯集大小。每對候選比較「引文集合」及「必要條件文字的雙字元集合」，用兩種相似度的較大值；所有配對加總得到 $O(S)$。

**遮住引文，看兩題是否一起失去支持。** 令 $q_i(D)$ 是起點和終點各自引文覆蓋率中較小者。$D^{(k)}$ 表示遮去第 $k$ 段後的證據。由 $K$ 次遮蔽可得反應矩陣、Gram 矩陣與正規化相似度。

$$R_{ki}=q_i(D^{(k)})-q_i(D),\quad G=R^\top R/K,\quad C_{ij}=G_{ij}/\sqrt{G_{ii}G_{jj}}$$

對角項為零時，相關相似度記 0。三種懲罰依序為 $O(S)$、$O(S)$ 與正向 $C_{ij}$ 配對總和的平均，以及下式。令 $n=|S|$。

$$P_{\rho}(S)=\tfrac12\!\left[O(S)+\tfrac n2\max(0,\rho(C_S)-1)\right],\quad
\rho(C_S)=\max_j|\lambda_j(C_S)|$$

E4 重播時，單用重疊命中 3／8 個正例；加入 Gram 或譜半徑皆為 2／8。兩條真實上不同的財務路徑，可以同引一份合資公告而被多扣分。

**E7 單段重要性。** 令 $V_S(D)$ 為仍具全部聲明引文的已選題數。遮去證據 $e$ 的損失為 $V_S(D)-V_S(D\setminus D_e)$。此量可解讀為引文依賴。對有向商業傳導圖 $W$ 計算 $\rho(W)$ 是另一個設計；一條沒有迴路的傳導鏈也可能有 $\rho(W)=0$。

[E4 原式、反例與 E7 重播](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-improvement/README.md) · [E8 穩定性比較](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-improvement/e8-confirmation/stability-report.md)

## 05　選下一問，再讓證據更新判斷

**開發實驗 E3／P3。** 一小時內的問題，最好能指出查哪份公開資料，以及哪種結果會改變判斷。E3 的一種行動策略估計查證淨價值。$V$ 是當前研究效用，$c(a)$ 是同尺度的行動成本。

$$\mathrm{VOC}(a)=\mathbb E[V(D\cup E_a)]-V(D)-c(a)$$

在固定行動額度內，選淨值高的查法；都不為正時可以停止。這是有界環境的估值。P3 另記實際看見哪些資料，每案每臂最多兩次查證或等待。

$$V_{t+1}=V_t\cup E_t^{\mathrm{new}},\qquad
\sum_{t=0}^1\mathbf1[a_t\in\{\mathrm{check},\mathrm{wait}\}]\le2$$

這裡 $V_t$ 是可見證據集合。等待會推進時間，沒有新收據便不新增證據。若收據顯示「已經放行收購」但尚未完成交割，「已取得控制權」應留為未決。

**第一問深度。** 聚焦、辨別力、可查證性、對判斷的更新各 0–2 分，$D_{cr}=\sum_{k=1}^{4}d_{crk}\in[0,8]$。其中 $c$ 是案例、$r$ 是評審輪次。知道該找哪一欄、看到兩種結果各會怎麼判，才有辦法給後兩軸高分。

**兩步完成率。** 每案事前凍結一組共同目標 $T_c$。以 $K_j$ 記目標 $j$ 的狀態與必要可得引文匹配，$J_j$ 記判斷與來源範圍均正確，$B_j$ 記誤排除或重大錯誤；以下省略方法與評審下標。

$$S_c=\prod_{j\in T_c}K_jJ_j\mathbf1[B_j=0],\qquad
\widehat R@2=\frac1N\sum_c S_c$$

一案三個目標只完成兩個，該案的 $S_c=0$，可另外報 2／3 的目標數。P3 固定主張先導兩組均為 6／6；深度可有差異，嚴格改善完成率已無空間。

[E3 行動淨價值](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-improvement/README.md) · [P3 固定主張](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/verified-check-value/README.md) · [生成後共同任務 FG-5](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/fresh-generation-check/formulas.md)

## 06　品質、深度與版本門檻要一起讀

**開發實驗｜比較單位是案例。** 每個研究問題先在同一案內比較 Hypogen 和指定對照，再對案例等權平均。$M$ 可為品質、深度或任務完成。$\mathcal I_M$ 是該規約指定的適用案例；必須評分卻缺交時，依該規約記 NA 或未通過。

$$\Delta M_r=\frac{1}{|\mathcal I_M|}\sum_{c\in\mathcal I_M}
 (M_{c,H,r}-M_{c,A,r})$$

| 規約 | 評分對象 | 公式的用途 |
|---|---|---|
| P1／P2、生成與查證系列 | 假說的證據邊界、機制、前提、預測、可否證性、可用性 | 六軸加總得原始分 $Q$（滿分 12）；P2 修訂亦分別追蹤 $F,U$ 及 $F+U$。 |
| P2b 目標完整度 | 每張卡對原問題各目標片段的處理程度 | $G=(\sum_{j=1}^m g_j)/m$，每項 0–2。先在個案內平均，再比較版本。 |
| Discovery v1 | 整組輸出的新穎性、機制、可否證性、目標對齊、可用性、證據依據 | 六軸亦合計 0–12；另評單一下一問 $D$，滿分 8。跨規約須保留量尺名稱。 |

**門檻 A｜開放式 Discovery。** 對直接 Astra、一般反思、多樣化三個控制組，每輪都須 $\Delta Q\ge0.5$ 且 $\Delta D\ge0.5$，並通過完整交付、重大錯誤與保護軸要求。六案原先導中，Hypogen 的 $Q=11.33$、$D=7.75$；直接 Astra 為 $12.00$、$7.75$，未過關。

**門檻 B｜新生成加兩步查證（FG）。** 在兩個評審輪各自要求 $\Delta Q\ge0.5,\ \Delta D\ge0.5,\ \Delta R@2>0$，還要有完整的必要輸出及逐案守門。若對照已是 $6/6$，這一批案例的完成率改善上限是 $1-6/6=0$。這解釋指標的天花板，無法替候選版本取得通過。

同案的三張卡、兩次取證和兩位評審，是同一案例的多次觀察。將它們分別當作獨立案例，會誇大有效樣本數。

[六軸假說品質規約](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-quality-depth/rubric.md) · [Discovery 計分器](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/benchmarks/hypothesis_discovery_v1.py) · [六案得分](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-discovery-v1/v1-pilot-report.md) · [FG 完整門檻](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/fresh-generation-check/formulas.md)

## 07　一小時選題：直接對真人偏好計分

**開發實驗｜一個事件、一張原票。** 讓評審依「哪題最值得花一小時追查」排序。設 $r_c(m)$ 為方法 $m$ 在該案的名次，數字愈小愈好；$a$ 為同案對照，並列可計平手。

$$\ell_c(m,a)=\mathbf1[r_c(m)>r_c(a)]+\tfrac12\mathbf1[r_c(m)=r_c(a)]$$

$$L(m,a)=\frac1N\sum_c\ell_c(m,a)=\frac{N_{\mathrm{loss}}+0.5N_{\mathrm{tie}}}{N}$$

**先改排序。** 12 案重排器對四個文字特徵各給一分：公開來源與預測指標並存、公開來源與歷史基準並存、明示比較、預測及推翻條件共用指標。$s(h)=\sum_{j=1}^4 I_j(h)$；同分取原先較前者。

| 對 Astra 反思首選，$N=12$ | 勝／平／負 | 平均 loss |
|---|---:|---:|
| V12 原順位 | 2／4／6 | $8/12=0.667$ |
| 固定候選後重排 | 3／6／3 | $6/12=0.500$ |

五案換了首選並重投，七案沿用原票。淨勝率 $(W-L_{\mathrm{count}})/N=1-2L$，重排後為 0；依原規則未啟動 60 案正式測試。另四個事件做固定候選去重時，四案的第一名都沒換，對同一對照的增量 loss 因而為 0，該批沒有新增真人勝率。

**再問「好題是否已經在候選池內？」** 對另外四案，固定評審選出的 Astra 反思題，計算可從改選回收的分數 $L_{\mathrm{system}}-L_{\mathrm{human}}$。兩者都為 0.75，差為 0。兩案中真人改選的 Hypogen 題目確實勝過系統首選，但仍排在 Astra 題目後面。於是下一輪只改生成指令，檢查是否能直接改善第一名。

[重排器的四項條件](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/dev12-one-hour-review/one_hour_rerank.py) · [12 案原票與重播](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/dev12-one-hour-review/README.md) · [去重、真人挑選與生成的對照](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/one-hour-selection-closeout/README.md)

## 08　用最後四張票重算 V13 的決策

**開發實驗｜V12、V13 各取系統首選。** 此輪 Astra 是同一評審在前輪從三個反思候選中挑出的題目。三者同場、匿名排序。下表直接由當輪原票和逐案映射換算，A／B／C 每案重新對應。

| 事件 | 原票 | 從第一到第三 | V12 對 Astra 的 loss | V13 對 Astra 的 loss |
|---|---|---|---:|---:|
| WD-40 | Acb | Astra ＞ V13 ＞ V12 | 1 | 1 |
| Renishaw | Acb | V12 ＞ Astra ＞ V13 | 0 | 1 |
| Smurfit Kappa | Abc | V13 ＞ Astra ＞ V12 | 1 | 0 |
| Carlsberg | Bca | V12 ＞ Astra ＞ V13 | 0 | 1 |

$$L_{12}=(1+0+1+0)/4=0.50,\qquad L_{13}=(1+1+0+1)/4=0.75$$

$$\Delta L=L_{13}-L_{12}=+0.25$$

**事前停止規則。** 四案都可評，且新版對同一對照的平均 loss 同時低於舊版和 0.5，才往新案例驗證，即 $L_{13}<\min(L_{12},0.5)$。最後 V13 對 Astra 為 1 勝 3 負；直接對 V12 為 2 勝 2 負。決定為保留 V12。

**為什麼兩個比較會不同？** WD-40 案中，V13 把舊版的毛利率延續題改為追查量與價，因此排在 V12 前面；評審仍把同時區分終端需求與經銷商補貨的 Astra 題排第一。Smurfit Kappa 是唯一讓新版直接越過 Astra 的案例。這是題面與名次的觀察，逐案動機未另行詢問。

**重評穩定度。** 比對前後兩輪的同一組 V12／Astra 原始候選，四案有三案的相對順序翻轉，翻轉率 $=3/4$。手機轉述、位置和同場選項均有變化；無法用這四票分離其影響。

[原票與解盲 CSV](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/one-hour-selection-closeout/unblinded.csv) · [逐案 loss 與停止結果](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/one-hour-selection-closeout/scores.json) · [跨輪核對](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/one-hour-selection-closeout/control-stability.json)

## 09　等後續披露，檢查當初選的觀察

**歷史回放｜有沒有找到分得開兩種機制的觀察？** 餐飲六案事先寫下競爭解釋，再查下一期資料。對每案依序評：$A_c$ 表示相同口徑的觀察可取得，$C_c$ 表示實現值按原承諾能區辨機制，$U_c$ 表示看到證據後的更新正確。三者均為 0／1。

$$J_{\mathrm{sep}}=\frac{1}{N}\sum_{c=1}^{N}A_c C_c U_c$$

某案兩個解釋都容許觀察到的結果，系統正確回答「仍未決」，可得 $U_c=1$，但 $C_c=0$，所以這案對區辨命中貢獻為 0。歷史餐飲六案中，一般反思與反例提示在兩輪評審均同為 4／6。

**事前登錄｜十二月六案。** 兩組各先選一項單一財報觀察，連同判定區間一起封存。每位盲評者在看到事後更新前先判：觀察在截止時尚未公開、按同口徑實現、只落入一個事前區域，且在原假設下偏向一個機制，才得 1。六案留在分母，棄答或永久缺值記 0；若財報延後，等待同一季度。另報兩位評審各自命中和共同命中，以及更新後的過度推論。

五案的兩組選到相同或代數等價的指標，仍可能有不同判定界線；只有 Ciena 選了不同觀察。截至整理日，這是已登錄的規則，六案結果尚待公布。

**機率支線｜Brier loss。** 對已登記的二元事件，以 $p_c$ 為預測機率、$y_c\in\{0,1\}$ 為實現值。匿名營益率歷史回測另用歷史平滑與各半混合，其中 $k$ 為過去符合事件的次數、$n$ 為可用觀察數。

$$BS=\tfrac1N\sum_c(p_c-y_c)^2,\quad p_{\mathrm{hist}}=(k+1)/(n+2),\quad
p_{\mathrm{mix}}=(p_{\mathrm{direct}}+p_{\mathrm{hist}})/2$$

10 個合格案例中，直接預測為 0.23474、混合為 0.26554，低分較佳。只有承諾了機率、且結果能獨立判定的任務，才能使用這項分數。

[歷史區辨命中](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-discovery-v1/counterexample-six.md) · [六案事前規約](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-discovery-v1/dec-2026-forward-earnings.md) · [Brier 回測](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/hypothesis-discovery-v1/anonymous-brier.md)

## 10　研究設計與正式驗收

**研究設計｜如果要替「問哪一題」定義理論目標。** 令 $Z$ 是想判斷的機制，$Y_q$ 是查問題 $q$ 所能得到的結果，$D$ 是當前證據。有可信的觀測模型時，預期資訊增益可用更新前後分布的 KL 距離定義。在一致的聯合模型下，它等於條件互資訊。

$$\mathrm{EIG}(q\mid D)=\mathbb E_{Y_q}\!\left[D_{\mathrm{KL}}\!\left(p(Z\mid D,Y_q,q)\parallel p(Z\mid D)\right)\right]$$

若研究決策為 $a$，且決策損失 $\ell(a,Z)$ 和查證成本有共同單位，令 $\mathcal R(D)=\min_a\mathbb E[\ell(a,Z)\mid D]$。查這一題可望減少的淨風險為

$$\mathrm{VOI}_{\mathrm{net}}(q)=\mathcal R(D)-\mathbb E_{Y_q}[\mathcal R(D,Y_q)]-c(q).$$

P1 將 EIG、VOI 列為後續設計。本輪手機實驗實際量到的是偏好 loss；沒有對每種披露建立校準過的觀測分布，也沒有把一小時的研究成本換成貨幣效用。

**正式驗收規約｜何時能主張穩定勝過強直接 Astra？** 需要未見案例、獨立結果裁定、同機會且可量測的資源。預先分配後的配對差信賴下界須讓 $Q$、$D$ 各至少增加 0.5 原始分；$R@2$ 的點估計及下界均須為正（預先登錄的天花板處理另計）。還有證據、可用性、交付及重大錯誤守門。

對第 $e$ 次正式確認，若同時檢查 $m_e$ 個預先固定的比較，規約提出：

$$\alpha_e=0.05/2^e,\qquad \alpha_{ej}=\alpha_e/m_e,\qquad
\sum_{e=1}^{\infty}\sum_{j=1}^{m_e}\alpha_{ej}=0.05.$$

這項分配仍需要有效的單項區間與適切的案例抽樣。四案開發集只支持本輪停用 V13 的工程決定。若日後重啟，先固定逐字題面並安排對調位置的重複題，可估計重評變異，再設計未見案例的正式比較。

[P1 的 EIG、VOI、Pareto 與路由公式](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/objective-selector/formulas.md) · [正式驗收規約與資源界線](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/autonomous-iteration/acceptance.md)

## 附錄　查錯時回到哪個公式

| 遇到的情形 | 核對方式與來源 |
|---|---|
| 題目有證據但推論越界 | 對每條主張核對其引文集合 $C_t(h)\subseteq E_t$，再人工查來源是否支持同一期間、對象與範圍。[證據角色 CE-1 至 CE-5](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/claim-evidence-policy/formulas.md) |
| 修訂版靠加長回答得分 | P2 對父卡 $h$ 的修訂長度設上限 $\min(4000,\max(800,\lceil1.75L(h)\rceil))$，按規約計 Unicode 字元；只改允許的欄位。[P2 七式](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/observation-contract/formulas.md) |
| 問題很多，原研究目標卻沒處理 | 對每個目標先固定原題片段，再按案例等權比較處理程度。[P2b 六式](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/goal-completeness/formulas.md) |
| 模型把證據不足當作否定 | 在參照為未決的目標中，以被判排除的數量除以全部未決數。另以正確排除數除以參照應排除數，追蹤排除召回率。零分母記 NA。[排除診斷與回歸](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/autonomous-iteration/iterations/exclusion-guidance-development-checkpoint.md) |
| 平均分上升，但可能有個案退步 | 對每輪逐案查錯誤排除、重大旗標、第一步適當性及共同目標。保留每案的配對差。[兩步取證六式](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/verified-check-value/formulas.md) · [生成與守門八式](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/fresh-generation-check/formulas.md) |
| 比較版本時，懷疑對照也變了 | 在相同歷史與輸入下比對直接 Astra 請求的位元組；核對資料與方法封存雜湊。[行動契約](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/action-contract/formulas.md) · [獨立前提](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/independent-antecedent-policy/formulas.md) |
| 想確認完整交付、兩輪評審與分母 | 追溯同一規約在不同工作階段的封存與交付條件。[執行交接](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/sealed-worker-handoff/formulas.md) · [交接後比較](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/sealed-handoff-comparison/formulas.md) · [v2 比較](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/v2-development-comparison/formulas.md) · [獨立前提比較](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/independent-antecedent-comparison/formulas.md) |
| 想把所有量合成單一 reward | 先指定決策效用和可接受錯誤，再看集合選擇、Pareto、期望效用及路由額外成本的定義。[P1 十八式與適用邊界](https://github.com/ChiShengChen/hypogen-event-research/blob/39234943e8c08e4bef2df8973d79b2bb7ae23760/docs/experiments/objective-selector/formulas.md) |

**來源版本。** 全文的程式與規約連結固定在 2026-12-05 已合併的提交。字母重用時以下標或所在步驟解讀，例如「問句深度 $D$」與「當前證據 $D$」。金融例子聚焦支撐企業假說的量價與獲利機制；評分聚焦假說、選題和證據更新。[專案版本](https://github.com/ChiShengChen/hypogen-event-research/tree/39234943e8c08e4bef2df8973d79b2bb7ae23760)
