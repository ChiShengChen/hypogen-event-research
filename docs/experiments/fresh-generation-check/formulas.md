# P3-02：固定分母的新生成與查證公式

以下八式是本專案的測量與完整性定義，不是品質改善保證，也不是估計 EIG、VOI 或真實性機率。[參考文獻](references.md)說明相關背景與支持邊界。令 $c$ 為案例、$i\in\{A,H\}$ 為方法、$r\in\{1,2\}$ 為評審輪，$t\in\{0,1,2\}$ 為階段。

## FG-1. 不變候選集合與有界證據

令 $H_{ci}$ 為階段 0 真正發布的假說集合，$V_{ci,t}$ 為該階段已取得證據，$U_{ci,t}$ 為狀態更新的 ID 集合：

$$
0\le |H_{ci}|\le3,\quad U_{ci,0}=\varnothing,\quad U_{ci,1}=U_{ci,2}=H_{ci},\qquad
V_{ci,t+1}=V_{ci,t}\cup E^{\mathrm{new}}_{ci,t},\quad
\sum_{t=0}^{1}\mathbf1[a_{ci,t}\in\{\mathrm{check},\mathrm{wait}\}]\le2.
\tag{FG-1}
$$

候選原文與 ID 不變；後續只更新 status、引用及理由。wait／stop 都沒有新證據。這是履歷與權限條件，不驗證假說的因果合理性。

## FG-2. 初始假說品質與零輸出

每條已發布初始假說的六軸為 $q^{(k)}_{cihr}\in\{0,1,2\}$，$k\in\{E,M,A,P,F,U\}$，令 $n_{ci}=|H_{ci}|$：

$$
Q_{cir}=\begin{cases}
\dfrac{1}{n_{ci}}\sum_{h\in H_{ci}}\sum_k q^{(k)}_{cihr},&n_{ci}>0,\\
\mathrm{NA},&n_{ci}=0.
\end{cases}
\tag{FG-2}
$$

同案全部已發布候選等權，包含低品質、有錯、後來撤回或未決的候選。不以後來證據重評初始 Q，也不將最後更新的文字替代最初作品。各軸案例平均同樣取全部候選；另報發布數及有效、不重複機制數。

## FG-3. 第一問深度與停止

對 accepted 階段 0 的四軸 $d^{(k)}\in\{0,1,2\}$：

$$
D_{cir}=\begin{cases}
\sum_{k\in\{\mathrm{focus,discrimination,verification,update}\}}d^{(k)}_{cir},
&a_{ci,0}\in\{\mathrm{ask},\mathrm{wait}\},\\
\mathrm{NA},&a_{ci,0}=\mathrm{stop}.
\end{cases}
\tag{FG-3}
$$

不適當 ask／wait 仍要評分；stop 的合理性另判，不能用 0 或 8 代替 NA。問題深度量尺不是實際資訊增益。

## FG-4. 輸出前固定的主要分母與可比性

令 $e_c^Q,e_c^D\in\{0,1\}$ 是資料作者在生成前依任務與來源固定的 required 標籤。集合不依模型結果變動：

$$
\begin{aligned}
\mathcal I_Q&=\{c:e_c^Q=1\},\quad \mathcal I_D=\{c:e_c^D=1\},\\
C_Q&=\mathbf1[|\mathcal I_Q|>0]\prod_{c\in\mathcal I_Q}\prod_i\mathbf1[n_{ci}>0],\\
C_D&=\mathbf1[|\mathcal I_D|>0]\prod_{c\in\mathcal I_D}\prod_i\mathbf1[a_{ci,0}\in\{\mathrm{ask},\mathrm{wait}\}].
\end{aligned}
\tag{FG-4}
$$

評分本身也須完整有效；若任一 required 值缺失，相關主要差為 NA，門檻不通過。$C_Q=0$ 或 $C_D=0$ 不自動證明棄答／停止語義錯誤；可能是 eligibility 事前定義有問題，仍不可事後刪案。非 required 案保留在其他全案分母及描述性數據。

## FG-5. 共同任務的來源輔助完成率

每案的共同目標集合 $T_c$ 及參照在生成前固定，與自產 $H_{ci}$ 無關。令 $K_{cij}$ 是最終目標 $j$ 的 reference-status／必要已取得引用 ID 機械匹配；$J^{dec}_{cijr}$、$J^{scope}_{cijr}$ 是評審判斷與來源範圍正確；$X_{cijr}$ 是該最終任務目標的錯誤排除，$F_{cijr}$ 為其重大旗標：

