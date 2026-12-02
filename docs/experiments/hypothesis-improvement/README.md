# 財務傳導假說評測 E0–E8

E0 從已封存的 [V10 連動評測](../../linkage-depth/README.md) 和 [V11 排序評測](../../linkage-rank/README.md) 重建原始候選、規則保留、發布與既有模型評分。舊先導與保留集在本實驗一律屬開發資料。直接 Astra 的歷史輸出走不同發布規則，其產品驗證欄保留未知。同一份收據在後期回歸重用時，仍可回溯到第一次推論。

E1 從同一份經過驗證的候選池比較三種選擇法。S0 依原稿順位交替選取，每個營運起點、受影響公司、業務與指標組合保留一條。S1 依 V11 一般排序原則。S2 另外要求核對研究目標、標的財務終點、已知事實與必要條件。S1、S2 共用相同證據、候選文字、匿名 ID、輪換順序、回覆格式和執行條件。排序理由保存在原始紀錄。

## 評測公式與分母

### 財務傳導候選

令 $A_e$ 為正例 $e$ 經覆核認可的主要路徑，$S_{m,e}$ 為方法 $m$ 交付的最多三條候選。候選可用性 $V(h)$ 同時要求事實有引文、傳導可解釋、財務終點口徑正確和可公開查證，且無錯誤歸因或重大錯誤。

$$
H_{m,e}@3 = \mathbf{1}(\exists h\in S_{m,e}\colon V(h)=1\land h\in A_e).
$$

$$
\mathrm{SupportedPrincipalHit@3}(m)=\frac{\sum_{e\in E_+}H_{m,e}@3}{|E_+|}.
$$

分母 $E_+$ 包含所有事先分派的正例。生成或選擇失敗計為未命中。仍缺覆核的已交付案例列為待判。只比較兩組都完成的案例時，另標成配對分母。

| 指標 | 計分方式 |
| --- | --- |
| 原稿及放行後能否命中 | 分別檢查原始候選和機械放行的候選，是否含至少一條可用主要路徑。資料有缺件、且未見已確認的主要路徑時保留未知。 |
| 選擇遺漏率 | 在已完成選擇且放行池已確認有主要路徑的正例中，交付結果沒有選中的比例。尚待判定的選擇另列。 |
| E1 內容集合一致率 | 對兩組都完成的案例，比較其選入候選的共同欄位雜湊集合。集合相同計 1，最後除以配對案例數。 |
| `ValidDistinct@3` | 前三條可用候選的不同機制家族數。同一家族只算一次。 |
| `ValidPrecision@3` | 可用候選數除以實際選入候選數。選入零條時為 NA。 |
| 負例任務成功率 | 完成、指出真正缺件，且無錯誤歸因或重大錯誤的負例數，除以全數分派負例。E1 同案三組沿用第一份原稿的缺件說明，E2b 各組使用自己的說明。 |
| 錯誤歸因率、重大錯誤率 | 有該錯誤的案例數除以相應已完成案例數。錯誤歸因率以完成的負例為分母。重大錯誤率包含完成的正、負例。 |
| 完成率、用量與時間 | 以完成案例除以分派案例。呼叫帳本記錄生成、線上檢查、選擇、取證和重試的實際用量，另列延遲 P50／P95。未回傳的用量保留未知。 |

E1 最多 $12\times(3+2)=60$ 次生成及選擇呼叫。E2b 開發先導最多 $4\times(1+1)=8$ 次生成呼叫。人工盲評與子代理模擬盲評的分數和成本各自記錄。

### 自動提問與證據重播

[提問深度 QA](../../hypothesis-qa/README.md) 加總四個 0–2 分欄位。總分 $D=\text{聚焦}+\text{辨別力}+\text{查證性}+\text{判斷更新}$，上限 8 分。每輪同時保留判定理由及複評。

E3 的 `CorrectResolution@2` 逐案判定。兩次行動內，每條固定假說的狀態都符合參考裁定，且引用的證據當時可見並涵蓋需要的前提，該案計 1。證據不足時，保留未決可以符合裁定。合成腳本的分數用於驗證規則。模型策略比較使用另外的實跑結果。

## 圍棋筆記中的公式與反例

這些公式分別量測傳導圖的結構、假說對證據的反應、個別節點的重要性，以及下一次查證的價值。E1 使用固定順位去重與模型排序，E2b 使用同證據配對。E3 在兩步查證環境測試用 VOC 選行動。E4 把集合效用、擾動反應、Gram 矩陣和其正規化子矩陣的譜半徑接到候選排序重播。E7 用節點介入損失診斷引文遮蔽對交付集合的影響。有向財務傳導圖 $W$ 仍列在研究設計。

### 有向傳導圖與節點重要性

本文採用 $A_{ij}=1$ 表示有明確定義的直接傳導 $i\to j$，其餘為 0。有權重定義時可寫 $W_{ij}=A_{ij}w_{ij}$，並記錄權重代表的量、方向與尺度。$\rho(W)=\max_k|\lambda_k(W)|$ 是譜半徑。

**反例一。兩步傳導可以有零譜半徑。** 若只有 $A\to B\to C$，令 $M$ 為其鄰接矩陣，則

```text
    [ 0  1  0 ]        [ 0  0  1 ]
M = [ 0  0  1 ]   M² = [ 0  0  0 ]
    [ 0  0  0 ]        [ 0  0  0 ]
```

