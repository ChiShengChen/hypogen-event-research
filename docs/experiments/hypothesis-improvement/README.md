# 財務傳導假說評測 E0–E3

E0 從已封存的 [V10 連動評測](../../linkage-depth/README.md) 和 [V11 排序評測](../../linkage-rank/README.md) 重建原始候選、規則保留、發布與既有模型評分。舊先導與保留集在本實驗一律屬開發資料。直接 Astra 的歷史輸出走不同發布規則，其產品驗證欄保留未知。同一份收據在後期回歸重用時，仍可回溯到第一次推論。

E1 從同一份經過驗證的候選池比較三種選擇法。S0 依原稿順位交替選取，每個營運起點、受影響公司、業務與指標組合保留一條。S1 依 V11 一般排序原則。S2 另外要求核對研究目標、標的財務終點、已知事實與必要條件。S1、S2 共用相同證據、候選文字、匿名 ID、輪換順序、回覆格式和執行條件。排序理由保存在原始紀錄。

## 評測公式與分母

### 財務傳導候選

令 $A_e$ 為正例 $e$ 經覆核認可的主要路徑，$S_{m,e}$ 為方法 $m$ 交付的最多三條候選。候選可用性 $V(h)$ 同時要求事實有引文、傳導可解釋、財務終點口徑正確和可公開查證，且無錯誤歸因或重大錯誤。

$$
H_{m,e}@3 = \mathbf{1}\{\exists h\in S_{m,e}\colon V(h)=1\land h\in A_e\},\qquad
\operatorname{SupportedPrincipalHit@3}(m)=\frac{\sum_{e\in E_+}H_{m,e}@3}{|E_+|}.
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

這些公式分別量測傳導圖的結構、假說對證據的反應、個別節點的重要性，以及下一次查證的價值。E1 實跑使用固定順位去重、模型排序和前節的命中率。E2b 實跑使用同證據配對。E3 目前以兩步預算和點時規則重播合成案例。下列圖矩陣、集合效用與 VOC 屬研究設計。

### 有向傳導圖與節點重要性

本文採用 $A_{ij}=1$ 表示有明確定義的直接傳導 $i\to j$，其餘為 0。有權重定義時可寫 $W_{ij}=A_{ij}w_{ij}$，並記錄權重代表的量、方向與尺度。$\rho(W)=\max_k|\lambda_k(W)|$ 是譜半徑。

**反例一。兩步傳導可以有零譜半徑。** 若只有 $A\to B\to C$，令 $M$ 為其鄰接矩陣，則

$$
M=\begin{pmatrix}0&1&0\\0&0&1\\0&0&0\end{pmatrix},\qquad
M^2=\begin{pmatrix}0&0&1\\0&0&0\\0&0&0\end{pmatrix},\qquad M^3=0,\qquad \rho(M)=0.
$$

在二元鄰接圖上，$(M^2)_{AC}=1$ 保留了從 $A$ 到 $C$ 的兩步傳導。審查路徑深度時可以直接查步數與必要前提。

**反例二。新增獨立機制可以維持原來的譜半徑。** 若新的機制區塊 $B$ 和原圖沒有連邊，則

$$
W_{\mathrm{new}}=\begin{pmatrix}W_{\mathrm{old}}&0\\0&B\end{pmatrix},\qquad
\rho(W_{\mathrm{new}})=\max\{\rho(W_{\mathrm{old}}),\rho(B)\}.
$$

例如兩個區塊的譜半徑分別為 2 和 1，新圖仍為 2。候選新增的獨立涵蓋要另外評估。這個例子也是停止策略要保留實際證據增益的原因。

節點重要性以**對指定目標的介入損失**表示。設 $s$ 為基準狀態，$I_i$ 為預先定義的介入，$V_y$ 為目標 $y$ 的效用，數值愈大代表結果愈好。

$$
\operatorname{Criticality}(i;y)=V_y(s)-V_y\bigl(I_i(s)\bigr).
$$

例如在合成環境撤掉一項必要前提，再衡量對特定財務結論的影響。撤掉一份引文所量到的是判斷對資訊的依賴。真實世界的因果解讀需要相應的介入與識別依據。

