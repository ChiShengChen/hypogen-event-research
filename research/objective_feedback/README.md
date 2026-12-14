# Can Mathematical Objectives Guide In-Context Hypothesis Generation without Parameter Updates?

[ICML 研究草稿](paper/main.pdf) · [Overleaf](Overleaf.zip) · [逐題答案](results/language_rows.csv) · [原始提示、模型答案與用量](results/receipts.zip) · [離線核對](#reproduce)

**有幫助的數值，未必需要先知道模型犯了什麼錯。** 在 48 題合成方程式上，模型看到各變數的修正方向後，比只看到總分多答對 8 題。但直接提供原始資料的相關量也多答對 9 題。另一組凍結 Transformer 實驗進一步顯示，讓候選更多樣能提高最後選中正解的機會，即使最後一次生成的答案更差。

這是 [Hypogen 財務情境 A0–A6](../in_context_objectives/PLAN.md) 的獨立補充試驗。這裡隱藏真實方程式，直接檢查模型能否寫出它。A0–A6 已知機制，研究有限長度的判斷規則。本目錄不更改正式流程，也不將研究結果解讀成投資績效。

## 一個能逐步核對的改稿

第 0 批第 p 題給了 12 列帶正負號的輸入與輸出。模型要從 A 到 L 選出三項，決定各自的符號。假說有 1,760 種，題面沒有列出選項。

| 步驟 | 可見訊息或產生的假說 | 觀測誤差平方和 |
|---|---|---:|
| 初稿 | $-A+C-I$ | 26 |
| 只回傳總分 | 模型仍寫 $-A+C-I$ | 26 |
| 回傳逐項方向 | $H$ 為 $-12$，$I$ 為 $+14$，模型改寫為 $-A+C-H$ | 2 |
| 回傳固定統計量 | 模型同樣寫出 $-A+C-H$ | 2 |

測試真值是 $-A+C-H$。觀測帶有噪聲，正解的誤差仍可能大於零。這個例子顯示哪個變數被替換，無法從輸出推知模型內部是否真的在做梯度下降。

令 $h_0$ 為任務初稿，模型權重為 $\theta$。程式算的是**假說係數**的修正方向，並未對 $\theta$ 反向傳播。

$$
L(h)=\tfrac12\|y-Xh\|_2^2,\qquad
-\nabla_h L(h_0)=X^\top(y-Xh_0)=X^\top y-X^\top Xh_0 .
$$

看到資料與初稿就可以互算上述兩個向量。兩者均無新增觀測。相較於只提供誤差大小，向量也提供了已經算好的方向，因此不能直接把差異歸因於模型學會新的推理演算法。

## 48 題真實模型試驗

12 個獨立批次，每批 4 題。每批由同一模型先答一次，再把相同證據與初稿交給五個隔離的修訂環境。模型為 gpt-6.1-terra，low effort。每題只評一個原始輸出。所有修訂分支都保住原先答對的 13 題，這批資料用可見誤差在初稿與改稿之間重選，命中數也相同。

| 輸入內容 | 正確數 | 正確率 | 改寫題數 | 修對題數 | 係數平方誤差 ↓ |
|---|---:|---:|---:|---:|---:|
| 初稿 | 13 | 27.08% | — | — | 3.125 |
| 自行覆核 | 17 | 35.42% | 5 | 4 | 2.750 |
| 總分 | 15 | 31.25% | 11 | 2 | 2.542 |
| 總分與梯度方向 | 23 | 47.92% | 32 | 10 | 1.917 |
| 總分與錯位方向 | 18 | 37.50% | 30 | 5 | 2.708 |
| 總分與 $X^\top y$ | **24** | **50.00%** | 30 | 11 | **1.333** |
| 程式直接做一次投影梯度更新 | 16 | 33.33% | 33 | 3 | 2.167 |
| 程式枚舉全部方程式 | 48 | 100.00% | 35 | 35 | 0.000 |

**主要比較**為梯度對總分，差 +16.67 個百分點，95% 配對區間 [+6.25, +27.08]，12 批中 6 勝 6 平。列舉 4,096 種批次正負號互換，雙尾 p = 0.03125，前提是虛無假設下可以互換。樣本僅 12 批。每批只有一次模型抽樣，無法獨立估計重跑變異。

**必要對照**為梯度對固定統計量，差 −2.08 點，區間 [−18.75, +14.58]。梯度對錯位方向差 +10.42 點，雙尾 p = 0.0625。呼叫數相同，總分組消耗 8,074 個輸出 token，梯度組 13,353 個。額外計算是可能解釋之一。

[事前規約](LANGUAGE.md) · [比較與逐批差值](results/language_contrasts.csv) · [用量](results/usage.csv) · [完整評分](results/language_summary.csv)

### 探索性發現

用同一份初稿和兩次修訂組成三個候選，重播[全部十種配對](results/paired_replay.csv)。梯度和固定統計量共同解出 17 題，各自另解出 6、7 題。用最低可見誤差選答案達 **30/48（62.50%）**。這是事後挑出的最佳組合。必須在新題比較兩次固定、兩次梯度、各一次、兩次獨立重抽，才能估計混合回饋本身的價值。

## 保持每條方程式的損失不變

在數值試驗，Transformer 只見過原始訓練資料。先各自完成三個模型的預訓練，再凍結並比對權重雜湊。令 $D=[X\ y]$，取正交矩陣 $Q$。將原始輸入改成 $QD$，對每條假說都有

$$
\|Qy-QXh\|^2=\|y-Xh\|^2 .
$$

用 Householder 反射把殘差 $r=y-Xh_0$ 轉成各列絕對值相等的向量。固定對照則改用 $r=y$。論文證明，在一維高斯模型裡，這能使只用符號的固定解碼器達到 Bayes 正確率。這項證明不代表 Transformer 採用了同樣的計算。

![初次與重測中的直接生成和重選差異](paper/contrasts.png)

| 獨立測試 | 比較方式 | 差異（百分點） | 配對區間 |
|---|---|---:|---:|
| 初測 4,096 題 | 初稿殘差 vs 隨機反射，直接生成 | +1.77 | [0.98, 2.58] |
| 初測 4,096 題 | 初稿殘差 vs 固定反射，直接生成 | +0.20 | [−0.63, 1.02] |
| 重測 8,192 題 | 初稿殘差 vs 固定反射，直接生成 | +0.19 | [−0.35, 0.75] |
| 重測 8,192 題 | 初稿殘差 vs 固定反射，重選 | +1.26 | [0.87, 1.66] |

區間均為 95%，每題先平均三個權重種子，重抽整題。重測符合事前設定的 ±1 點容許區間。這說明對這三個凍結模型而言，初稿資訊對單次提案的額外幫助很小。初測枚舉解的正確率達 98.83%，遠勝神經生成器。

[事前規約](PLAN.md) · [初測與三組壓力測試](results/scores.csv) · [重測規約](REPLICATION.md) · [重測](results/replication.csv) · [選錯的實例](results/examples.csv) · [權重與誤差檢查](results/audit.json)

## 反覆改稿為何失效

當資料、模型和修訂方式都固定，而且下一稿只由上一稿決定，遇到重複的假說便會進入循環。重測第四次修訂有 99.22% 提案已出現過。後續試驗先隨機旋轉資料，再把殘差對齊同一方向，讓模型有機會產生新的假說。

![在另一批 4,096 題上，當前提案、重選正確率和重複率的分離](paper/trajectory.png)

| 新高斯樣本，初稿加四次改稿 | 第四次修訂正確率 | 五稿重選 | 第四次修訂重複率 |
|---|---:|---:|---:|
| 固定殘差反射 | 57.86% | 65.49% | 99.25% |
| 完全隨機正交變換 | 55.06% | 72.92% | 82.65% |
| 隨機變換後對齊 $y$ | 56.69% | 73.52% | 84.15% |
| 隨機變換後對齊初稿或上一稿的殘差 | 55.57% | 74.03% | 82.64% |

隨機殘差法對完全隨機組提升 1.11 點，對隨機固定統計組僅提升 0.51 點。兩個 97.5% 區間分別為 [0.57, 1.68]、[−0.05, 1.09]，未通過預先要求同時勝過兩組的條件。額外 4,096 題二元輸入的三個隨機組都在 78% 左右。三組的提案數相同，旋轉仍有運算成本。

[隨機化規約](RANDOMIZED.md) · [每輪結果](results/randomized.csv) · [主要對照](results/randomized_contrasts.csv) · [CPU 計時](results/timing.csv)

### 真實分類轉移

[Wine、WDBC、Digits](results/transfer.csv) 的直接生成 balanced accuracy 分別從 82.55%、67.38%、64.54% 變成 81.42%、67.51%、65.14%。三組都落後 ridge。這裡的損失保持是針對支持集的平方損失，不保證未看過的真實標籤分類更準確。[資料切分](TRANSFER.md)

## 投稿前最重要的驗證

1. 用未見過的方程式家族與另一個模型家族，確認額外數值資訊的效果。固定總推論預算，設置同長度的無關向量和明確算術提示。
2. 用新的獨立批次比較兩個同種修訂和異種修訂，事先指定最終評分與重選方式。保留逐題命中交集，估計互補性。
3. 從有明確答案的短方程式，延伸到可執行的非線性營運規則。另留獨立觀測驗證預測，開放文本的價值還要盲評。所有目標必須和直接求解、一般反思及等預算取樣比較。

## Reproduce

Run from this directory with Python 3.12 and the versions in [requirements.txt](requirements.txt). The following commands use the archived weights and receipts and do not make external model calls. Check hashes before regenerating outputs. CPU timing and figure bytes depend on the runtime.

~~~bash
sha256sum -c SHA256SUMS
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python checks.py -v
python language.py
python language_score.py
python pooled.py
python score.py
python figures.py
~~~

Rebuild all numerical predictions from the archived weights in a clean copy with the commands below. To repeat pretraining first run **python model.py** in that copy. The pretrained grammar can recur at evaluation. Each evaluation has fresh rows and noise. The first dimension of neural prediction arrays indexes the three seeds, followed by methods in the corresponding script. Trajectory archives additionally index revision before episode. Each final axis has 12 signed coefficients.

~~~bash
python experiment.py
python score.py
python transfer.py
python replicate.py
python randomized.py
python figures.py
~~~

The [receipt archive](results/receipts.zip) stores 72 scored calls and eight setup or diagnostic records. The first CLI setup attempts failed with read-only runtime state before sampling. Isolating temporary CLI state allowed the first planned model alias and effort to run. All 72 scored requests completed without tool events. The reported token totals exclude setup. The hosted snapshot and sampling seed are unavailable. [language.py](language.py) defaults to offline replay. Its explicit live mode uses a local logged-in Codex CLI, consumes quota and writes separate records. It is unnecessary for verification. Live results can vary and should be stored in a new copy. Exact configurations and the order of follow-up decisions are in the five linked protocols. Commits record chronology, without independent registration.

The draft uses the repository's ICML 2026 style as a working template. [Overleaf.zip](Overleaf.zip) contains the LaTeX sources and referenced figures. The PDF was rebuilt with Tectonic from an extracted copy. The study has no production switch or submission action.