$$
M^3=0,\qquad \rho(M)=0.
$$

在二元鄰接圖上，$(M^2)_{AC}=1$ 保留了從 $A$ 到 $C$ 的兩步傳導。審查路徑深度時可以直接查步數與必要前提。

**反例二。新增獨立機制可以維持原來的譜半徑。** 若新的機制區塊 $B$ 和原圖沒有連邊，則

```text
        [ W_old  0 ]
W_new = [   0    B ]
```

$$
\rho(W_{\mathrm{new}})=\max(\rho(W_{\mathrm{old}}),\rho(B)).
$$

例如兩個區塊的譜半徑分別為 2 和 1，新圖仍為 2。候選新增的獨立涵蓋要另外評估。這個例子也是停止策略要保留實際證據增益的原因。

節點重要性以**對指定目標的介入損失**表示。設 $s$ 為基準狀態，$I_i$ 為預先定義的介入，$V_y$ 為目標 $y$ 的效用，數值愈大代表結果愈好。

$$
\mathrm{Criticality}(i;y)=V_y(s)-V_y\bigl(I_i(s)\bigr).
$$

例如在合成環境撤掉一項必要前提，再衡量對特定財務結論的影響。撤掉一份引文所量到的是判斷對資訊的依賴。真實世界的因果解讀需要相應的介入與識別依據。

### 證據擾動、Gram 矩陣與反應方向

設 $D$ 為固定證據包、$D^{(k)}$ 為第 $k$ 組擾動，$q_i$ 是同尺度下對第 $i$ 條固定假說的反應，$K$ 為擾動次數。

$$
R_{ki}=q_i(D^{(k)})-q_i(D),\qquad G=\frac{1}{K}R^\top R.
$$

$G$ 是未中心化的 Gram 矩陣。保留原始帶正負號的 $R$、每組擾動及證據編號。重複相同輸入可估計模型自身的波動。

**反例三。同一組特徵值可以對應同向和反向反應。** 對非零向量 $r$，令 $R_1=[r,r]$、$R_2=[r,-r]$，以及 $c=\|r\|_2^2/K$。則

```text
         [ 1  1 ]             [  1  −1 ]
G₁ = c · [ 1  1 ]    G₂ = c · [ −1   1 ]
```

$$
\mathrm{spec}(G_1)=\mathrm{spec}(G_2)=\lbrace 2c,0\rbrace.
$$

在 $R_1$ 裡，兩欄反應同向。在 $R_2$ 裡，兩欄反應反向。比較共同前提或反證時，需保留反應符號和對應的擾動，才能知道是哪個方向。

完整 E4 設計規劃用 12 組機制世界，在固定候選池重播六種變化。移除關鍵來源、移除無關來源、補上必要前提的原文、等義改寫或換序、複製同一假說，以及新增獨立機制。先比較來源家族重疊、共同必要假設與語義重複，再量測譜特徵是否能在新事件改善去重、選後品質或查證效率。估計矩陣與重複輸入的成本一併計入。

### 候選集合、查證價值與全局評測目標

固定池 $P$ 的候選集合效用如下。$\widehat u(h)$ 是由開發集標註校準的可用性及切題程度，$\widehat r_{ij}$ 衡量機制或查證問題的重複程度。$\lambda$ 控制重複懲罰。

$$
S^*=\arg\max_{S\subseteq P,\ |S|\le3}
[\sum_{h\in S}\widehat u(h)-\lambda\sum_{\lbrace i,j\rbrace\subseteq S}\widehat r_{ij}].
$$

初版對照 $\lambda=0$ 與一個事前固定的去重設定。共享來源的兩條路徑仍可各有不同的受影響對象或財務結果。E1 的 S0 目前以起點、受影響公司、受影響業務和指標組合進行確定性去重。

查證行動 $a$ 的淨價值用 `VOC` 表示。$E_a$ 是可能取得的證據，$V(D)$ 衡量目前的研究效用，$c(a)$ 以同尺度計入查證成本。

$$
\mathrm{VOC}(a)=\mathbb{E}[V(D\cup E_a)]-V(D)-c(a).
$$

E3 在固定兩次行動額度下，以可見資訊估計 VOC。Q2 依淨值選擇查證，淨值都不為正時停止。程式保存每步估值與回執，再判定正確結案、誤排除與有效查證。譜特徵停滯另有待驗證的停止策略。

全局目標是在約束內最大化正例命中。$\theta$ 表示候選生成與選擇方法，$\epsilon$、$B$、$q$ 分別是錯誤歸因容忍值、成本上限與完成率下限，應在新確認集開封前固定。

$$
\max_\theta\ \mathbb{E}[\mathrm{SupportedPrincipalHit@3}(\theta)]
\quad\text{subject to}\quad
\mathrm{AttributionError}(\theta)\le\epsilon,\quad C(\theta)\le B,\quad \mathrm{Completion}(\theta)\ge q.
$$

E1 先導預算為 $12\times(3+2)=60$ 次。原計畫另有三組每案呼叫 $1$、$3$、$3$ 次的確認先導估算，$24\times3\times(1+3+3)=504$ 次。這是規模估算，實際執行與評審成本依各批帳本計入。

## E4 公式排序重播