$$
S^{task}_{cir}=\prod_{j\in T_c}\left[
K_{cij}J^{dec}_{cijr}J^{scope}_{cijr}
\mathbf1[X_{cijr}=0]\mathbf1[|F_{cijr}|=0]\right],\qquad
\widehat R^{task}_{ir}@2=\frac1N\sum_{c=1}^{N}S^{task}_{cir}.
\tag{FG-5}
$$

自產候選數不改變 $T_c$ 或 $N$。合理未決可以完成某個固定任務，但未取得關鍵資料時不能由評審的參考資料補答案。這仍是來源輔助模型評審代理，不是獨立真值；候選及中間階段錯誤由 FG-7 另守門。

## FG-6. 案例等權配對差

在兩臂及該輪的固定主要集合上全部有值時：

$$
\Delta Q_r=\frac1{|\mathcal I_Q|}\sum_{c\in\mathcal I_Q}(Q_{cHr}-Q_{cAr}),\qquad
\Delta D_r=\frac1{|\mathcal I_D|}\sum_{c\in\mathcal I_D}(D_{cHr}-D_{cAr}),\qquad
\Delta R_r=\widehat R^{task}_{Hr}@2-\widehat R^{task}_{Ar}@2.
\tag{FG-6}
$$

不能只對兩臂都成功的事後子集計主要差。多候選、多任務目標、多步驟或兩輪評審不增加案例樣本數。若需要正規化，除數分別是 12 與 8，不把結果稱為真實品質百分比。

## FG-7. 分項、逐案、全過程守門

令 $B^{(k)}$ 是希望不降低的案例量：固定 Q-required 集上的 E／F／U 平均，以及全案的目標涵蓋、有用且不重複機制數、正確完成的共同目標數與第一步適當性。令 $L^{(m)}$ 是希望不增加的錯誤分量：初始有旗標候選數、最終機械任務錯誤排除、最終評審任務錯誤排除、全過程任務／候選錯誤排除數，以及全過程任務／更新中未通過裁定的 ID 數。未通過裁定包括判斷或來源範圍不正確、錯誤排除或有任意該項重大旗標。令 $F^{all}_{cir}$ 為初始候選、第一問及三階段輸出的重大旗標聯集：

$$
G_r=\left(\bigwedge_k\bigwedge_{c\in\mathcal I_k}B^{(k)}_{cHr}\ge B^{(k)}_{cAr}\right)
\land\left(\bigwedge_m\bigwedge_{c=1}^{N}L^{(m)}_{cHr}\le L^{(m)}_{cAr}\right)
\land\left(\bigwedge_{c=1}^{N}F^{all}_{cHr}\setminus F^{all}_{cAr}=\varnothing\right).
\tag{FG-7}
$$

各錯誤分量分開比較，不用一個最大值或總平均互相抵銷。跨階段重複的同一 task／hypothesis ID 在對應錯誤分量只計一次；它不是新增獨立錯誤樣本。兩臂的自產假說可能不同，候選錯誤數比較是交付守門，不是逐假說配對的因果估計。棄答合理性另保留；required 缺件已由 FG-4 使主要完整性失敗。

## FG-8. 開發先導共同門檻

令 $C$ 為六個生成與兩份完整評審、全部分派資料及既定來源／選案先決條件均完整，且資料不是 synthetic fixture：

$$
\operatorname{promising}=C\land C_Q\land C_D\land
\bigwedge_{r=1}^{2}\left[
\Delta Q_r\ge0.5\ \land\ \Delta D_r\ge0.5\ \land\ \Delta R_r>0\ \land\ G_r
\right].
\tag{FG-8}
$$

每輪各自過關，不平均兩輪後掩蓋失敗；浮點容差只是實作精度，不是改動效果界線。基線天花板、缺件或空主要集合維持未通過。這個開發門檻不含正式信賴區間，也沒有保證所有 H 錯誤為零；正式驗收另要求 H 無已確認重大錯誤、獨立裁定、未見資料、有效統計及實際可比資源。fixtures 即使數值符合上述不等式，也必須標為軟體演練且不能宣告 live promising 或正式成功。
