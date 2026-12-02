# P2 公式、機械約束與可觀測量

本頁是 [P1 全部 18 式](../objective-selector/formulas.md)的增補，不取代原式。P2 新增的是有界修訂與評測的工程定義；文獻背景與不支持的推論見 [references.md](references.md)。EIG、VOI、Brier 到期評分及全流程同時不劣驗收在本輪仍未實作。

## P2-1. 固定父候選與可編輯投影

令 $h$ 為父 card，$h'$ 為修訂 card，$\mathcal A$ 是預先固定的八個可編輯文字欄位，$\pi$ 是取欄位投影。機械約束為：

$$
\pi_{\overline{\mathcal A}}(h')
=\pi_{\overline{\mathcal A}}(h),
\qquad
\operatorname{cites}(h')\subseteq\operatorname{cites}(h).
\tag{P2-1}
$$

實作不允許 patch 改動原 card 的引文欄位；上式的子集限制亦用於契約／理由新增的來源對應。父 ID、target、horizon 及來源 metadata 保留。原研究目標與研究題目以 request 固定；修訂歷史另有新識別碼，不覆寫原稿。

請求、原稿與結果以 canonical JSON 的 SHA-256 雜湊連結。驗證雜湊能檢查內容是否與封存相同，不能證明其語義正確。文字仍可能暗中擴張範圍，因此式 P2-1 不能取代獨立語義驗收。

## P2-2. 共同比較的篇幅預算

令 $L(h)$ 是八個共同 card 文字欄位的 Unicode 字元數之和，則：

$$
B(h)=\min\left(4000,\max\left(800,\left\lceil1.75L(h)\right\rceil\right)\right),
\qquad L(h')\le B(h).
\tag{P2-2}
$$

plain_revision 與 contract_revision 使用同一父候選的 $B(h)$。另有單欄 1600、契約 canonical JSON 6000、理由 600、完整 response canonical JSON 12000 字元上限；原稿八欄最多 4000。JSON 使用 UTF-8 字元內容、排序鍵、無額外空白；計數是 Python 字元長度，不是 bytes 或 tokens。

主評分只看共同 card，不展示契約。另報 $L(h')-L(h)$，因為相同上限不代表兩方法實際篇幅相同。數值 1.75、800 與各上限是本次工程預算，沒有文獻最優性或等成本保證。

## P2-3. 未決不轉成反證

以 $o\in\{\text{support},\text{weaken},\text{unknown}\}$ 表示契約所列可能觀測類別，$\tau(o)$ 為其預定更新行動：

$$
\begin{aligned}
\tau(\text{support})&\in\{\text{retain},\text{narrow}\},\\
\tau(\text{weaken})&\in\{\text{narrow},\text{withdraw}\},\\
\tau(\text{unknown})&=\text{wait}.
\end{aligned}
\tag{P2-3}
$$

三個分支必須指向同一 observation ID，分別描述該觀測的主體、指標、口徑與期間下的可能結果及影響。這是本輪結構約束；判定某結果是否真能削弱主張仍需語義評審。

這些是尚未執行的觀測契約，不是已取得支持／反證，也沒有據此更新真實機率。unknown 保留未決不意味著永遠不能停止研究；其他成本或可行性停止決策須另行建模，不能冒充假說已遭否證。

## P2-4. 可否證性與研究可用性代理量

對每個父候選 $i$、版本 $v$ 與評審輪次 $r$：

$$
V_{ivr}=F_{ivr}+U_{ivr}\in\{0,1,2,3,4\},
\qquad
Q_{ivr}=E_{ivr}+M_{ivr}+A_{ivr}+P_{ivr}+F_{ivr}+U_{ivr}\in\{0,\ldots,12\}.
\tag{P2-4}
$$

F、U 各自是主指標，$V$ 是便於閱讀的合計；$Q$ 為次指標。這些 0–2 描述量尺的加總是預先定義代理量，不是成功率、機率或真實研究價值的比例尺度。不能將 $\Delta V/V_0$ 宣傳為真實品質百分比，亦不能以總分上升掩蓋 F 或 U 下降。

## P2-5. 案例等權的配對修訂效果

設案例 $c$ 的固定父候選數為 $n_c$，兩輪評審為 $r=1,2$。對兩個版本 $a,b$ 的完整配對案例集合 $\mathcal C_{ab}$：

$$
\Delta_V(a,b)
=\frac{1}{|\mathcal C_{ab}|}
\sum_{c\in\mathcal C_{ab}}
\frac{1}{2}\sum_{r=1}^2
\frac{1}{n_c}\sum_{i\in c}
\left(V_{iar}-V_{ibr}\right).
\tag{P2-5}
$$

主對照為 Hypogen contract_revision 對 Hypogen plain_revision。原稿對照使用本輪重評；所有次比較見 [protocol.json](protocol.json)。同樣的配對聚合分別用於 F、U、Q 及目標對齊。跨生成臂的 card 不是相同父候選，僅能先在各臂案例內平均，再比較共同案例，不可將其稱為逐父候選配對。

缺失或非法修訂／評分須明確失敗，不能填零或偷偷用原稿補上。正式完成摘要需完整預定輸入；若階段未完成，只能標示缺失與條件性可算範圍，明列配對父候選／案例及完整交付分母。原來空的 Astra 兩案保持 NA，不能以零加入品質平均。兩輪評審不是增加兩倍事件樣本數，四個挑選過的診斷案例不能支持廣泛泛化或正式統計優越主張。

## P2-6. 交付與錯誤守門量

對預定需要修訂的父候選集合 $\mathcal P$：

$$
\operatorname{delivery}(v)
=\frac{\sum_{i\in\mathcal P}\mathbf1[\text{有效修訂 }i,v\text{ 已交付}]}{|\mathcal P|},
\qquad
\operatorname{error}_{vr}(c)
=\frac{\sum_{i\in c}\mathbf1[\text{至少一個重大錯誤旗標}]}{n_c}.
\tag{P2-6}
$$

錯誤率只對有有效評分的版本計算；失敗交付另列，不能因缺評而得到零錯誤。候選可同時有多旗標，先以「至少一個」計候選錯誤數，再報類別明細。將旗標在原稿與修訂之間的出現／消失作描述性對照，不等於已做新增事實的獨立因果歸因審核。

支持範圍 boundary／premise／transmission／outcome 分開計數，不相加成機制總數；unresolved 是缺少支持的狀態。即使 F/U 或目標對齊滿分，boundary 仍不能被改稱已發現的結果機制。

## P2-7. 成本條件與本輪可作的主張

若未來取得相容的完整成本 $C$，才可在事先指定預算 $B$ 下比較：

$$
\Delta_V(a,b)\quad\text{subject to}\quad C(a)\le B,\;C(b)\le B.
\tag{P2-7}
$$

成本需包含修訂、契約生成、驗證／重試及部署時必要的額外推論；方法研究用的評審成本亦須另列。字元上限與 worker 數不是 provider tokens、金額或延遲。不可觀測時記 null，本輪不報等成本優越或數值 VOI。式 P2-7 是後續比較的條件，不是本輪已通過的驗收。