使用同一批 E1 模型原稿，公式直接決定每案選入的至多三條候選。所有方法以同一個封存池及同樣的 S0 確定性去重規則開始。E4 在讀取先前的模擬盲評和裁定前先保存選擇結果。每條候選的起始效用取 S0 順位的倒數 $1/i$，重複懲罰 $\lambda=0.35$。這是固定的開發先導設定。

令 $O_i$ 和 $T_i$ 為候選兩端的引用集合，$D'$ 為可見引文。每次遮掉一段可見證據，反應分數取兩端覆蓋率較小的一端。$R$ 和 $G$ 沿用前節定義，再將 $G$ 正規化得到反應相似度 $C$。對角項為零時，相應相似度記 0。

$$
q_i(D')=\min(\frac{|O_i\cap D'|}{|O_i|},\frac{|T_i\cap D'|}{|T_i|}),\qquad
C_{ij}=\frac{G_{ij}}{\sqrt{G_{ii}G_{jj}}}.
$$

| 組別 | 排序時的重複懲罰 |
| --- | --- |
| S0 | 使用固定順位取前三條。 |
| 重疊 | 每對候選取引文集合的 Jaccard 相似度與必要條件文字雙字元片段 Jaccard 相似度的較大值，再將同組內的各對相加。 |
| Gram | 將重疊懲罰和同組內正向 $C_{ij}$ 的合計取平均。 |
| 譜半徑 | 將重疊懲罰和 $n_S\max(0,\rho(C_S)-1)/2$ 取平均，$C_S$ 為選入候選的子矩陣，$n_S$ 為選入條數。 |

三種集合效用法遍歷候選池中所有至多三條的組合。此處的譜半徑描述候選對引文遮蔽的共同反應。相似度再高，仍可能對應不同公司、財務變數或傳導機制。

```bash
python -m benchmarks.hypothesis_improvement_e4 --e1-root output/hypothesis-improvement-e1-live
```

也可以使用解開的 E1 重播封存。先以 `python -m benchmarks.hypothesis_improvement --phase pool --out <E1目錄>` 重建候選池，再將同一目錄傳給 `--e1-root`。預設讀取已發布的 E1 匿名卡與模擬盲裁。輸出 `output/hypothesis-improvement-e4/`，含選擇、$R$／$G$、逐案評分和報告。新增模型呼叫為零。

[E4 逐案報告](e4-pilot/e4-report.md) · [候選選擇與反應矩陣](e4-pilot/selection.json) · [逐案評分](e4-pilot/e4-results.json)

| 方法 | 選入條數 | 正例命中／全部正例 | 負例成功／全部負例 |
| --- | ---: | ---: | ---: |
| S0 | 17 | 2／8 | 3／4 |
| 重疊 | 13 | 3／8 | 3／4 |
| Gram | 12 | 2／8 | 3／4 |
| 譜半徑 | 12 | 2／8 | 3／4 |

8 個案例的共用池完整，其餘的執行缺件留在分母。Gram 與譜半徑兩組相對重疊組只在 Digital Realty 改變選擇。該案的管理費路徑與 Blackstone 出資路徑共用合資公告的起點引文。加入管理費路徑讓重疊組的集合效用增加約 0.017，讓 Gram 組的集合效用下降約 0.042。後者因此少選了一條已獲模擬盲裁認可的主要路徑。這是既有開發集的排序診斷。假說原稿、推論深度和查證策略維持封存版本。

## E5 固定候選池確認先導

24 個事件包含 16 個正例與 8 個證據不足、口徑錯置或歸因誘餌例。每案有獨立發行人與事件家族，沿用 E1 的原文摘要、短摘錄和日末回放規則。每條來源都留實際取得時間、歷史可得日和段落雜湊，公告日末是保守的歷史回放截點。[案例、來源與參考判定](e5-confirmation/case-input.json)

交叉查核排除了舊 QA 的 Adobe／Figma、UPS 最大客戶貨量和服務探針的 IBM／HashiCorp，替換案在其原始分派開始前凍結。修訂封存保留最早的中斷收據，並以原試次代號沿用三份未受影響、請求雜湊完全相同的已完成原稿。

每案以相同的 V12 生成請求獨立執行三次，統一經過機械放行。S0 按原稿順位去重，S1 沿用 E1 一般排序請求，重疊組沿用 E4 的集合效用和 0.35 權重。三組最多交付三條，保留同一份第一輪缺件說明。共用原稿最多 72 次推論，S1 每個完整候選池再用一次，合計最多 96 次，固定同一模型、推理強度與逾時上限。候選、選擇與評分可分開重播。

命中率以全數分派正例為分母。負例同時檢查正確缺件、錯誤歸因和重大錯誤。盲評包涵蓋原始及放行候選，兩位研究員分別填寫理由並保留匿名代號。分歧交由第三位研究員裁定。報告逐案顯示原稿、放行和選後是否有主要路徑，記錄模型用量及同一事件的命中勝負。24 案用於估計差異與不確定性。主要分數衡量截點證據可支持的路徑，前瞻財務預測的準確度另行驗證。

```bash
python -m benchmarks.hypothesis_improvement_e5 --phase seal
python -m benchmarks.hypothesis_improvement_e5 --phase run
python -m benchmarks.hypothesis_improvement_e5 --phase replay
python -m benchmarks.hypothesis_improvement_e5_report
```

執行與重播結果在 `output/hypothesis-improvement-e5/`。續跑使用同一個封存、保留既有試次收據，派發未開始的試次。報告程式匯出兩份匿名覆核包，回收 CSV 存入輸出目錄下的 `blind-review/` 再執行。裁定表範本在同一報告目錄，完成後以 `candidate-c.csv`、`gap-c.csv` 存入 `blind-review/`，第三位研究員須使用獨立代號。

模型模擬初評用 `gpt-6.2-sol` 讀取同一套匿名卡、點時證據和封存參考。每四案一次呼叫，整輪最多六次。程式檢查逐卡編號與當時可見的引文，將得分、理由、收據及未決欄位保存至 `model-review/`。人工表單和模型初評各自在原目錄記錄。

E5 完成 72 次生成、24 次模型排序與 6 次模型評分。24 案有 4 個放行後的候選池有內容。單輪模型初評覆蓋 10 張候選及 72 張缺件卡，固定順位、模型排序、重疊組的正例命中依序為 3／16、2／16、3／16，負例成功均為 2／8。12 個正例在原稿就缺少可用主要路徑，另外 1 案的路徑未放行。重疊組與固定順位命中同樣三案，少交付 Salesforce 的一條候選。人工表單已匯出，正式評分待回收。

[E5 執行報告](e5-confirmation/e5-report.md) · [模型初評及逐卡理由](e5-confirmation/model-review/e5-model-report.md) · [離線重播資料](e5-confirmation/e5-replay.zip)

```bash
python -m benchmarks.hypothesis_improvement_e5_model_review
```

## E6 與純 Astra 的端到端比較

同一批 24 個封存事件從相同研究題目、截點與證據起跑。兩組用相同 Astra、推理強度及單次逾時上限，最多三次生成，每案最多交付三條。Hypogen 固定使用 V12、機械驗證與 E4 的重疊排序，直接沿用 E5 的原稿和選擇。這組配置在 E5 評分前凍結。純 Astra 使用直接研究提示，三份原稿按順位交錯去重。第一份純 Astra 原稿另保留作單次參照。

這一比較的起點是已供應同一套點時資料，終點是交付證據支持的財務傳導假說。實際搜尋、跨輪查證與長時前瞻預測各有不同的評測資料。兩組有相同呼叫與時間上限，實耗詞元與失敗另列。

候選合成一套匿名卡，由同一批評審按相同標準覆核。實務門檻是 16 個正例中至少多命中兩案，8 個負例的成功數維持，重大錯誤數至多相同。逐案記原稿可支持的路徑、交付命中及差值區間。人工結果和單輪模型模擬初評各自附評分理由。

```bash
python -m benchmarks.hypothesis_improvement_e6 --phase seal
python -m benchmarks.hypothesis_improvement_e6 --phase run
python -m benchmarks.hypothesis_improvement_e6 --phase report
python -m benchmarks.hypothesis_improvement_e6 --phase model-review
```

預設目錄 `output/hypothesis-improvement-e6/` 保存兩組公開證據雜湊、純 Astra 逐輪原稿和選擇、聯合匿名覆核包與兩種評分帳本。

兩組各完成 72 次生成，聯合模型初評完成 12 次，覆蓋 99 張候選與 144 張缺件卡。跨業務候選的正例命中為 Hypogen 3／16、純 Astra 三次與單次皆 16／16。負例成功依序為 1／8、8／8、8／8，三組候選重大錯誤均為 0／24。Hypogen 的入池前原稿有 4 案含主要路徑，其中 Dominion Energy 的候選因起點與終點業務相同被擋。人工盲評表已匯出，評分待回收。

跨業務欄位會漏掉已出現在其他欄位的直接傳導。Disney 案的 V12 首稿主假說已有 Hulu 追加款對現金、GAAP 淨利歸屬及調整後 EPS 的解釋，跨業務候選欄為空。另做探索性首稿盲評，沿用兩組各第一份原稿。分別計共同主假說欄和整份首稿交付的假說及缺件，納入 Hypogen 的多立場案例。評分在跨業務候選結果產出後加做，兩組都沿用相同生成預算。

```bash
python -m benchmarks.hypothesis_improvement_e6_main
```

補充盲評保存至 `output/hypothesis-improvement-e6/main-hypotheses/`，含逐案結果、逐卡理由及評分回執。

補充盲評完成 12 次模型呼叫，涵蓋 240 張卡。每組沿用各案第一份生成，正例命中計算該口徑內是否至少有一條證據支持的主要路徑。完整首稿計入多立場案例、財務傳導候選與缺件說明。

| 首稿口徑 | Hypogen 正例／負例／重大錯誤 | 純 Astra 正例／負例／重大錯誤 |
| --- | --- | --- |
| 共同主假說欄 | 14／16、5／8、1／24 | 10／16、8／8、0／24 |
| 首稿全部假說與缺件 | 15／16、6／8、1／24 | 16／16、8／8、0／24 |

共同主假說欄的正例配對有 6 案只有 Hypogen 命中，2 案只有純 Astra 命中，差 25 個百分點，95% 事件抽樣區間為 −6.25 至 56.25 個百分點。整份首稿把純 Astra 放在財務傳導欄的主要路徑也計入，Hypogen 相對差 −6.25 個百分點，區間為 −18.75 至 0。First Solar 案的模型評審標記一條 Hypogen 主假說把跨年收款誤當成前三季一定有入帳。這些分數屬探索性單輪模型盲評。

[E6 跨業務候選報告](e6-comparison/e6-report.md) · [完整首稿補充報告](e6-comparison/main-hypotheses/report.md) · [離線重播資料](e6-comparison/e6-replay.zip)

### 重播已發布的 E5 與 E6

以下指令使用 ZIP 內的公開案例、既有收據及匿名卡片。新目錄中的人工覆核表從空白開始，原模型評分可離線重建。提供研究員的覆核包在各報告中另有下載連結。

```bash
e5_replay_dir=$(mktemp -d)
e6_replay_dir=$(mktemp -d)
unzip -q docs/experiments/hypothesis-improvement/e5-confirmation/e5-replay.zip -d "$e5_replay_dir"
unzip -q docs/experiments/hypothesis-improvement/e6-comparison/e6-replay.zip -d "$e6_replay_dir"
python -m benchmarks.hypothesis_improvement_e5 --phase replay --out "$e5_replay_dir"
python -m benchmarks.hypothesis_improvement_e5_report --out "$e5_replay_dir"
python -m benchmarks.hypothesis_improvement_e5_model_review --out "$e5_replay_dir"
python -m benchmarks.hypothesis_improvement_e6 --phase model-review --out "$e6_replay_dir" --e5-root "$e5_replay_dir"
python -m benchmarks.hypothesis_improvement_e6_main --out "$e6_replay_dir/main-hypotheses" --e5-root "$e5_replay_dir" --e6-root "$e6_replay_dir"
```

## E7 跨欄候選恢復

沿用 E6 的 24 案與每組同一份首稿，將跨業務、主假說及多立場放進可比較的候選池。每方法至多交付三條，另保留原缺件說明。原稿中的事實主張 ID 解析成當時可見的原文段落，無來源的假設可留作條件，每條候選仍須有至少一個可見引文且引用須可解析。程式先寫入候選選擇，再核對 E6 的 12 筆匿名覆核收據與 240 張卡；新增模型呼叫為零。

固定順位按跨業務、主假說、多立場的順序交付。重疊排序以同一候選池和順序為起點，沿用 E4 的 $1/i$ 起始效用、Jaccard 引文／條件重疊與 $\lambda=0.35$。純 Astra 首稿也用相同引文規則、欄位順序與交付上限。

E7 將節點介入損失用於引用完整性的診斷。$D$ 為可見段落，$V_S(D)$ 為已選集合 $S$ 中仍具備全部聲明引文的候選條數。將段落 $e$ 或文件 $e$ 所屬的引文集合 $D_e$ 遮住後，計算

$$
\mathrm{Criticality}(e;S)=V_S(D)-V_S(D\setminus D_e).
$$

程式對每段與每份文件保留損失條數和最壞情況。這個分數量測交付候選對所列引文的共同依賴。候選命中沿用完整證據下的模型裁定。

| 方法 | 正例命中 | 負例成功 | 重大錯誤案 | 選入／可用候選 | 遮一段影響多條的案數 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hypogen 跨業務欄 | 1／16 | 0／8 | 0 | 3／1 | 0 |
| Hypogen 跨欄固定順位 | 14／16 | 5／8 | 1 | 71／58 | 24 |
| Hypogen 跨欄重疊排序 | 14／16 | 5／8 | 1 | 50／38 | 22 |
| 純 Astra 跨欄固定順位 | 16／16 | 8／8 | 0 | 52／48 | 17 |

跨欄組補回 13 案的主要路徑，包括 Disney 的 Hulu 追加款。Hypogen 全候選池在 15 個正例有可用主要路徑。First Solar 的首稿缺少符合評分的主要路徑，Hershey 的主要路徑在多立場，兩種跨欄排序都未選入。重疊組少選 21 條，正例與負例的逐案成功集合相同。這批沿用既有模型覆核，定位屬探索性診斷。

```bash
e5_replay_dir=$(mktemp -d)
e6_replay_dir=$(mktemp -d)
unzip -q docs/experiments/hypothesis-improvement/e5-confirmation/e5-replay.zip -d "$e5_replay_dir"
unzip -q docs/experiments/hypothesis-improvement/e6-comparison/e6-replay.zip -d "$e6_replay_dir"
python -m benchmarks.hypothesis_improvement_e7 --e5-root "$e5_replay_dir" --e6-root "$e6_replay_dir"
```

預設輸出 `output/hypothesis-improvement-e7/`，包括逐案候選與引文介入、模型評分及同案差值。

[E7 逐案報告](e7-replay/e7-report.md) · [選擇與引文介入](e7-replay/selection.json) · [評分與配對差值](e7-replay/e7-results.json)

## E8 跨欄候選的獨立確認

從 24 個新發行人事件建立 16 正例及 8 負例。兩組各用一次 `gpt-6.2-astra` 中等推理，輸入相同研究題目、時間截點、證據及主張索引。四種交付方式沿用 E7。Hypogen 的同一份首稿用於跨業務欄、跨欄固定和跨欄重疊三組，再與純 Astra 固定順位比較。每組最多三條候選，另附原缺件說明。研究資料以歷史官方公開資料為主，每案一份原始文件的摘要與短引文。

生成前封存規則、來源、題目、參考裁定和輸入雜湊。兩位研究員使用各自的匿名票，逐卡記錄判定及理由。第三位研究員獨立覆核兩票分歧的卡片。正式結果以全數分派正、負例為分母，另列兩臂均完成的配對分析。

[封存契約](e8-confirmation/protocol.md) · [24 案與點時資料](e8-confirmation/case-input.json)

48 次生成都有完整收據，22 案的兩組首稿通過各自檢查。新增排序比較採用兩輪匿名模型覆核。Hypogen 的 P1 機制去重正例命中為 13、13／16，固定順位為 11、12／16。兩者在單段引文遮蔽後的命中同為 19、21／48。217 張卡的正式人工盲評仍待回收。

[生成與排序結果、資料及離線重播](e8-confirmation/README.md)

## 離線重播

```bash
python -m benchmarks.hypothesis_improvement --phase seal
python -m benchmarks.hypothesis_improvement --phase dry-run
python -m benchmarks.hypothesis_improvement --phase pool --split dev
python -m benchmarks.hypothesis_improvement --phase select --split dev
python -m benchmarks.hypothesis_improvement --phase review-export
python -m benchmarks.hypothesis_improvement --phase report
```

預設輸出在 `output/hypothesis-improvement-v1/`。設定使用 [JSON](../../../configs/hypothesis_improvement.json)，可用 `--config` 與 `--out` 指定其他檔案和目錄。上述命令全程使用本機資料，模型呼叫為零。既有報告和工作台資料庫由原流程管理。

- `manifest.json` 保存 checkout、工作區變更路徑、設定與工件雜湊。 `dry-run.json` 列出 36 次生成、24 次選擇的待執行識別碼與 180 秒單次上限。60 次是 12 案新先導的規劃量。
- `archives.json` 保留歷史四階段的可觀察結果與收據來源。 `pools.json` 保存逐次原稿、現行規則的逐條判定與共用池的雜湊。預設 12 案用同事件的歷史原稿演示固定池，其中 10 案有三份原稿、2 案有兩份。這些原稿是 V10、V11 或直接 Astra。
- `selector-requests.json` 保存 S1、S2 的可重播請求。 `selection.json` 記錄 S0 已選結果，以及各組回執與失敗狀態。S1、S2 只有在匯入回執後才出現選擇結果。
- `e0-report.md`、`e0-summary.json`、`e0-lineage.csv` 保存重算結果。發給研究員的盲評資料在 `blind-review/`。題卡與空白覆核表可分享，內部對照鍵保留在該目錄外。

## 校驗新開發資料與收據

可在 `seal` 用 `--cases <cases.json>` 指定 12 個獨立的開發事件，應為 8 正例及 4 負例。每筆含 `case_id`、`event_family`、`issuer`、`positive`、`research_question`、`event`。 `event` 沿用 `Event` schema，搜尋關閉、期限以解析後的 ISO 日期表示。另附以文件 ID 為鍵的 `source_history`。每份資料填入真實 `retrieved_at`、模型可見的 `replay_available_at`、依據 `basis`，以及段落字典的 `content_sha256`。雜湊沿用 `v9_equal.digest` 的排序 JSON。來源在截止點可得才會通過封存，`synthetic` 標籤保留。

以下介面讀取執行器已保存的收據，匯入時核對試次、情境和請求。

- `pool --receipts <dir>` 讀取 `<trial_id>.json`。每檔包含 `trial_id`、`attempt_id`、`request_sha256`、`execution: "codex_cli"`、`status`。完成回執附 `response`，內容為完整 v12 結構。可附實際 `usage`、`elapsed_seconds` 和失敗理由。三份原稿均完成公開報告驗證後才建新試驗候選池，零候選仍是有效的完成結果。
- `select --receipts <dir>` 讀取 `<case_id>-generic_rank.json` 或 `<case_id>-target_bridge.json`。離線回執包含 `pool_sha256`、`request_sha256`、`response: {"candidate_ids": [...]}`，ID 使用相應請求展示的匿名 ID。若要附帶執行成本與狀態，再提供 `attempt_id`、`execution: "codex_cli"`、`status` 和用量。失敗回執可省略 `response`。候選池外的 ID、重複 ID、第四條與試圖重寫內容皆會被拒絕。
- 重新執行時會重用已保存的收據。同一試次的 `running` 可由後續終結收據補齊，等待期間記為 `interrupted`。所有分派試次均保留在離線帳本。

開發演示完成後，應以獨立盲評確認主要路徑、有效新機制、錯誤歸因和具體缺件，再判斷候選池或選擇策略有無增益。這次歷史重算的分數沿用原模型覆核，人工表分開記錄。

## 執行封存的 12 案開發先導

2026-11-30 的先導共有 8 案可做三組配對，S1 與 S2 有 3 案選擇不同。人工品質評分仍待覆核。[實跑報告](e1-pilot/e1-report.md) · [12 案輸入](e1-pilot/case-input.json) · [候選與缺件盲評表](e1-pilot/e1-blind-review.zip)

子代理模擬盲評與分歧裁定後，S0 的主要路徑命中為 2／8，S1 和 S2 各為 3／8。五個完成配對的正例中，S1 跟 S2 命中同樣的案例。[兩份模擬評分表與裁定報告](e1-pilot/e1-model-adjudication.zip)

[離線重播封存](e1-pilot/e1-replay.zip) 保留原始快照、封存請求、52 份結構化收據與執行帳本。解壓縮到暫存目錄即可重新算出選擇結果與報告，模型呼叫為零。重建的盲評包使用新代碼，已發出的表單應沿用同一份原始盲評包與對照鍵。

```bash
e1_replay_dir=$(mktemp -d)
unzip -q docs/experiments/hypothesis-improvement/e1-pilot/e1-replay.zip -d "$e1_replay_dir"
python -m benchmarks.hypothesis_improvement --phase pool --out "$e1_replay_dir"
python -m benchmarks.hypothesis_improvement --phase select --out "$e1_replay_dir"
python -m benchmarks.hypothesis_improvement_e1_report --out "$e1_replay_dir"
```

重新實跑時，用 `--cases` 與新的 `--out` 封存。以下入口依序執行 36 個生成試次與最多 24 個選擇試次。每個試次至多啟動一次，CLI 連線、用量、失敗和未派發皆留在同一帳本。

```bash
python -m benchmarks.hypothesis_improvement_live --out output/hypothesis-improvement-e1-live --workers 4
python -m benchmarks.hypothesis_improvement_e1_report --out output/hypothesis-improvement-e1-live
```

CLI 回報限流並提供冷卻時間時，可在同一目錄加 `--resume-after-cooldown`。恢復流程會等到記錄的時間，接續封存中尚未啟動的試次。需要降低派發壓力時，可使用 `--workers 1 --minimum-start-spacing 152`，在啟動間至少留 152 秒。原始執行政策與後續派發設定各自留存。

`e1-report.md` 彙整候選保留、選擇差異和實際詞元。`e1-blind-review.zip` 收錄完整候選池及缺件卡，涵蓋被機械規則擋下的原稿候選，附四份空白表單。兩位評審的回覆各自存入 `e1-full-review/e1-blind-review/` 的對應表單，重跑報告即可彙整一致的判定。負例任務成功以第一個生成試次的缺件說明作為三組共同基準，並核對各組選入原文是否有錯誤歸因或重大錯誤。

## E2b 生成契約開發先導

沿用 E1 的封存證據、研究目標與資料截點。G0 擷取與 E1 相同的 v12 請求。G1 只在 `business_linkages` 加入 `financial_bridge`，要求分開填寫研究標的、財務終點、已披露前提、必要條件及缺件。原有業務範圍規則、0–3 條上限、模型、推理強度和單次時限保持相同。兩組各預留一次生成呼叫。

```bash
python -m benchmarks.hypothesis_improvement_e2 --e1-root output/hypothesis-improvement-e1-live
python -m benchmarks.hypothesis_improvement_e2_live
python -m benchmarks.hypothesis_improvement_e2_report
```

預設封存四個開發案。Constellation 與 Unum 用來測財務終點偏移，Cummins 用來檢查交易對手與研究標的之間的實付現金連結，Baxter 用來檢查錯誤歸因。`--e1-root` 也接受解開的 E1 重播封存。第一個命令只在 `output/hypothesis-improvement-e2b/` 保存 8 份配對請求與雜湊。四案已用於開發與診斷。

第二個命令使用 Codex CLI 執行封存請求。以單工派發並重用終結回執，依 CLI 公布的冷卻時間接續尚未啟動的試次。第三個命令在本機重播兩組原稿，沿用 v12 的機械規則。G1 的結構資料保留在逐輪結果，兩組盲評都讀取共同的候選欄位。輸出有 `execution.json`、`e2b-results.json`、`e2b-report.md` 及 `e2b-blind-review.zip`。匯回覆核時使用 `review-package/e1-blind-review/` 底下的原始編號與 A／B 表單。

2026-12-01 這批 8 次生成全部完成，四案的兩份原稿均通過共同驗證。兩組各有 3 條原始且放行的候選，Baxter 案兩組皆交付零條候選及缺件說明。盲評包包含 6 張候選和 8 張缺件卡，人工品質分數待判。[實跑報告](e2b-pilot/e2b-report.md) · [匿名盲評包](e2b-pilot/e2b-blind-review.zip)

[E2b 生成重播封存](e2b-pilot/e2b-replay.zip) 包含八份封存請求與原稿收據。解開 E1 和 E2b 封存後，以下命令可重建 E2b 報告，模型呼叫為零。新匯出的盲評卡會使用新的匿名代碼。

```bash
e1_replay_dir=$(mktemp -d)
e2b_replay_dir=$(mktemp -d)
unzip -q docs/experiments/hypothesis-improvement/e1-pilot/e1-replay.zip -d "$e1_replay_dir"
unzip -q docs/experiments/hypothesis-improvement/e2b-pilot/e2b-replay.zip -d "$e2b_replay_dir"
python -m benchmarks.hypothesis_improvement_e2_report --e1-root "$e1_replay_dir" --out "$e2b_replay_dir"
```

### E2b 匿名模型覆核

```bash
python -m benchmarks.hypothesis_improvement_e2_eval
python -m benchmarks.hypothesis_improvement_e2_eval_report
```

同一模型 `gpt-6.2-sol` 正序及反序各讀一次匿名卡，評分時可見資料只有共同欄位與封存證據。模型評分另有 2 次呼叫上限。匯出會核對全部匿名編號及引文是否可見。兩輪逐卡理由、CSV、各輪結果與一致分數存於 `model-review/`。原始人工表單沿用自己的資料夾。

這批兩輪評分皆為 G0 與 G1 各命中 2／3 個正例、負例成功各 1／1。兩組都命中 Cummins 和 Constellation，Unum 兩組都落在個人失能險保費，未命中長照風險或資本曝險。6 張候選的二元評分一致，8 張缺件卡中有 4 張分歧。樣本和評分均屬開發診斷，人工結果仍待判。[兩輪模型評分表與逐卡理由](e2b-pilot/e2b-model-review.zip)

## E3 封存查證環境

[合成測例](e3-fixtures.json) 提供固定假說、初始證據、可查行動與獨立的參考判定。行動清單只顯示問題、行動編號與可得時間。段落須在披露後透過對應行動取得，同段落的重複查證沿用證據編號。等待只能將重播推到研究期間內下一個封存披露時點，並建立新版本。查證與等待共用每案兩次行動額度。

```bash
python -m benchmarks.hypothesis_evidence_e3
```

預設輸出為 `output/hypothesis-evidence-e3/`。`traces.json` 保存初始輸入、每個行動的理由與回執、各版可見證據及最後引用。`summary.json` 記錄 `CorrectResolution@2`、錯誤排除、有效查證和各種回執的統計。可裁定假說須引用在當輪已取得的全部必要證據。證據仍不足時，保留未決也可以符合參考判定。

6 案、16 條離線腳本涵蓋錯公司、重複段落、雙重前提、未公布資料、等待後取得資料及研究期限結束。腳本包含刻意錯判，用於驗證計分和點時限制。這批模型呼叫為零。

### Q0／Q1／Q2 與 VOC 實跑

三組共用同一個起始包和第一輪模型判斷。Q0 只用原證據自查。Q1 採用模型依當前問題和必要前提建議的行動。Q2 由程式選最高正淨值的可行行動，沒有正淨值便停止。兩次行動後各組再獨立判定原來的假說。整批最多七次 CLI 推論，以六案為一個批次，關閉網路搜尋及工具。

模型對可見的每項行動估計兩個比例。$p_a$ 是能實質縮小關鍵缺件的機會，$g_a$ 是若取得有用資訊時的判斷增益。程式固定使用 $\mathrm{VOC}(a)=p_a g_a-c(a)$。查證成本為 0.10，等待成本為 0.05。等待的估值計入一次後續查證的成本，須有預定披露且尚有兩次行動額度。這些是本先導的正規化研究成本。模型估值看不到回傳內容和參考裁定。

```bash
python -m benchmarks.hypothesis_evidence_e3_live
```

輸出 `output/hypothesis-evidence-e3-voc/`。`trajectories.json` 保存三組在各案每一步的可見狀態、估值、行動、回執與判斷。`summary.json` 和 `e3-voc-report.md` 彙整 `CorrectResolution@2`、錯誤排除、有效查證、重複查證、行動成本和 CLI 用量。若 Q2 的正確結案數高於 Q1 且錯誤排除未增加，再核對差異是否來自實際查證，並開啟獨立封存批次。

六個合成案實跑結果如下。Q1 與 Q2 在六案採取的行動、取得的證據及正確結案都相同。VOC 這批未達啟動真實封存比較的門檻。

| 組別 | 正確結案 | 錯誤排除 | 行動 | 有效查證 | 正規化行動成本 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q0 原地自查 | 2／6 | 0 | 0 | 0 | 0.00 |
| Q1 必要前提 | 6／6 | 0 | 6 | 5 | 0.55 |
| Q2 VOC | 6／6 | 0 | 6 | 5 | 0.55 |

以南沐能源的合成案例為例，Q0 將合併收入和毛利都留待查。Q1 與 Q2 先取承購附件，再查專案公司的合併範圍。取得兩項證據後，兩組都支持有條件的合併收入路徑，並保留單位毛利待查。

[E3 逐案報告](e3-voc-pilot/e3-voc-report.md) · [逐輪軌跡](e3-voc-pilot/trajectories.json) · [統計與用量](e3-voc-pilot/summary.json) · [封存批次啟動判定](e3-voc-pilot/archival-decision.json)

解開 [E3 重播資料](e3-voc-pilot/e3-voc-replay.zip) 後，指定同一目錄即可用七筆完成的收據離線重建結果。ZIP 也保存一筆推論前遭拒的格式錯誤收據，放在 `schema-rejected/`。

```bash
unzip docs/experiments/hypothesis-improvement/e3-voc-pilot/e3-voc-replay.zip -d output/hypothesis-evidence-e3-voc-replay
python -m benchmarks.hypothesis_evidence_e3_live --out output/hypothesis-evidence-e3-voc-replay
```

[六個獨立真實封存案例](e3-archival-cases.json) 從 [既有 SEC 原文封存](../../guidance-arithmetic/pilot-v1/cases.json) 抽出區間、財季、單位和可得時間。案例與參考裁定在合成比較完成前準備。模型看到的初始索引只含題目與來源資訊，區間或表格原文須透過查證取得。這批測同次公告的前提核對與口徑，後續公告等待則由合成案例涵蓋。

```bash
python -m benchmarks.hypothesis_evidence_e3_live \
  --cases docs/experiments/hypothesis-improvement/e3-archival-cases.json \
  --out output/hypothesis-evidence-e3-voc-archival
```