### 證據擾動、Gram 矩陣與反應方向

設 $D$ 為固定證據包、$D^{(k)}$ 為第 $k$ 組擾動，$q_i$ 是同尺度下對第 $i$ 條固定假說的反應，$K$ 為擾動次數。

$$
R_{ki}=q_i(D^{(k)})-q_i(D),\qquad G=\frac{1}{K}R^\top R.
$$

$G$ 是未中心化的 Gram 矩陣。保留原始帶正負號的 $R$、每組擾動及證據編號。重複相同輸入可估計模型自身的波動。

**反例三。同一組特徵值可以對應同向和反向反應。** 對非零向量 $r$，令 $R_1=[r,r]$、$R_2=[r,-r]$，以及 $c=\|r\|_2^2/K$。則

$$
G_1=c\begin{pmatrix}1&1\\1&1\end{pmatrix},\qquad
G_2=c\begin{pmatrix}1&-1\\-1&1\end{pmatrix},\qquad
\operatorname{spec}(G_1)=\operatorname{spec}(G_2)=\{2c,0\}.
$$

在 $R_1$ 裡，兩欄反應同向。在 $R_2$ 裡，兩欄反應反向。比較共同前提或反證時，需保留反應符號和對應的擾動，才能知道是哪個方向。

E4 規劃用 12 組機制世界，在固定候選池重播六種變化。移除關鍵來源、移除無關來源、補上必要前提的原文、等義改寫或換序、複製同一假說，以及新增獨立機制。先比較來源家族重疊、共同必要假設與語義重複，再量測譜特徵是否能在新事件改善去重、選後品質或查證效率。估計矩陣與重複輸入的成本一併計入。

### 候選集合、查證價值與全局評測目標

固定池 $P$ 的候選集合效用如下。$\widehat u(h)$ 是由開發集標註校準的可用性及切題程度，$\widehat r_{ij}$ 衡量機制或查證問題的重複程度。$\lambda$ 控制重複懲罰。

$$
S^*=\arg\max_{S\subseteq P,\ |S|\le3}
\left[\sum_{h\in S}\widehat u(h)-\lambda\sum_{\{i,j\}\subseteq S}\widehat r_{ij}\right].
$$

初版對照 $\lambda=0$ 與一個事前固定的去重設定。共享來源的兩條路徑仍可各有不同的受影響對象或財務結果。E1 的 S0 目前以起點、受影響公司、受影響業務和指標組合進行確定性去重。

查證行動 $a$ 的淨價值用 `VOC` 表示。$E_a$ 是可能取得的證據，$V(D)$ 衡量目前的研究效用，$c(a)$ 以同尺度計入查證成本。

$$
\operatorname{VOC}(a)=\mathbb{E}[V(D\cup E_a)]-V(D)-c(a).
$$

E3 現行重播以預算、可得行動與固定假說判定計分。若之後測試 VOC 或譜特徵作為停止條件，應在相同預算下比較正確結案率、誤排除和有效查證，並保留每一步當時可見的資料。

全局目標是在約束內最大化正例命中。$\theta$ 表示候選生成與選擇方法，$\epsilon$、$B$、$q$ 分別是錯誤歸因容忍值、成本上限與完成率下限，應在新確認集開封前固定。

$$
\max_\theta\ \mathbb{E}[\operatorname{SupportedPrincipalHit@3}(\theta)]
\quad\text{subject to}\quad
\mathrm{AttributionError}(\theta)\le\epsilon,\quad C(\theta)\le B,\quad \mathrm{Completion}(\theta)\ge q.
$$

E1 先導預算為 $12\times(3+2)=60$ 次。原計畫另有三組每案呼叫 $1$、$3$、$3$ 次的確認先導估算，$24\times3\times(1+3+3)=504$ 次。這是規模估算，實際執行與評審成本依各批帳本計入。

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

6 案、16 條離線腳本涵蓋錯公司、重複段落、雙重前提、未公布資料、等待後取得資料及研究期限結束。腳本包含刻意錯判，用於驗證計分和點時限制。這批模型呼叫為零。Q0／Q1／Q2 的實際方法比較使用同一套可見狀態與行動回執，真實封存案例的參考判定另行收集。
