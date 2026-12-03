# P3-06：交付完整性的公式與界線

以下 SH-1 至 SH-6 是對[已實作 helper](../../../benchmarks/fresh_generation_handoff.py)的工程定義與未來操作約束，不是模型品質目標函數、成功機率、資訊增益或新的 Q／D／R 評分。它們在工程實作後記錄，沒有冒充比較前的預註冊。native 行為及欄位仍以[原生 runner](../../../benchmarks/fresh_generation_trial.py)、helper 與 [protocol.json](protocol.json)為準。

## SH-1. body hash、file hash 與外部 seal 分開

令 $H(b)$ 為 bytes 的 SHA-256；$C(x)$ 為 native canonical JSON 的 UTF-8 bytes：排序物件鍵、緊密分隔、保留 Unicode、拒絕非有限數值。$B$ 是原 request 的精確檔案 bytes，$P$ 是經 native 嚴格 JSON parser 解析的物件，$M$ 是 job manifest，$s_\star$ 是 controller 在包外提供的 expected seal：

$$
\begin{aligned}
h_{\mathrm{request}}&=H\!\left(C(P\setminus\{\texttt{request\_sha256}\})\right),\\
h_{\mathrm{packet}}&=H(B),\\
s_M&=H\!\left(C(M\setminus\{\texttt{seal\_sha256}\})\right),\\
s_M&=M[\texttt{seal\_sha256}]=s_\star.
\end{aligned}
\tag{SH-1}
$$

body hash 與 file hash 不可互換：重新排序、換行或空白可能保留相同 body，卻改變原始 bytes。helper 複製並比對原始 bytes；輸出時不把解析結果重新序列化。外部 seal 必須來自 controller，不能由 reader 從當下任選的 manifest 取得。這是完整性綁定，不是數位簽章或獨立真值證明。

## SH-2. 放行是全部條件的 conjunction

令 $V(T)$ 表示完整 `trial.verify(T)` 成功，$D(T,q)$ 是該 request 當下仍 pending 的最新 dispatch，$S$ 為相應 stage／evaluation seal，$J$ 為字面 job 路徑，$B_J$ 為 job 中精確 packet bytes，$\mathcal B$ 為 [manifest binding keys](protocol.json) 的完整集合。定義：

$$
\begin{aligned}
\mathsf{Allow}(J,s_\star)={}&
V(T)\ \land\ [\text{native contract}=2]\ \land\ [D(T,q)\text{ exists}]\\
&\land\ [\text{manifest exact schema, strict types and fixed names valid}]\\
&\land\ [s_M=M[\texttt{seal\_sha256}]=s_\star]\\
&\land\ [J=M[\texttt{job\_directory}]=T/\texttt{handoffs}/(d,h_{\mathrm{request}})]\\
&\land\ [C(M|_{\mathcal B})=C(\operatorname{Snapshot}(T,q))]\\
&\land\ [S.\text{trial seal}=T.\text{trial seal}]\\
&\land\ [S.\text{requests}[q]=H(B)]\\
&\land\ [P.\text{request hash}=h_{\mathrm{request}}=D(T,q).\text{request hash}]\\
&\land\ [H(B_J)=M.\text{packet hash}\ \land\ B_J=B]\\
&\land\ [\text{literal paths, no symlink, regular files/directories}].
\end{aligned}
\tag{SH-2}
$$

路徑中的 $(d,h)$ 實作為至少三位十進位 serial、`-` 與完整 request SHA。`Snapshot` 綁定 trial／scope／dispatch 檔案 hashes、implementation commit、worker、request 身分與尺寸，以及正在使用的 helper source hash；canonical 比較避免 `true`、`1`、`1.0` 被 Python 的寬鬆相等混為一種型別。

只要任一必要條件失敗，reader 不輸出 request 內容，也不搜尋另一個包。`verify_generation` 加 `_pending` 不能取代完整 `trial.verify()` 的 dispatch provenance 檢查。以上是 helper 的檢查關係，不是對惡意並行更換多個檔案的原子安全定理。

## SH-3. 同一已驗證 buffer 的有界範圍

令 $U=\operatorname{UTF8decode}(B_J)$，$L=|U|$ 為 Python Unicode 字元數。offset $o$ 與 limit $\ell$ 必須為嚴格整數且非布林：

$$
\begin{aligned}
&0\le o<L,\qquad 1\le\ell\le24000,\qquad \ell_{\mathrm{default}}=12000,\\
&e=\min(o+\ell,L),\qquad X=U[o:e],\qquad h_X=H(\operatorname{UTF8encode}(X)).
\end{aligned}
\tag{SH-3}
$$

