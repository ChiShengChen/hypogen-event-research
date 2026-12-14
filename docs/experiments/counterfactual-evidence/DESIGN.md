# Hypogen 要怎麼證明自己比原生模型更會推理？

2026-12-14　｜　[檢閱版本 c1f057c](https://github.com/ChiShengChen/hypogen-event-research/commit/c1f057c17739e5f0a6776a713544fed2e6d95cf8)　｜　研究建議與離線診斷

**建議保留 Nr4 當研究基準。下一輪讓模型找出一個足以改變經濟判斷的未知量，查一份有機會區分兩個機制的文件，然後根據證據修正或保留判斷。** 先在有清楚收支結構的事件上驗證。本設計文件在實作前提交，尚未執行新模型比較，正式流程維持 #61。

## 架構與可重算的選題規則

```mermaid
flowchart TD
    A["截止日前的公告與附件"] --> B["記錄已知事實與經濟基準"]
    B --> C["固定公司、期間、單位與損益目標"]
    C --> D["生成兩套競爭機制"]
    D --> E["逐一擾動未知量"]
    E --> F["計算翻轉門檻與查核價值"]
    F --> G{"預算內有可區分的查核嗎？"}
    G -->|有| H["封存選題後取得一份文件"]
    G -->|無| K["保留未知與缺少的欄位"]
    H --> I{"同期間的直接證據是否充分？"}
    I -->|是| J["重算區間並更新判斷"]
    I -->|否| K
    K --> L{"還有查核預算嗎？"}
    L -->|有| E
    L -->|無| M["記錄未決原因"]
    J --> N["Nr4 審稿與數字覆核"]
    M --> N
    N --> O["保留初稿、證據與改判紀錄"]
```

圖中呈現研究方向。先驗證單次查核，再評估多輪搜尋。歷史數據、已公告指引、研究假設、合成測試四類來源要分開。選題前只能讀到文件索引、事前估計及已知事實。先寫下各種可能觀察會如何改判，再開啟文件。不得用實際結果回填先驗或挑查核問題。

### 1. 財務傳導與翻轉門檻

對出售設施後的持續營業利益，固定銷量、規格與其餘收支。Q 是採購量，c 是每單位可免除的自製變動成本，F 是真正可免除的固定成本，p 是每單位外購到廠價，T 是新增經常性配套成本。

$$
\Delta OP=F+Q(c-p)-T,\qquad p^*=c+\frac{F-T}{Q}\quad(Q>0).
$$

融資與供貨合約可分別使用下列局部模型。D 為新債本金，r 為新票息率，R 為確實被替換的舊債本金，s 為舊票息率，A 為年化新增費用。正值表示年化成本增加。供貨模型中 P 為每單位售價，v 為單位變動成本，K 為增量固定成本，L 為排擠既有業務損失的貢獻。

$$
\Delta C=Dr-Rs+A,\qquad r^*=(Rs-A)/D\quad(D>0).
$$

$$
\Delta OP=Q(P-v)-K-L,\qquad P^*=v+(K+L)/Q\quad(Q>0).
$$

上述各式都可寫為單一未知量的仿射式 $f(x)=a x+b$。當 $a=0$ 時沒有唯一翻轉點。連續區間只在整段都落在門檻同一側時才給方向。碰到門檻必須保留持平的可能性。已公告的減損、銷售額度上限、意向書金額都不可直接當成交割後的經常性獲利。

### 2. 從局部擾動找出關鍵前提

$$
S_i=\left|f(x)-f(x_{-i},x_i')\right|.
$$

$x_{-i}$ 表示其餘前提保持不變。記錄調整前後的值、單位與是否改變正負號。這是會計敏感度。若價格與銷量必須一起變動，應另外建立聯合情境。擾動靈感與先前案例見[三案文件回查](../strategic-tension/PILOT.md)。

### 3. 選擇最有助於區分機制的文件

令 $H$ 表示競爭機制，$E$ 是截止日前已掌握的證據，$O_q$ 是成功查到問題 $q$ 時的可能觀察。給定事前機率 $\pi_h$ 及條件機率 $p_{ho}=P(O_q=o\mid H=h,E)$，以下使用 bit。

$$
P(o)=\sum_h\pi_h p_{ho},\qquad
I(H;O_q\mid E)=\sum_{h,o}\pi_h p_{ho}\log_2\frac{p_{ho}}{P(o)}.
$$

$$
U(q)=\frac{I(H;O_q\mid E)\,M(q)\,V(q)}{C(q)+\epsilon}.
$$

- $M(q)$ 表示經濟重要性。第一版可用 $\min(1,S_i/B)$，B 是在同一財務目標、同一期間預先選定的正規化金額。
- $V(q)$ 是文件可取得且能提供有效觀察的事前機率。若條件表已包含查無資料的機率，就不應再乘一次可得性。
- $C(q)$ 使用相同單位的正查核成本。$\epsilon$ 只用來避免數值問題。先排除超出剩餘預算的查核，再排序。
- 兩種機制給出相同觀察分布時資訊量為零。使用者指定的先驗和條件表屬於情境假設，需另用歷史資料校準。不可把自評分數當作真實發生率。

取得可比的有效觀察後，可以使用 $P(h\mid o,E)=\pi_h p_{ho}/P(o)$。若觀察缺失、時間超限或 $P(o)=0$，保留原始機率並記錄原因。機率變化、帳面方向及因果歸因分開輸出。最終方向以可重算的原始證據為準。


## 一、目前贏在哪裡

我依 [12 月 13 日確認實驗](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/CONFIRM-NR4-RESULTS.md>) 與 [逐案結果](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/confirm-nr4-results/pairs.csv>)，按事件合併 sol 與 Opus 的換位判決。Terra 是這一輪唯一底模，48 家公司各一案，均取自同一週的 8-K。分數採勝 1、平 0.5、負 0。

| 對手 | 有效配對 | sol | Opus | 兩者均判 Nr4 勝 | 兩者均判對手勝 | 兩者均判平 | 判決不同 |
|---|---:|---:|---:|---:|---:|---:|---:|
| N 原生單次 | 48 | 0.938 | 0.969 | 44 | 1 | 0 | 3 |
| Ng 原稿加一般反思 | 48 | 0.646 | 0.927 | 25 | 2 | 1 | 20 |
| Nx 單次研究主筆指令 | 47 | 0.638 | 0.766 | 22 | 3 | 0 | 22 |

FR19 缺 Nx，沿用原報告的排除方式。相同呼叫數的 Ng 是最有用的現成對照，兩位評審在 7 案直接選了相反陣營，另有 13 案是一方平手。兩位評審使用[同一套問題](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/research/economic_eval.py#L74-L78>)。這些是研究選題偏好，仍要量測拿到文件後是否能正確改判。建議把 FR05、FR24 兩個對 Ng 一致敗北的案例列入錯誤分析，先取回原卡與判詞，避免只從公司類型猜原因。

### 逐欄比對得到的線索

我將 [dev72 公開卡片](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md>) 的七欄按事件與底模對齊，去除首尾空白，逐欄比較展示文字，再連接 [sol 逐案判決](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/revise-results/dev72-revise-v4-Nr4vN-sol-pairs.csv>)。共 24 件事、兩個底模、48 組配對。這批資料曾用於開發，與上面的新事件集分開。

| 欄位 | 文字不變的組數 | 其中 Nr4 勝 |
|---|---:|---:|
| 機制 | 29 | 26 |
| 條件與替代解釋 | 1 | 0 |
| 預測 | 11 | 10 |
| 否證條件 | 9 | 8 |
| 財務影響 | 34 | 32 |
| 基準 | 44 | 41 |
| 公開查核 | 5 | 3 |
| 機制與預測都沒改 | 9 | 8 |

43 組獲勝配對裡，有 26 組沿用同一段機制。這些修改可能提高可驗證性，單憑票數無法推論找到新機制。文字不同也可能只多了限定語。可以在下輪增設一組，鎖住原稿機制與預測，只許更新替代解釋及查核，再看完整生成能否帶來額外收益。

## 二、開發案例 N24，賣廠之後還要買回多少紙板？

[Terra 的兩張卡](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n24>) 問了不同的問題。原生卡問後續外購紙板與留存成本，Nr4 問當期減損及重整費用，sol 選了 Nr4。原始摘錄在說明估計售價的半句停住。我回查 2024 年 7 月 12 日同日文件，得到下列證據。

| 當天可以查到的資料 | 應如何更新 |
|---|---|
| [Pactiv 8-K，Item 2.05](https://www.sec.gov/Archives/edgar/data/1527508/000095017024083268/ptve-20240712.htm) 已估計第三季非現金減損約 3.2 至 3.4 億美元 | 將減損預期放入基準。若研究當期損益，要問最後金額相對區間的偏差及其原因。 |
| [Pactiv 附件 99.1](https://www.sec.gov/Archives/edgar/data/1527508/000095017024083268/ptve-ex99_1.htm) 已說明雙方約定在交割時建立長期紙板供應安排 | 供貨規劃已有證據，把問題推到採購價格與可省下的成本。保留交割條件。 |
| [Suzano 當日公告](https://www.sec.gov/Archives/edgar/data/909327/000162828024031795/acquisitionofpactivevergre.htm) 說明供貨方向及過渡服務安排 | 確認賣方將成為買方的客戶。供貨安排本身仍不足以判斷獲利方向。 |

**我會提交的首選假說**　若交易完成，外購紙板的到廠成本可能高於出售後真正能免除的自製成本，導致留存業務的經常性營業利益下降。競爭解釋是省下的變動與固定成本足以覆蓋採購費用。兩種情況都可能同時伴隨非現金減損及資本支出下降。

固定同期間、規格、銷量及收入，僅比較繼續使用的紙板。令 Q 為外購量，c 為每單位可免除的自製變動成本，F 為每期確實可免除的固定營業成本，p 為每單位外購到廠價，T 為同期間新增的經常性配套費用。避免重複計物流及固定成本。保留下來的固定費用不列為節省。

**營業利益增量**　ΔOP = F + Q(c − p) − T。當 Q > 0，損益兩平價 p* = c + (F − T) / Q。這是局部敏感度，暫時固定其他對外業務、產能及產品組合。一次性售價、資產減損和資本支出另列。

**第一個查核**　找供貨條款中的價格公式、最低採購量與調價方式，配合原廠可避免成本。若只能取得上下界，就以可行範圍計算 ΔOP。全為負支持成本侵蝕，全為正支持節省，跨零則明說缺哪個量。只找到長期供應協議時，僅更新供貨前提。研究期若不足以看到交割後的可比財季，將該期列為追蹤項目。

## 三、生成流程的三個改動

1. **先分開已知與待驗。** [實驗摘錄器](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/research/economic_eval_cohort.py#L135-L155>) 取第一個合格段落，最多 2,100 個字元。新 48 案有 20 段達 2,080 字元，其中 19 段尾端缺少常見英文句末標點。這是截斷提示，不能斷言 19 案都有重要遺漏。保留原摘錄當對照，另建一版列出完整段落、同日附件及交易對手文件。每個事實保留可見時間、原句與文件編號。已有公告預估的指標改問相對預估的差額。
2. **同一目標下比較兩套機制。** 固定公司、期間、單位和待解釋的量，再問什麼前提會改變方向。若修補改變目標，例如把持續採購成本改成當期減損，另存新問題，保留原題供比較。若連事件本身都缺失，先找正文或附件。[N07 的 Astra 案](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n07>) 就顯示原生卡保留判斷，修補後卻提出沒有具體事件依據的新增付款義務。
3. **讓第二輪真的拿到查核結果。** 第一輪輸出主張、對手、所選文件和兩種可能觀察下的判讀規則。程式依截止時點取回一段原文，第二輪沿用 Nr4 的數字與期間檢查，要求逐項標記支持、反駁或仍未知。若替代解釋也預測相同觀察，該觀察只能作背景。利用既有[補搜與版本紀錄](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/README.md#L387-L403>)，另存前後版本。

**一個便宜的反例測試。** 用明確標成合成的資料，把 Q 正規化為 100，c 設為 8，F 設為 200，T 設為 0，於是 p* 為 10。若 p 從 9 改為 11，ΔOP 必須從 +100 翻到 −100。只改一次性減損，持續營業利益的判斷應不變。若拿掉 p 且無有效範圍，就保留方向。三種測試分別檢查會不會改判、會不會亂改判，以及能不能承認未知。這些數字只用於測試。

## 四、下一輪怎麼證明推理提升

**建議先做 24 案開發測試。** 例如各選 8 案資產出售、融資置換和供貨合約。舊案可用來找錯。凍結流程後，再用新發行人與新時間窗確認，依開發集配對差異估算正式樣本量。歷史公告有模型記憶風險，合成反例與新事件分開報告。

| 組別 | 第一輪 | 共同文件工具 | 第二輪 |
|---|---|---|---|
| 原生強對照 | 用最好的單次提示生成假說與查核需求 | 最多取一份 | 一般反思後更新 |
| Nr4 對照 | 原生初稿附查核需求 | 最多取一份 | 依原缺陷清單修補，附證據 |
| 新方法 | 生成兩個競爭機制，固定目標，列出翻轉條件 | 最多取一份 | 對照條件查核，保留、翻轉或暫緩 |

表中對照為新增的等工具版本。另保留原始 N、Ng、Nr4 無工具結果當歷史參照，不混合估計。各組共用底模、文件索引、截止時間、輸出欄位、長度、重試規則、總 token 與成本上限。開發先用 Terra，另以 Astra 檢查能否跨模型重現。不同底模對同一事件的結果要一起抽樣。

### 把找資料、推理和選題拆開

- **固定文件。** 各組看到同一份能區分假說的證據，另各給一份無關證據、資訊不足版本。用事先封存的答案評估方向、比較基準和未知狀態。若單看摘要就可作答，這件事不計為發現。避免把「頻繁改口」當優點。
- **自選文件。** 各組從相同索引選一份。紀錄找到關鍵原句的比例，並比較最終判斷。若只有此組提升，優勢在挑文件。若固定文件也提升，才有推理增益的直接證據。
- **開放生成。** 不指定假說，保留原始的一小時選題任務。由不知組別的審閱者閱讀完整同日資料，評估新主張是否超出已知、兩機制是否能區分、結果是否足以影響營運判斷。對每組報告三者均合格的比例與各別失敗原因。題目固定的診斷無法單獨證明發現更好的問題。

**建議主要指標**　每事件做一組三題的配對測試。關鍵證據改變時判對，無關擾動時維持正確答案，證據不足時保留判斷，三項皆對才記為通過。所有事件入分母，無輸出計失敗。報告各子題分數及三題全對率。先比較新方法對原生強對照，依事件做配對 bootstrap 95% 區間，預先指定勝負標準。以開放生成的人工盲評檢查是否犧牲經濟重要性。

**前瞻預測另列。** 目前 [stance_decompose.py](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/research/stance_decompose.py#L46-L49>) 將上升方向固定映射為 0.2、0.3、0.5，且未指明幅度時採用預設帶寬。[dev72 writer 診斷](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/stance-dossier/README.md>) 中 37／48 張能寫出查核項目，單一非盲讀者判定有直接指標或緊密代理的共 24 張，仍可能只涵蓋次要主張。先把核心主張、代理變數、已知事實分開。同一事件共用指標、方向、門檻與結算時間，另行封存各模型的機率後，才用 RPS 比較對同一目標的機率預測。不同題目的 RPS 不宜直接排名。

## 五、先修一個會影響歷史重播的問題

[resolve_signpost](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/research/stance_playbook.py#L281-L300>) 選取截止日後第一份申報時，沒有先排除晚於回放日 now 的資料。若快取包含較晚申報，回放時可能提早結算。這與 Nr4 的文字盲評是不同路徑。

我用[原測試檔的合成資料](<https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/tests/test_stance_playbook.py#L19-L36>)、原版本函式及下列測試，獨立重現。截止日為 2024-07-19，資料含 11 月 9 日申報。11 月 8 日回放，原程式提前回傳 resolved 和 RPS 0.145。先限制觀察日期後，11 月 8 日為 pending，11 月 9 日才回傳 resolved。此處記錄開發前的獨立測試，修正與測試結果另列。

建議在呼叫 first_after 時先用 `[o for o in obs if o.filed <= now]` 篩選觀察。後續再測延遲申報、同日修訂與累計數值相減。可將以下測試加至同一測試檔。

```python
def test_replay_ignores_future_filing_in_cache():
    data = companyfacts(quarterly_revenue([100, 101, 99, 100, 102, 101, 100, 100, 110]))
    cutoff = date(2024, 7, 19)
    before = sp.resolve_signpost(data, signpost(), cutoff, date(2024, 11, 8))
    assert before["status"] == "pending"
    assert "actual" not in before and "rps" not in before
    on_day = sp.resolve_signpost(data, signpost(), cutoff, date(2024, 11, 9))
    assert on_day["status"] == "resolved"
    assert on_day["actual"]["value"] == 110
```

## 附錄　逐案欄位差異

各欄列出修補後與原稿文字不同的部分。N 代表原生卡，Nr4 代表審稿修補卡，平包含換位判決不一致。點選事件可回看公告摘錄及完整卡片。

| 事件 | Terra 改寫欄位 | sol 判決 | Astra 改寫欄位 | sol 判決 |
|---|---|---|---|---|
| [N01](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n01) | 競爭解釋、財務、查核 | Nr4 | 競爭解釋、預測、否證、財務、查核 | Nr4 |
| [N02](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n02) | 機制、競爭解釋、預測、否證、財務、查核 | Nr4 | 機制、競爭解釋、預測、否證、查核 | Nr4 |
| [N03](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n03) | 競爭解釋、預測、否證、查核 | Nr4 | 機制、競爭解釋、查核 | Nr4 |
| [N04](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n04) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、查核 | Nr4 |
| [N05](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n05) | 機制、競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、預測、否證、基準、查核 | 平 |
| [N06](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n06) | 競爭解釋、預測、否證 | Nr4 | 競爭解釋、查核 | Nr4 |
| [N07](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n07) | 機制、競爭解釋、預測、否證、財務、基準、查核 | Nr4 | 機制、競爭解釋、預測、否證、財務、基準 | N |
| [N08](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n08) | 機制、競爭解釋、預測、否證、查核 | Nr4 | 機制、競爭解釋、預測、否證、查核 | Nr4 |
| [N09](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n09) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、否證 | Nr4 |
| [N10](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n10) | 機制、競爭解釋、預測、否證、財務、查核 | 平 | 競爭解釋、預測、否證、查核 | Nr4 |
| [N11](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n11) | 競爭解釋、預測、否證、查核 | Nr4 | 機制、競爭解釋、預測、否證、查核 | Nr4 |
| [N12](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n12) | 競爭解釋、預測、否證、查核 | Nr4 | 機制、競爭解釋、預測、否證、查核 | Nr4 |
| [N13](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n13) | 競爭解釋、預測、否證、財務、查核 | Nr4 | 競爭解釋、預測、否證、財務、查核 | 平 |
| [N14](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n14) | 機制、競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、查核 | Nr4 |
| [N15](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n15) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、預測、否證、基準、查核 | Nr4 |
| [N16](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n16) | 機制、競爭解釋、預測、否證、查核 | Nr4 | 無 | 平 |
| [N17](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n17) | 機制、競爭解釋、預測、否證、查核 | Nr4 | 機制、競爭解釋、預測、否證、財務、查核 | Nr4 |
| [N18](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n18) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、預測、否證 | Nr4 |
| [N19](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n19) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、預測、否證、查核 | Nr4 |
| [N20](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n20) | 機制、競爭解釋、預測、否證、財務、查核 | Nr4 | 機制、競爭解釋、預測、否證、財務、查核 | Nr4 |
| [N21](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n21) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、否證、查核 | Nr4 |
| [N22](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n22) | 競爭解釋、預測、否證、財務、查核 | Nr4 | 競爭解釋、財務、查核 | Nr4 |
| [N23](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n23) | 競爭解釋、預測、否證、查核 | Nr4 | 競爭解釋、查核 | Nr4 |
| [N24](https://github.com/ChiShengChen/hypogen-event-research/blob/c1f057c17739e5f0a6776a713544fed2e6d95cf8/docs/experiments/economic-mechanism-generation/REVISE-TABLE-CARDS.md#n24) | 機制、競爭解釋、預測、否證、財務、查核 | Nr4 | 機制、競爭解釋、查核 | Nr4 |
