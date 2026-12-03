# P3-12：政策意圖、工程不變量與沿用驗收

本輪不新增品質獎勵、權重或勝出例外。CE-1／CE-2 是本專案的語義設計意圖，不是已實作的自動判定器；CE-3／CE-4 描述工程不變量；CE-5 沿用既有比較規約。公式的來源與適用邊界見[references.md](references.md)。

## CE-1：有界且可否證的命題

以 $h=(c,y,s,o^+,o^-)$ 表示現有欄位中的前提、待檢驗主張、適用範圍、支持觀察及相反觀察。條件命題 $c\Rightarrow y$ 的反例形式為

$$
c\land\neg y.
$$

研究者應說明什麼可觀察結果會形成反例，以及其研究決策價值。對結果預測，前提必須能獨立於待預測結果核實，並說明連結機制。若只有資料需求或研究計畫，應放入問題／gap；不能冒充可被推翻的主張。只把結果本身寫入前提則退化為

$$
(c\land y)\Rightarrow y\equiv\top.
$$

這是邏輯上的說明，不是字串相異檢查，也不是自然語言 entailment／SAT 實作。政策不保證模型必然遵守，既有評審與守門仍會檢查實際交付。

## CE-2：只從可見證據更新主張

令 $E_t$ 為階段 $t$ 實際 request 可見的證據集合，$C_t(h)$ 為回答對主張 $h$ 使用的引文；來源可在文字理由中承擔支持、反證、比較或範圍限制角色：

$$
C_t(h)\subseteq E_t,\qquad
O_t(h)\subseteq E_t\times\{\mathrm{support},\mathrm{counterevidence},\mathrm{comparison},\mathrm{scope}\}.
$$

$O_t$ 是概念記號，沒有新增輸出 schema 或隱藏帳本。下一階段應重新檢查舊來源的相關性，保留仍必要的支持／比較／限制並吸收新來源；不要求一律累加所有 evidence IDs。當階段 action 的回傳只在下一階段 request 出現，不得提前引用。

可見 ID 和 required reference ID 的集合檢查是機械規則；它們不證明來源語義支持主張。生成臂不能取得 hidden required IDs。未披露、資料不可得與不支持某個結果也必須保持區別。

## CE-3：三階段替換與強直接對照

對 $t\in\{0,1,2\}$，令 $B_t$ 為原共用指令、$A_t^{(2)}$ 為原 v2 行動契約、$P_t$ 為本輪固定政策：

$$
I^{new}_{H,t}=B_t\Vert A_t^{(2)}\Vert P_t.
$$

$P_t$ 替換舊 Hypogen tree/suggestion/independent suffix 組合。對相同輸入及同一歷史 $x$，直接 Astra 的整份請求必須符合

$$
\operatorname{bytes}(Request^{new}_{A,t}(x))=
\operatorname{bytes}(Request^{old}_{A,t}(x)).
$$

新舊 Hypogen 的 schema、context 和 bounds 相同，instruction 及衍生 request hash 不同。實際回答不同會使後續歷史不同，這不違反條件於同一歷史的工程不變量。

## CE-4：版本與封存

$$
p_\star=claim\_evidence\_obligations\_v1\Rightarrow v_\star=2,
\qquad Policy(a)=p_\star.
$$

每個原本具 seal 的 artifact 還須滿足

$$
Hash(a\setminus seal)=seal(a).
$$

其他檔案透過既有內容 hash 與依賴綁定。新政策模組及五份方法檔加入此政策專屬 inventory；original／independent inventory 不變。只重算單檔 hash 不授權跨政策續跑。這不防範具有權限的人替換全部信任根後另建一個不同試驗。

## CE-5：沿用品質比較與缺值規則

對事前固定適用案例集 $\mathcal I_j$，按案例等權：

$$
\widehat\Delta_j=\frac{1}{|\mathcal I_j|}\sum_{i\in\mathcal I_j}(M_{Hij}-M_{Aij}).
$$

下一開發比較的每一評審輪仍須同時滿足

$$
\Delta Q\ge0.5\quad(Q\in[0,12]),\qquad
\Delta D\ge0.5\quad(D\in[0,8]),\qquad
\Delta R>0,
$$

且通過原有完整性及所有逐案守門。正規化後的 Q/D 門檻分別為 $0.5/12$、$0.5/8$，不是品質改善百分比的實證估計。必要品質缺值保留 NA，不填零、不取僅成功案例；候選／targets／重複評審不增加獨立樣本數。

工程測試通過不產生 Q/D/R 效果；本輪三者皆為 null。正式確認還須[自主驗收規約](../autonomous-iteration/acceptance.md)的有效區間、獨立真值、抽樣與實際資源證據，開發點估計不能取代。
