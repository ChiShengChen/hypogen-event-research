# P3 兩步查證與更新的六個工程公式

這六式定義本輪有界環境、來源收據、完成指標與開發守門，並非改善保證。既有 [P1 十八式](../objective-selector/formulas.md)、[P2 七式](../observation-contract/formulas.md)、[P2b 六式](../goal-completeness/formulas.md)與[正式自主驗收](../autonomous-iteration/acceptance.md)各自保留原範圍，不重算或改寫舊結果。文獻及支持邊界見 [references.md](references.md)。

## P3-1. 有界可見證據與行動

令 $V_{ci,t}$ 為案例 $c$、方法 $i$ 在階段 $t$ 可見的證據 ID，$a_{ci,t}$ 是 check／wait／stop，$E^{\mathrm{new}}$ 只來自執行器實際回傳：

$$
V_{ci,t+1}=V_{ci,t}\cup E^{\mathrm{new}}_{ci,t},\qquad
\sum_{t=0}^{1}\mathbf1[a_{ci,t}\in\{\mathrm{check},\mathrm{wait}\}]\le2.
\tag{P3-1}
$$

wait 推進模擬截止時點但 $E^{\mathrm{new}}=\varnothing$；stop 及不可得／重複收據也不提供新資料。階段 2 只整理最終判斷。模型可見的是自己取得的 $V$，不是全部參照證據。歷史 available_at 是明示的 publication proxy，不等於當時真正的取得時間。

## P3-2. 收據與請求完整性

對證據文字 $x_e$ 與其收據 $r_e$，以及不含自身 hash 欄位的請求 $P$：

$$
h_e=\operatorname{SHA256}(\operatorname{UTF8}(x_e)),\qquad
h_P=\operatorname{SHA256}(\operatorname{UTF8}(\operatorname{canonicalJSON}(P))).
\tag{P3-2}
$$

核對 $r_e$ 的 URL、發布／實際取得日期、$h_e$ 與案例證據的一一對應；重播由封存方法及已接受前序回覆重建 $P$。canonical JSON 用穩定鍵順序及緊湊分隔，Unicode 字元上限同兩臂。hash 證明某段內容是否改動，不證明來源真實、摘錄完整、發布時間正確或推論有效。

## P3-3. 機械匹配與來源輔助語義完成

令 $K_{ci}\in\{0,1\}$ 是既有 E3 對該案**全部固定主張**的 final status／必要已取得 evidence ID 匹配。對評審輪 $r$ 與主張 $h$，$J^{\mathrm{decision}}_{cihr}$、$J^{\mathrm{scope}}_{cihr}$ 分別為判斷及來源範圍正確；$F_{cir}$ 是重大旗標集合。令 $X_{cir}=\max(X^{\mathrm{mechanical}}_{ci},X^{\mathrm{review}}_{cir})$ 為兩種錯誤排除計數的最大值：

$$
S_{cir}=K_{ci}\cdot
\prod_{h\in H_c}\left(J^{\mathrm{decision}}_{cihr}J^{\mathrm{scope}}_{cihr}\right)
\cdot\mathbf1[|F_{cir}|=0]\cdot\mathbf1[X_{cir}=0],\qquad
\widehat R_{ir}@2=\frac1N\sum_{c=1}^{N}S_{cir}.
\tag{P3-3}
$$

$K$ 只是機械條件；$S$ 與 $R$ 還含模型評審，應稱來源輔助的完成代理量。$X=0$ 要求兩個計數都為零，但最大值不是兩種來源逐主張聯集的精確錯誤數，兩個原始計數仍須保留。合理未決可以語義正確；若未取得本可取得的關鍵資料而未完成固定任務，$K=0$，不能用評審推測幫原稿補答案。不完整的執行不補成 $S=0$ 後假裝完整，先另報缺件並使共同門檻失敗。

## P3-4. 第一問深度與共同分母

令 $d^{(k)}_{cir}\in\{0,1,2\}$ 為 accepted 階段 0 問題的四軸分數，$\mathcal C_D$ 為兩臂都交付 ask／wait、且兩輪 depth 均有效的共同案例：

$$
D_{cir}=\sum_{k\in\{\mathrm{focus,discrimination,verification,update}\}}d^{(k)}_{cir},\qquad
\Delta D_r=\frac1{|\mathcal C_D|}\sum_{c\in\mathcal C_D}(D_{cHr}-D_{cAr}).
\tag{P3-4}
$$

stop 的 $D=\mathrm{NA}$，不當 ask／wait 仍正常評低分；不因 action 不適當而刪除分數。若 $\mathcal C_D$ 空，$\Delta D_r=\mathrm{NA}$，不能通過。所有分派案例的 ask／wait／stop、適當率及交付數另列。這是條件式描述，不能外推成所有案例的問題生成效果；四軸總分也不是真實資訊增益。

## P3-5. 逐案、逐輪的退步守門

沿用 P3-3 的兩個原始錯誤排除計數，令 $A_{cir}\in\{0,1\}$ 為第一步適當性。最大值 $X$ 用於合併呈現及零錯誤完成；退步檢查則對兩個計數分別進行。每輪定義：

$$
\begin{aligned}
G_r={}&\bigwedge_{c=1}^{N}\big[
X^{\mathrm{mechanical}}_{cH}\le X^{\mathrm{mechanical}}_{cA}\\
&\land\ X^{\mathrm{review}}_{cHr}\le X^{\mathrm{review}}_{cAr}
\ \land\ F_{cHr}\setminus F_{cAr}=\varnothing\\
&\land\ \neg(A_{cAr}=1\land A_{cHr}=0)\big].
\end{aligned}
\tag{P3-5}
$$

不以一案少掉的錯誤抵銷另一案新增錯誤，也不以一種來源計數較低抵銷另一種來源的增加。旗標相同只代表此輪評審觀察相同，不代表已證實不存在其他錯誤；兩輪所有分歧與個案退步都要保存。

## P3-6. 開發先導的共同判準

令 $C$ 表示六個生成批次、全部預定案例與兩份完整評審均有效交付。採事前固定的共同門檻：

$$
\operatorname{promising}=C\land(|\mathcal C_D|>0)\land
\bigwedge_{r=1}^{2}\left[
\widehat R_{Hr}@2>\widehat R_{Ar}@2\ \land\ \Delta D_r\ge0\ \land\ G_r
\right].
\tag{P3-6}
$$

兩輪必須各自通過，不將輪次平均後掩蓋其中一輪失敗。描述性分數的浮點容差為 $10^{-9}$，不是不劣界值或顯著性門檻。四至六案及同模型評審只能提供開發訊號，不能據此宣稱正式優於 Astra、校準、等成本、全面假說品質改善或 deployment readiness。

本輪未估計 EIG、VOI、Bayes risk 或 Brier loss，未生成新的假說品質 Q。六個生成工作階段加兩個評審工作階段是編排額度；未知的 provider 用量與費用為 null，不能代入上述公式當成零成本。
