# P3-08：生成邊界與工程不變量

本輪不新增品質目標函數、分數權重或勝出例外。[P3-07 主要量與門檻](../sealed-handoff-comparison/formulas.md)、[FG-1 至 FG-8](../fresh-generation-check/formulas.md)及 [AC-1 至 AC-4](../action-contract/formulas.md)保持原定義。下列式子說明介入意圖與可測的程式邊界。

## IA-1：結果寫入條件的退化情形

令 $Y$ 是待預測結果，$C_0$ 是其他條件。若前件把 $Y$ 本身當作已成立條件，則

$$
(C_0\land Y)\Rightarrow Y\equiv\top.
$$

這個邏輯式不因得到更多支持而變成新的預測。政策要求將前提的觀察與結果的觀察分清楚；只有會計分解、必要前提或邊界的內容可以保留，但須在現有文字說明其範圍與缺少的預測連結。

這是設計上的語義要求，**沒有被實作為自然語言的自動 entailment 或 SAT 檢查器**。字詞不同不保證前提獨立，共用字詞也不代表循環；不得把字串比較當成語義真值。政策是否改善 A／F／U，只能由另行固定的品質比較評估。

## IA-2：單一文字介入

令 $I^0_{i,t}$ 是原 instruction，$P$ 是凍結的完整附加文字，$i$ 為方法、$t$ 為階段：

$$
I^1_{i,t}=\begin{cases}
I^0_{H,0}\Vert P,&i=H,\ t=0,\\
I^0_{i,t},&\text{其他情況}.
\end{cases}
$$

$\Vert$ 表示字串直接串接，既有內容不重排。對相同資料與相同歷史 $x$，直接 Astra 的整份請求（含 request hash）須符合

$$
\operatorname{bytes}(Request^1_{A,t}(x))=
\operatorname{bytes}(Request^0_{A,t}(x)).
$$

Hypogen stage 0 只有 instruction 與其衍生 request hash 改變；schema、context、bounds 保持相等。後續 Hypogen 內容可因實際前階段答案不同而改變，不能把這條工程不變量解讀為兩種政策的所有後續實際回答必須相同。

## IA-3：政策與版本綁定

令封存政策為 $p_\star\in\{original,independent\_antecedents\_v1\}$，$v_\star\in\{1,2\}$ 為 action-contract 版本。可選政策須滿足

$$
p_\star=independent\_antecedents\_v1\Rightarrow v_\star=2.
$$

每個需要政策 metadata 的非工作者 artifact $a$ 必須與 trial 一致：

$$
Policy(a)=p_\star,
\qquad Hash(a\setminus seal)=seal(a)
$$

後式只適用於本來具有 seal 欄位的 artifact；其他檔案依既有內容 hash 與依賴綁定。相容讀取器將舊版省略欄位視為 original，明示 null、布林或未知字串均拒絕。只有單檔重新計算 hash 不能授權切換政策；原生重建與跨檔一致性也必須成立。沒有宣稱 hash 能防止有權改寫所有信任根的人重新建立整個試驗。

## IA-4：品質驗收與工程結果分開

後續品質比較仍須兩個評審輪各自達到

$$
\Delta Q_r\ge0.5\quad(0\!\text{–}\!12),\qquad
\Delta D_r\ge0.5\quad(0\!\text{–}\!8),\qquad
\Delta R_r>0,
$$

並滿足全部原有逐案守門與完整性條件。工程測試數不是 Q、D 或 R 的樣本；本輪三者效果均為 null。P3-07 兩臂 $R=1$ 的觀察仍保留為嚴格改善失敗，不能因本輪新政策而改寫。連續完整未改善計數保持四，正式確認啟動仍為零。