每次先滿足 SH-2，再從那一次捕獲、驗證的 $B_J$ 產生 $X$；輸出階段不重開 packet。receipt 保存 $s_\star,h_{\mathrm{request}},h_{\mathrm{packet}},o,\ell,e,L,h_X$ 與準備時間，並再以 native seal 封存。原生 CLI 只輸出 $X$，不附 manifest、控制端映射或額外換行。

對同一 packet 的多張有效收據，區間聯集 $\bigcup_k[o_k,e_k)$ 至多表示 helper 曾準備過哪些字元；$\sum_k(e_k-o_k)$ 會重複計算重疊。實作沒有以聯集覆蓋作為 ingest gate，也沒有將它宣稱為傳輸 coverage。即使聯集等於 $[0,L)$，仍不能推出工具完整顯示、worker 全讀或注意力成立。收據的 `transport_completion_verified` 與 `model_attention_verified` 皆為 false。

## SH-4. 原始輸出保存與 native 接受分開

令 $O$ 為 worker 在固定 `response.json` 獨占寫出的 UTF-8 bytes。未來契約要求輸出不再改寫，控制端將固定路徑直接交給 native ingest；供核對的原始文字記為 $R_{\mathrm{raw}}$：

$$
H(O)=H(\operatorname{UTF8encode}(R_{\mathrm{raw}})),\qquad
\mathsf{Accepted}=\operatorname{NativeAccept}(\text{original request},O).
\tag{SH-4}
$$

等式是原始輸出保存的核對不變量，已由合成生成與評審 fixtures 檢查 UTF-8、CRLF 與尾端空白；它不是 `response_path` 對 worker 寫檔次數的證明。`response_path` 只驗證 job 和普通固定檔案，並未解析、修補或重寫 $O$；也沒有鎖定返回後至 ingest 之間的檔案。native 接受規則、原始文字保存、拒收及 v2 逐案行動處理照舊。

錯誤答案可能被原生整批拒收或產生既有逐案違規收據；helper 不把它換成較好的答案。原始輸出未形成時記錄運作失敗，不造出 $O$，也不補造分數。

## SH-5. 未來完整比較的固定啟動預算

未來 P3-07 如保留六生成加兩評審，必要有效交付數 $K=8$，總啟動上限 $B_{\max}=8$。令 $n$ 是已占用的分派／啟動名額，$a$ 是其中已接受的必要請求數，$p$ 是已啟動但仍 pending 的不同必要請求數。在最樂觀地假定全部 pending 會接受時：

$$
n_{\min}=n+\max(0,K-a-p),\qquad
n_{\min}>B_{\max}\ \Longrightarrow\ \text{stop new dispatch}.
\tag{SH-5}
$$

保留 $p$ 避免把已啟動 pending 又當成需新增的名額。當已無 pending，式子為 $n+K-a$；P3-05 的 $n=2,a=1,p=0$ 得到 $9>8$，因此原試驗不重啟。已開始者照實收尾及保存，失敗／重試不刪除、不隱藏、不以跨工作單元分段重置預算。原框架最多兩次格式／運作重試仍包含於八次，完整八槽設計沒有可額外消耗的名額。

P3-06 的 live 啟動實際值固定為 0；上述公式只描述後續另行登記的操作限制，不是本工程工作單元的模型試驗。

## SH-6. 完整交付不能產生或補造品質分數

令 $C_{\mathrm{live}}$ 為原 FG-8 的 live 完整交付及來源先決條件，$G$ 包含原 FG／AC 全部守門。已有的兩輪品質條件保持：

$$
\mathsf{Promising}_{v2}=C_{\mathrm{live}}\land C_Q\land C_D
\land\bigwedge_{r=1}^{2}[\Delta Q_r\ge0.5\land\Delta D_r\ge0.5\land\Delta R_r>0\land G_r]
\land\bigwedge_c[I_{cH}\le I_{cA}]\land\left[\sum_c I_{cH}=0\right].
\tag{SH-6}
$$

Q 的量尺上限為 12，D 為 8；上述 0.5 是原始量尺差，正規化後才分別為 $0.5/12$ 與 $0.5/8$。固定分母、缺值規則、逐案 E／F／U、目標／機制／覆蓋／行動及各錯誤守門全沿用 [FG-1 至 FG-8](../fresh-generation-check/formulas.md)與 [AC-1 至 AC-4](../action-contract/formulas.md)，不能只看平均差。

P3-06 沒有 $C_{\mathrm{live}}$ 所需輸出，因此新增的 $\Delta Q_r,\Delta D_r,\Delta R_r$ 都是 null／NA，沒有零分填補或由 tests 通過推導的數值。SH-2 的 true、42 個工程測試通過、完整 range 聯集及模型同意，都不能推出 SH-6，更不能推出正式確認成功。
