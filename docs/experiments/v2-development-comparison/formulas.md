# P3-05 主要量與門檻

本輪不新增或改寫品質目標函數，使用已合併的 [FG-1 至 FG-8](../fresh-generation-check/formulas.md)及 [AC-1 至 AC-4](../action-contract/formulas.md)。以下整理本六案的固定分母，方便直接對照實跑報告。

令方法 $i\in\{H,A\}$、案例 $c$、評審輪 $r\in\{1,2\}$。$C_Q$ 是事前固定的六個必需品質案例，$C_D$ 是四個必需深度案例，$C$ 是全部六案。

## 品質與深度

每個初始發布候選 $h$ 的六軸品質為 $q_{hcir}=E+M+A+P+F+U\in[0,12]$，每案先對全部發布候選平均為 $Q_{cir}$。後來被撤回、錯誤或低品質的候選仍在這個分母；沒有發布候選時為 NA。

$$
\Delta Q_r=\frac{1}{6}\sum_{c\in C_Q}(Q_{cHr}-Q_{cAr}),\qquad
\Delta D_r=\frac{1}{4}\sum_{c\in C_D}(D_{cHr}-D_{cAr}).
$$

$D$ 是 focus、discrimination、verification、update 四軸之和，範圍 $[0,8]$。固定必需集合有任何缺值時，對應主要差值為 NA，不能改成有效完整案例平均。非必需案例的觀察值只作描述；仍保留於其他守門。

## 共同任務完成

令 $Z_{cir}=1$ 表示該案例全部事前固定共同目標在最終階段均符合已取得證據／參照狀態與評審語義範圍要求，且沒有該任務的錯誤排除或重大旗標；否則為零。

$$
R_{ir}=\frac{1}{6}\sum_{c\in C}Z_{cir},\qquad
\Delta R_r=R_{Hr}-R_{Ar}.
$$

16 個目標是六案內的固定任務，不能將目標或自產候選當成新的獨立樣本。字串／reference 命中本身不是語義真值證明，仍保留機械與評審後的完成結果。

## 違規與共同開發門檻

令 $v_{cit}$ 為三階段中該案是否有 `invalid_action`，$I_{ci}=\sum_{t=0}^{2}v_{cit}$。評審原始第一步適當性保留，有效適當性為 $a^{effective}_{cir}=a^{review}_{cir}\land(1-v_{ci0})$。活動階段違規扣一次原機會，不取得證據或推進時間；最後／已停止階段成本零但仍計違規。

每輪各自須同時符合：

$$
\Delta Q_r\ge0.5,\quad\Delta D_r\ge0.5,\quad\Delta R_r>0,
\quad\bigwedge_c[I_{cH}\le I_{cA}],\quad\sum_c I_{cH}=0,
$$

以及 FG-8 的全部交付、固定值完整性、逐案 E／F／U、目標、有效機制、任務覆蓋、適當行動、重大旗標與各錯誤成分不退步守門。實作浮點比較沿用 `1e-9` 容差；不能只檢查平均差或挑一輪通過。

這是六案開發判定，不是正式顯著性檢定或全面優越性證明。正式確認要求與跨次誤差配置仍見[自主驗收規約](../autonomous-iteration/acceptance.md)，本輪沒有正式確認啟動。
