# 目標函數、可計算量與驗收條件

本文件將可立即計算的工程代理量與需要後續資料的研究目標分開。P1 僅實作候選門檻與集合選擇；EIG、VOI、預測更新回饋、全流程優越驗收與 router 分析是後續設計，不能當成已實作或已測得的成績。實作順序見 [plan.md](plan.md)，文獻及支持範圍見 [references.md](references.md)。

## 1. 符號與證據層級

| 符號 | 定義 |
| --- | --- |
| $H$ | 一案中已通過來源資格、保留原文的候選池 |
| $h$ | 一條候選假說 |
| $S\subseteq H$ | 最後展示的集合 |
| $D$ | 決策時點可見的證據與查證歷史 |
| $g\in\mathcal G$ | 同一案中的實質機制群 |
| $q,Y_q$ | 一個可選查證與它可能得到的結果 |
| $Z$ | 與原研究目標相關的未知狀態或參數 |
| $\theta$ | 可調整的提示、選擇、修訂、查證或路由策略 |

schema、來源 ID 與時間資格屬可機械核對的條件。目標對齊、可否證性、語義支持及機制分群是評審代理量；即使記錄為布林值，也不是形式證明。真實觀測與獨立裁定的結果尚屬另一層證據。

## 2. 候選品質代理值與門檻：P1 實作

每軸 $E,M,A,P,F,U\in\{0,1,2\}$，分別代表證據邊界、機制、必要前提、預測可檢查性、可否證性與研究可用性。沿用原有 rubric 的六軸定義，不回頭改動舊分數。

$$
\widehat u(h)=
\frac{E_h+M_h+A_h+P_h+F_h+U_h}{12}.
\tag{1}
$$

這是預先定義的等權效用代理，不是 $P(h\text{ 為真})$，也不是校準後的成功率。0–2 的描述量尺不是自然比例尺度；差值應以分數與對應案例解讀，不能直接改寫為「真實品質增加若干百分比」。

令 $A_h^{\rm goal}$ 表示對準原目標，$A_h^{\rm next}$ 表示有實際可採取的下一步，$B_h$ 表示有重大錯誤旗標。語義門檻為：

$$
G(h)=
\mathbf 1\!\left[
\min(E_h,M_h,A_h,P_h,F_h,U_h)\ge 1
\;\land\;
A_h^{\rm goal}
\;\land\;
A_h^{\rm next}
\;\land\;
\neg B_h
\right].
\tag{2}
$$

先以來源資格決定 $H$，再以 $G(h)$ 決定三種新策略的可選候選。source_order 保持原本合格池的順序，不依新語義分數過濾。語義門檻本身會判錯，因此最終驗收必須獨立；門檻通過不代表候選被證實。

不能把「已有證據支持整個機制」加入所有候選的硬門檻，否則會把合理的條件性待驗假說排除。已有據與有用待驗應分開計數。

## 3. 去重機制效用：P1 主策略

$$
J_{\rm select}(S)=
\sum_{g\in\mathcal G}
\max_{h\in S\cap g}\widehat u(h)
-\lambda |S|,
\qquad \max\varnothing=0.
\tag{3}
$$

$$
S^\star=
\arg\max_{\substack{S\subseteq H,\ |S|\le K\\
G(h)=1\;\forall h\in S}}
J_{\rm select}(S),
\qquad K=3.
\tag{4}
$$

同一機制群只計最高品質候選，重複卡片不疊加效用；不同且相關的機制可以增加覆蓋。完整池與原文仍保留，選擇不等於刪除歷史研究。

本輪主設定為 $\lambda=0.05$，敏感度值為 $0,0.25,0.5,0.75$。$\lambda$ 的單位是每張卡片的代理效用負擔；它不是美元成本，也不是天然正確常數。所有敏感度結果一併報告，不以驗收分數最高的值事後替換主設定。

小候選池可精確枚舉 0–3 條組合。目標同分時，依序偏好較少張及較早的原索引組合；展示順序為品質降序，同分依原順序。若沒有候選通過門檻，空集合是合法結果；但其內容平均為 NA，不能被視為滿分交付。

