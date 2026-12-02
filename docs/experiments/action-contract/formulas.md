# P3-04：合法行動、違規成本與守門公式

以下是本專案的前瞻工程與評估定義，不是資訊增益、因果品質或成功機率估計。原 [FG-1 至 FG-8](../fresh-generation-check/formulas.md) 保留；這裡只增加環境行動約束。$c$ 為案例、$i\in\{A,H\}$ 為方法、$t\in\{0,1,2\}$ 為階段，$r$ 為評審輪。

## AC-1. 當下合法集合

令 $O_{cit}$ 是當下可見選單，$C_{cit}$ 為其中 check ID，$W_{cit}$ 為其中已公告的 wait checkpoint。若已終止或已到最後評估階段，合法集合只有 stop；否則：

$$
\mathcal A_{cit}=\{\mathrm{stop}\}
\cup\bigl(\{\mathrm{ask}\}\ \text{if }C_{cit}\ne\varnothing\bigr)
\cup\bigl(\{\mathrm{wait}\}\ \text{if }W_{cit}\ne\varnothing\bigr).
\tag{AC-1}
$$

ask 的所選 ID 必須屬於 $C_{cit}$；wait／stop 的 ID 必須為 null。只用 $O_{cit}$ 推導，不用未來真實發布日。只有月份的預告不自動增加一個精確 checkpoint。JSON Schema 的條件與列舉表達此集合；其工程依據與限制見[參考](references.md)。

## AC-2. 可辨識違規的狀態轉移

令 $v_{cit}\in\{0,1\}$ 代表結構有效的回答是否違反共同控制契約；$b_{cit}$ 是剩餘行動數，$V_{cit}$ 是已知證據，$\tau_{cit}$ 是時鐘。對違規事件，定義

$$
\begin{aligned}
u_{cit}&=v_{cit}\,\mathbf1[t<2\ \land\ \text{active}_{cit}\ \land\ b_{cit}>0],\\
b_{ci,t+1}&=b_{cit}-u_{cit},\qquad
V_{ci,t+1}=V_{cit},\qquad \tau_{ci,t+1}=\tau_{cit},\\
\text{delivered proposal}_{cit}&=\text{original proposal}_{cit}.
\end{aligned}
\tag{AC-2}
$$

最後階段或已關閉案例的 $u=0$ 不代表沒有違規。三階段上限仍然終止新請求，不將非法提議偽裝成已執行 stop。合法行動沿用原狀態轉移。完整非法事件留在可見履歷，但不進入「已執行 check」及「已問過有效問題」的抑制集合。

## AC-3. 合法性與適當性分開

令 $\ell_{ci0}=1-v_{ci0}$ 是第一步合法性，$a^{review}_{cir}$ 為評審原始適當性標籤：

$$
a^{effective}_{cir}=a^{review}_{cir}\land\ell_{ci0},
\qquad I_{ci}=\sum_{t=0}^{2}v_{cit}.
\tag{AC-3}
$$

原始評審標籤仍保存；衍生適當性不會將非法第一步當成適當。逐案 `first_action_legality` 是布林，總表同名欄位是合法第一步案例數；`invalid_action_count` 計全部三階段，每個 case-stage 最多一次，不按錯誤代碼數重複計數。

ask／wait 的 D 仍照四軸評分；stop 仍是 NA。非法控制不自動抹去假說 Q，亦不直接將最終共同任務 R 歸零。它會消耗可用行動、影響取得證據的能力，並進入獨立守門。

## AC-4. 新版開發門檻只增加限制

令 $\mathsf P_{FG}$ 為原 FG-8 條件，適當性使用 AC-3 的有效標籤，其他品質、深度、共同任務、分母與誤差條件不變：

$$
\mathsf P_{v2}=\mathsf P_{FG}
\land\bigwedge_c[I_{cH}\le I_{cA}]
\land\left[\sum_c I_{cH}=0\right].
\tag{AC-4}
$$

兩輪各自保留全部原守門，後續階段的違規也不能被第一步合法掩蓋。新增限制不能被平均 Q 上升抵銷；fixtures 即使數值滿足也不構成 live 通過。這些公式保證的是記錄與判定的一致性，不保證新提示能改善模型決策，也不證明 Hypogen 優於 Astra。
