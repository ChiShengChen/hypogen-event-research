# P2b 公式、目標處理量與事前守門

本頁增補 [P1 的 18 式](../objective-selector/formulas.md)與 [P2 的 7 式](../observation-contract/formulas.md)。以下六式是本專案的工程與評測定義，沒有文獻最優性或改善保證。來源、適用範圍與未實作項目見 [references.md](references.md)。

## P2b-1. 固定且可追溯的目標片段

對案例 $c$，令 $q_c$ 是完整原題，$s_{cj}$ 是目標 $j$ 的原題逐字片段，$m_c$ 是目標數：

$$
\mathcal G_c=\{(j,s_{cj})\}_{j=1}^{m_c},\qquad
2\le m_c\le6,\qquad s_{cj}\text{ 是 }q_c\text{ 的非空子字串}.
\tag{P2b-1}
$$

ID 與片段各自唯一，每段最多 1000 字元。完整題目、target、horizon 與 $\mathcal G_c$ 在修訂前封存，plain_revision、goal_revision 及評審共用。SHA-256 綁定相同內容，只保證可追溯，不能證明人工拆解完整或沒有偏差；完整原題仍參與 goal_alignment 判定。

## P2b-2. 處理自述的文字追溯與有界性

令 $\mathcal A$ 為 P2 八個可編輯欄位，$h'$ 為修訂 card，$x$ 為附件引述片段。每個引述必須滿足：

$$
(f,x)\in\operatorname{quotes}_{j}\ \Longrightarrow\
f\in\mathcal A\ \land\ x\ne\varnothing\ \land\ x\text{ 是 }h'_f\text{ 的子字串},
\qquad |\operatorname{quotes}_{j}|\le4.
\tag{P2b-2}
$$

after 為 addressed 或 partial 時，至少有一個引述；其他狀態仍需說明缺口與下一步。P2-1 的不可編輯欄位／來源約束與 P2-2 的共同 card 預算原樣沿用：$L(h')\le\min(4000,\max(800,\lceil1.75L(h)\rceil))$。外層回覆上限 18000、goal_check 上限 6000，均計 canonical JSON 的 Unicode 字元。精確引述與合法狀態不是語義充分性證明；作者自述不進入下式的外部評分。

## P2b-3. 目標處理程度的代理分數

令 $g_{civrj}\in\{0,1,2\}$ 是評審輪次 $r$ 對案例 $c$、父候選 $i$、版本 $v$、目標 $j$ 的處理程度評分：

$$
G_{civr}=\frac{1}{m_c}\sum_{j=1}^{m_c}g_{civrj}\in[0,2].
\tag{P2b-3}
$$

0 表示缺失或離題，1 表示相關但仍缺少重要連結／口徑／可用路徑，2 表示正確處理此卡的有限貢獻及剩餘缺口。2 不要求整題已獲確定答案，也不把泛稱未知、照抄題目或不具體的查核清單當滿分。$G$ 是描述量尺平均，不是目標為真的機率、已解決比例或真實研究效用。每案先除以自己的 $m_c$，避免目標片段較多的案例自然取得較大權重。

## P2b-4. 案例等權的配對差分

令 $X\in\{G,U,F,\text{goal_alignment},F+U,Q\}$，$n_c$ 為案例固定父候選數，$a,b$ 為同臂的兩個版本。對完整共同案例集合 $\mathcal C_{ab}$：

$$
\Delta_X(a,b)=\frac{1}{|\mathcal C_{ab}|}
\sum_{c\in\mathcal C_{ab}}\frac{1}{2}\sum_{r=1}^{2}
\frac{1}{n_c}\sum_{i=1}^{n_c}(X_{ciar}-X_{cibr}).
\tag{P2b-4}
$$

主比較 $a=$ Hypogen goal_revision、$b=$ Hypogen plain_revision。兩輪分開保留，並報每案差分及勝／平／負。跨生成臂沒有相同父候選配對，需先在各臂案例內平均，再對共同案例等權；不得套用同一 $i$ 假設。Astra 空的兩案維持 NA，不能填零。原稿也重新評分，不從 P2 舊分數相減。

## P2b-5. 共同主要指標及錯誤守門

令 $D$ 表示全部預定修訂及評分已有效交付；$N_r^{\mathrm{any}}$ 為同父比較中，goal 版有重大錯誤而 plain 版無重大錯誤的候選數；$N_r^{\mathrm{cat}}$ 為所有父候選新增錯誤類別的數量。診斷先導的事前判準為：

$$
\begin{aligned}
\operatorname{promising}={}&D\land(\Delta_G>0)\land(\Delta_U>0)\\
&\land(\Delta_F\ge0)\land(\Delta_{\mathrm{goal\_alignment}}\ge0)\\
&\land\bigwedge_{r=1}^{2}\left(N_r^{\mathrm{any}}=0\land N_r^{\mathrm{cat}}=0\right).
\end{aligned}
\tag{P2b-5}
$$

所有分數差均指主比較。分數守門用案例／輪次平均；新增錯誤逐父、逐輪檢查，不能以別處少掉的錯誤抵換。$N_r^{\mathrm{cat}}=\sum_i|\mathcal F_{i,\mathrm{goal},r}\setminus\mathcal F_{i,\mathrm{plain},r}|$，其中 $\mathcal F$ 是旗標集合；計算跨案例全部 Hypogen 父候選。評審旗標不同仍只是評審觀察，不是確證哪次編輯造成錯誤。

實作以 $10^{-9}$ 為浮點容差：嚴格正向須大於容差，非負容許負容差內的捨入。這不是統計不劣界值。此式不代表每案／每輪均進步，必須另報退步；也不是顯著性、泛化、優於 Astra 或部署驗收。未通過要列失敗條件，不改主指標；$Q$ 增加不能補償 $G$ 或 $U$ 未增加。

## P2b-6. 交付完整與未知成本

對預定父集合 $\mathcal P$、修訂方法 $v$、評估輪次 $r$，分開記錄：

$$
d_v=\frac{\#\{i\in\mathcal P:\text{有效修訂 }(i,v)\}}{|\mathcal P|},\qquad
e_r=\frac{\#\{(i,v):\text{有效評估 }(i,v,r)\}}{3|\mathcal P|}.
\tag{P2b-6}
$$

本輪 $|\mathcal P|=12$，每方法 12 份修訂、每輪 36 份評估；$D$ 要求兩個 $d_v$ 與兩個 $e_r$ 均為 1 且 ID／封存匹配。原本空的臂仍屬案例覆蓋，但沒有虛構待修訂父候選。缺失不是零分，不能改分母或以原稿補成完成。

card 與 goal_check 字元分開報告。未知 provider tokens、費用、呼叫數與延遲記 null，不以字元數或 worker 數代替；因此 P2-7 的同預算比較仍未執行。EIG、VOI、Brier 校準及真實觀測更新仍是後續研究，不能由本輪目標填寫率或評審分數推得。