式 (3)–(4) 是本專案的工程提案。相關性與去重兼顧的設計可參考 MMR [R5](references.md#r5-mmr)，但本式不是原論文的 MMR 公式，也沒有由該文推出 Hypogen 的效果或最佳參數。

### Pareto 替代：本輪不作主策略

若不希望先決定單一卡片負擔，可比較：

$$
\mathbf v(S)=
\left(
\sum_g\max_{h\in S\cap g}\widehat u(h),
\;\#\{g:S\cap g\ne\varnothing\},
\;-|S|
\right).
\tag{5}
$$

若另一集合的所有分量皆不差且至少一項較好，則原集合被支配。保留未被支配的集合，並明示偏好與取捨。Pareto 前緣不會自動產生唯一最佳答案，也不能省略原目標相關性與錯誤門檻。

## 4. 預期資訊增益：需要觀測模型，P1 未實作

$$
\operatorname{EIG}(q\mid D)=
\mathbb E_{Y_q\sim p(y\mid D,q)}
\!\left[
D_{\rm KL}\!\left(
p(Z\mid D,Y_q,q)
\;\Vert\;
p(Z\mid D)
\right)
\right].
\tag{6}
$$

在一致的聯合機率模型下，這等於條件互資訊：

$$
\operatorname{EIG}(q\mid D)=I(Z;Y_q\mid D,q).
\tag{7}
$$

如只有一個查證預算限制，可選：

$$
q^\star=\arg\max_{q:C(q)\le b}
\operatorname{EIG}(q\mid D).
\tag{8}
$$

EIG 是 Bayesian experimental design 的標準效用之一 [R2](references.md#r2-bayesian-experimental-design)。套用到 Hypogen 前，至少需要可信的 $p(Z\mid D)$ 與 $p(Y_q\mid Z,D,q)$，或等價的聯合模擬程序，並檢查模型錯置。

本專案的必要限制：

- $Z$ 是實際研究目標的未知量；不能把可能同時成立的假說卡片直接 softmax 成互斥類別。
- 結果空間須容納混合原因、資料取不到及口徑不明；沒有觀測到資料，不能在未建模情況下被當成反證。
- LLM 自報的機率與想像結果不是已校準觀測模型；由此算出的漂亮小數仍可能只反映自我確信。
- 問題應與研究目標相關。與決策無關但容易辨識的未知，也可能具有高 EIG。

目前 QuestionDraft 只有解釋、預期觀測及更新文字，沒有這些機率分布；P1 也沒有執行新查證。因此不報數值 EIG。

## 5. 資訊價值與 Bayes risk：需要效用定義，P1 未實作

若目標是改善研究行動，定義：

$$
\operatorname{VOI}(q\mid D)=
\mathbb E_{Y_q\mid D,q}
\left[
\max_a\mathbb E[U(a,Z)\mid D,Y_q,q]
\right]
-
\max_a\mathbb E[U(a,Z)\mid D]
-
C_U(q).
\tag{9}
$$

$a$ 可以是繼續投入、縮小主張、撤回或等待，$U$ 是事先說明的研究效用；$C_U$ 必須換算到相同效用單位。不能直接把 bits、美元、分鐘與 0–2 評分相加而不說明換算。此式是一般期望效用設計在本專案研究行動上的具體化；一般 BED 效用框架見 [R2](references.md#r2-bayesian-experimental-design)。

用損失寫法，令：

$$
\mathcal R(D)=\min_a \mathbb E[L(a,Z)\mid D].
\tag{10}
$$

在對應的效用／損失定義下，淨查證價值可寫為：

$$
\operatorname{VOI}(q\mid D)=
\mathcal R(D)
-
\mathbb E_{Y_q\mid D,q}
[\mathcal R(D,Y_q,q)]
-
C_L(q).
\tag{11}
$$

停止或等待需保留為可選行動。若所有可行查證的預期淨價值都不正，不應為了多產生問題而強行追問。這個結論依賴模型、效用與成本估計，不能由未校準的自報數字直接保證。

## 6. 可觀測預測與查證後回饋：P1 未實作

對預先註冊、到期後可裁定的二元事件，使用：

$$
L_{\rm Brier}=
\frac{1}{N}\sum_{i=1}^N(p_i-y_i)^2,
\qquad y_i\in\{0,1\}.
\tag{12}
$$

這是二元 Brier loss 的常用尺度；與把兩類都求和的形式相差固定倍數。它是 proper scoring rule，可評估機率預測，不等於整個假說的真實性、新意或研究價值。[R1](references.md#r1-proper-scoring-rules)

在同一組事先固定的預測目標上，查證更新回饋可定義為：

$$
R_{\rm update}=
L_{\rm before}-L_{\rm after}.
\tag{13}
$$

此式是本專案提議的前後對照指標。若加入成本，必須使用預先聲明、單位相容的轉換，或另以預算作約束。它不能靠更換較容易的目標取得改善。

主體、指標、範圍、期限與裁定程序必須在觀測前固定。未決不當作 $y=0$，預測覆蓋與未決數另報。若查證直接揭露了評分答案，更新後能複述答案不構成前瞻預測能力；事實查核任務應改評獨立裁定的更新正確性。對同一已看過結果反覆修訂，只能作開發，不能作獨立驗收。

## 7. 全流程外層優化：本專案提案，P1 不作正式驗收

令強 Astra 基線為 $A$，先把各指標轉成越大越好：

$$
\Delta_j(\theta)=
M_j(H_\theta)-M_j(A).
\tag{14}
$$

錯誤率、成本與延遲的方向須反轉。每個尺度 $s_j>0$ 是事先指定的有意義改善單位，不用可能為零的 baseline 或樣本變異作分母。

$$
\begin{aligned}
\max_\theta\quad&
\min_{j\in\mathcal I}
\frac{\Delta_j(\theta)}{s_j}\\
\text{subject to}\quad&
\Delta_k(\theta)\ge-\delta_k,
&&k\in\mathcal G,\\
&C(H_\theta)\le B.
\end{aligned}
\tag{15}
$$

$\mathcal I$ 是有改善空間的主指標；$\mathcal G$ 是必須守住的指標，包含錯誤、目標對齊、可否證性、重要路徑覆蓋及交付等。基線已滿分的維度不能要求嚴格提高，應作為守門指標。成本也可用金額、token 與延遲的多個預算分別限制。

式 (15) 是針對本專案的 max-min 設計提案，沒有宣稱是任何引用文獻對 Hypogen 的定理。它能表達避免用單一優勢抵銷弱點的偏好，但效用量尺、門檻及評審仍需外部驗證。

### 獨立測試的驗收條件

在未用於選參數的測試集上，應檢查配對差異的同時信賴下界：

$$
\operatorname{LCB}^{\rm simultaneous}_{k,1-\alpha}
\big(\Delta_k(\theta)\big)\ge-\delta_k,
\quad k\in\mathcal G.
\tag{16}
$$

若要宣稱某個主指標優越，該指標的相應下界需大於零。若主張所有指定主指標都優越，必須逐項滿足，不能只挑顯著的一項。

$\delta_k=0$ 才是嚴格不劣；$\delta_k>0$ 只能稱在預定容許範圍內不劣。對零錯誤或天花板指標，有限樣本尤其不能證明未來零傷害。

統計單位為案例／發行人，重複生成與多輪評審須保留群聚關係。使用同時區間或適當多重比較控制；樣本量、最小重要差異與可接受風險需先定義。P1 的八個舊案例與兩輪同模型覆核，不足以完成這種強主張。

## 8. Astra fallback 不是自動不退步保證

若 $g(x)\in\{0,1\}$ 決定一案使用 Hypogen 或退回 Astra，在相同輸出效用尺度下：

$$
\Delta_{\rm router}
=
\mathbb E\left[
g(x)\big(U_H(x)-U_A(x)\big)
\right].
\tag{17}
$$

gate 若選錯，這個期望差可以為負。若效用尚未含額外成本，淨效用還必須扣除：

$$
\Delta_{\rm router,net}
=
\Delta_{\rm router}
-
\mathbb E[C_{\rm extra}(x)].
\tag{18}
$$

生成兩邊或執行評審後才 fallback，先前成本仍已發生。需評估完整 router、全部案例及總成本，不能只報 gate 選中 Hypogen 的子集。式 (17)–(18) 是混合策略的直接效用分解，不是開放式語義品質的 no-regret 保證。

## 9. 不作主要 reward 的量

候選數、推理鏈長度、文字差異、LLM 自信及圖的譜半徑可以作診斷，但沒有在本專案建立與研究品質的單調關係。只最大化候選數會鼓勵重複，最大化語義距離可能鼓勵離題；只最小化依賴風險則可能靠不提出任何重要主張取得低值。

所有代理量都需要以未見資料、獨立評估及可觀測結果檢查是否對齊目標。[R3](references.md#r3-reward-model-overoptimization) 說明 proxy overoptimization 的實證風險；[R4](references.md#r4-llm-as-a-judge) 說明 LLM 評審的限制。兩篇文獻都不證明本選擇器有效，也不替本專案的門檻或權重背書。
