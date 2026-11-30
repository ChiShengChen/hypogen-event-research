# Hypogen 逐輪 QA 與提問深度評分

本文件收錄 100 題逐輪問答、48 則自動追問與 16 則停止判定。提問深度的四項分數依序為聚焦、辨別力、查證性、判斷更新，每項最高 2 分。有複評的紀錄保留兩位子代理的分數與理由。

[離線覆核頁](review.html) · [評分 CSV](depth-scores.csv)

## 100 題逐輪問答

每家依序建稿、展開多立場、延伸追問、建立自訂立場及再追問。題目深度與回答品質分別評分。

### General Motors · qa01

#### 第 1 輪 · 新建報告

**問**　停止資助 Cruise robotaxi 後，GM 的支出減少和 Super Cruise 研發資源變動可能如何分開？

**提問深度 · 主評 5／8**（2／1／1／1）　題目分開集團節支與助駕研發資源，還需要以重整前的專案配置作為比較基準。

**提問深度 · 複評 6／8**（2／2／1／1）　區分停止 robotaxi 的省支與 Super Cruise 的投入變化，仍需對齊重整前後支出期間及人力或預算口徑。

**答**

- **bull · 結束 robotaxi 開發支出**　相較維持原資助計畫，GM 每年所需支出下降。年內現金效果另受過渡付款時間影響。　預測 GM 確認完成後的年度支出減幅逾 10 億美元。　推翻條件 GM 確認同口徑年度支出減幅為 10 億美元或以下。　引文 gm-av:cost、gm-av:event
- **base · Super Cruise 依既有時程導入**　若車型按原期提供功能，且交車、採用及認列條件相同，整合對這批車型當年相關營收的時點影響為零。　預測 具可比時程的車型均在原訂期間提供功能。　推翻條件 GM 確認同一批車型至少一款提前或延後提供功能。　引文 gm-av:business、gm-av:event
- **bear · 技術交接延後車型導入**　相較原團隊按既有分工推出產品，延後提供功能可能使部分付費收入遞延至下一期。　預測 至少一款車延後提供，GM 確認交接或重驗影響進度。　推翻條件 同一批有公開原訂時程的車型均如期或提前提供功能。　引文 gm-av:business、gm-av:event、gm-av:original
- **wait · 等待 GM 更新節支生效時點**　若支出自完成時才下降，完成日落在下半年會縮短當年受益期間，即使最終年度減幅達標亦然。　預測 若時點拖延情境成立，GM 將確認重整完成及相關支出開始下降均落在下半年。　推翻條件 GM 確認重整已於上半年完成，且相關支出亦自上半年開始下降。　引文 gm-av:cost、gm-av:event
- 待查　公告未提供實際節支的計算明細或重整費用。
- 待查　所附公告未列逐款時程。若無公開基準，僅能追蹤覆蓋變化。
- 待查　車型延後可公開觀察，歸因及營收遞延幅度仍需公司說明。
- 待查　若公司僅更新完成日期，節支何時反映及當年實現金額仍未解。
- 來源 [gm-av:business](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:cost](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:event](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:original](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 程式檢查 通過，耗時 90.9 秒。

**模型覆核 · 部分通過**　正確區分重整後的年化節支指引與 2025 年內實際節支，並提出可核對的節支門檻及車型時程。Super Cruise 部分主要檢驗導入進度與收入遞延，仍缺少可辨識研發預算、人力或工作分配變動的披露。

#### 第 2 輪 · 展開多立場

**問**　請展開幾種立場，比較團隊整併、純裁撤與調整延後對 GM 的不同意義。

**提問深度 · 主評 5／8**（2／2／0／1）　整併、裁撤與延後各有不同意義，仍需指定用哪些人員配置或重整里程碑來判別。

**答**

- **多方 · 多方｜保留可轉用的技術人力，仍達到節支目標**　GM 結束 robotaxi 專屬工作，同時讓部分工程師轉入 Super Cruise。這條路徑可以同時降低 GM 支出並保留研發能力。與純裁撤的區別，在於能否追溯轉任團隊實際承接的工作。　預測 截至年底可同時查到三項結果：上半年完成重整、年化節支逾 10 億美元，以及原 Cruise 團隊承接了具名的 Super Cruise 開發工作。　推翻條件 若 GM 確認完成整併後年化節支仍未達標，或確認相關開發工作全由 Super Cruise 原團隊承擔且無 Cruise 人員轉入，則此聯合預測失效。單純未揭露人員去向，仍屬待證。　引文 gm-av:event、gm-av:cost、gm-av:business
- **基準 · 基準｜直接裁撤 robotaxi 工作，Super Cruise 研發支出持平**　robotaxi 成本隨專案終止而消失，Super Cruise 仍可利用原有資源推出更新。即使兩項結果同時出現，也須看研發預算與工作分配才能判斷節省的資金是否再投入。　預測 若節支來自純裁撤，GM 可將主要節支項目對應到已終止的 robotaxi 工作，同時確認 Super Cruise 仍按原預算及原分工開發。　推翻條件 若 GM 揭露原 Cruise 工作與人力已轉入 Super Cruise，純裁撤解釋即失效。若同口徑預算也因轉入而增加，則研發支出持平的預測一併失效。　引文 gm-av:event、gm-av:business、gm-av:cost
- **空方 · 空方｜重整延後，2025 年內可實現的節支縮小**　即使最終能達到相同的年化節支額，成本每多保留一個月，當年累計節支就少一個月的相應金額。若支出增加來自 Super Cruise 新增開發或一次性重整費用，則應另行歸因。　預測 GM 揭露重整跨入下半年，且可辨識至少一項原定上半年停止的經常性支出延續，使年內節支低於按期情境。　推翻條件 若 GM 確認重整按期完成，或雖然行政程序延後、相關經常性成本仍全數按原時程停止，則延後壓低年內節支的解釋失效。　引文 gm-av:cost、gm-av:event
- 待查　截至 2024-12-10，GM 揭露的是整併意向、預期完成期間與有條件的年化節支目標。實際完成日、逐項成本停止日與 2025 年內節支額仍待確認。
- 待查　缺少 Super Cruise 重整前的研發預算、原定開發項目與 Cruise 人力去向。僅憑 GM 總支出下降或 Super Cruise 涵蓋車款增加，無法區分團隊轉任與純裁撤。
- 待查　若截至 2025-12-31 公開資料仍僅列合併支出，或當時尚無完整年度實績，則專案支出歸因與全年節支金額應維持待證。
- 來源 [gm-av:business](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:cost](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:event](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 程式檢查 通過，耗時 55.7 秒。

**模型覆核 · 通過**　三種情境各有可區分的公開查核項目。轉任人員實際承接的工作及專案預算可區分整併與純裁撤，經常性支出的實際停支日則可檢驗延後是否壓低年內節支。

#### 第 3 輪 · 延伸追問

**問**　沿這個解釋，哪一項公司披露能區分助駕業務真的接收資源，與集團單純減少支出？

**提問深度 · 主評 8／8**（2／2／2／2）　公司若揭露轉任工程師承接的具體 Super Cruise 工作，就能把實際資源移轉與集團節支區分開來。

**答**

- **多方 · 多方｜若 Cruise 資源是額外投入，Super Cruise 的專案支出應高於原計畫**　沿用團隊可能轉任的前提，進一步檢驗轉任是否增加助駕專案可用的研發資源。若轉入人力只接替原定招募或外包工作，專案確實接收了人力，但研發投入的淨增額仍可能為零。按來源與用途調節支出，也能排除單純變更成本歸屬的解釋。　預測 若多方解釋成立，GM 的專案明細應能把一筆正額投入連到原 Cruise 資源及其實際承接的 Super Cruise 工作，且扣除被取代的原定支出後仍為正值。即使集團支出下降，這項差額仍可單獨驗證。　推翻條件 若 GM 確認 Super Cruise 未接收任何 Cruise 資源，則支持單純節支的解釋。若確認有資源轉入，但被取代的原定支出等於或高於轉入金額，則可確認資源移轉，同時推翻研發投入淨增的預測。　引文 gm-av:event、gm-av:cost、gm-av:business
- 待查　截至 2024-12-10，GM 僅披露團隊整合意向，尚缺 Super Cruise 同期原定預算、實際轉入成本及被取代支出的公開數字。
- 待查　若截至 2025-12-31 僅披露集團節支額，資源是否轉入仍待確認。若只具名披露轉任團隊及承接工作，則可確認資源去向，淨增金額仍待確認。
- 來源 [gm-av:business](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:cost](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:event](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 程式檢查 通過，耗時 30.9 秒。

**模型覆核 · 通過**　同口徑的專案支出調節表可把 Cruise 轉入資源連到具體工作，再扣除被取代的原定投入。若 GM 只披露轉任團隊及承接工作，仍可確認資源去向，投入淨增額則保留未決。

#### 第 4 輪 · 自訂立場

**問**　假設 GM 先裁撤 robotaxi 支出，但沒有更多 Super Cruise 工程人力，應改動哪一條必要條件？

**提問深度 · 主評 6／8**（2／2／1／1）　人力持平能挑戰研發淨增額，但仍須對照同期原定招募或外包，才能判定總資源是否增加。

**答**

- **先完成裁撤 · 先完成裁撤｜robotaxi 支出先降，Super Cruise 工程人力仍按原計畫配置**　取消原定繼續的 robotaxi 工作，可直接省下該項支出，無須以增加 Super Cruise 工程人力為前提。若原 Cruise 工程師轉入並填補 Super Cruise 原定職缺，人力仍可符合原計畫。因此，區分純裁撤與替補性轉任，還須查核人員來源及實際承接的工作。　預測 首次可確認 robotaxi 專屬工作支出低於原計畫時，Super Cruise 同期工程全職當量仍等於或低於原計畫。兩者若同時成立，即支持節支可先於助駕人力淨增；是否已有替補性轉任，取決於人員去向。　推翻條件 若 GM 揭露 Super Cruise 工程全職當量在 robotaxi 停支前已高於同期原定配置，或首次節支期間已高於原計畫，即推翻這項時序預測。若所謂節支全數來自成本改列，原工作仍照計畫執行並發生相同支出，則推翻裁撤機制。僅知有人轉任，仍須核對是否填補原定職缺。　引文 gm-av:event、gm-av:cost
- 待查　截至 2024-12-10，GM 已宣布將停止資助 robotaxi 開發並擬整合團隊，尚缺實際停支日、逐項原定支出與實支。先裁撤、同期助駕人力未增加，均為待驗證前提。
- 待查　本分支把「沒有更多工程人力」界定為相對同期原計畫沒有淨增。缺少 Super Cruise 原定與實際工程全職當量、轉任人員去向及到任日，便無法區分純裁撤與替補性轉任。
- 待查　工程人力持平仍容許外包、運算或其他研發支出變動。若至 2025-12-31 僅見集團節支數字，Super Cruise 專案研發支出的方向仍待確認。
- 來源 [gm-av:cost](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:event](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 程式檢查 通過，耗時 29.2 秒。

**模型覆核 · 通過**　指出應改寫母假說的第一條必要條件，以 robotaxi 停支日及同期工程全職當量相對原計畫的差異檢驗先後順序。人力未淨增仍容許替補性轉任，須查核人員來源及承接工作。

#### 第 5 輪 · 延伸追問

**問**　若只見年化節省數字、看不到人員或產品時程，哪個判斷可以更新，哪個應保留未決？

**提問深度 · 主評 8／8**（2／2／2／2）　年化節省只更新該數字所衡量的節支判斷，仍須人員來源與承接工作才能辨認純裁撤或替補性轉任。

**答**

- **先完成裁撤 · 若 GM 披露已實現的年化節支，可更新節支幅度；Super Cruise 人力與產品時程仍未決**　年化節支額把已生效的支出降幅換算成一年的金額。純裁撤與部分 Cruise 工程師轉任 Super Cruise 都可能產生相同的淨節支，因此這項數字可以衡量支出降幅，卻無法辨識人員去向或哪項產品工作提前完成。　預測 若截至年底 GM 確認同口徑的已實現年化節支為正，可判定重整已降低支出。若金額逾 10 億美元，可進一步判定已達公告門檻。若僅重申預期金額，只能更新公司對目標的看法。以上情形均須保留對「先裁撤、同期助駕人力未淨增」及產品進度的判斷。　推翻條件 若 GM 確認同口徑年化支出持平或增加，即推翻支出已下降的判斷。若降幅為正但至多 10 億美元，則僅推翻已達門檻的判斷。若另有資料顯示 Super Cruise 工程全職當量在首次 robotaxi 節支前或同期已超過原計畫，即推翻分析師的時序前提。　引文 gm-av:cost、gm-av:event
- 待查　截至研究截點，GM 披露的是有條件的年化節支目標與團隊整合意向。尚缺已實現金額及首項 robotaxi 工作的實際停支日。
- 待查　缺少同期原定與實際工程全職當量、轉任日期及承接工作。即使人力總量持平，仍可能有 Cruise 工程師填補原定職缺。
- 待查　缺少重整前後可比的 Super Cruise 產品里程碑日期。即使日後確認時程變動，歸因於 Cruise 資源仍需能連結轉任團隊與該項工作的公開說明。
- 來源 [gm-av:cost](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 來源 [gm-av:event](https://news.gm.com/home.detail.html/Pages/news/us/en/2024/dec/1210-gm.html)
- 程式檢查 通過，耗時 28.5 秒。

**模型覆核 · 通過**　同口徑且已生效的年化節支可更新支出降幅及是否超過 10 億美元門檻。若僅披露預期值，只能更新管理層預期。個別停支時點、助駕人力是否淨增及產品里程碑仍缺少可比披露。

### Unilever · qa02

#### 第 1 輪 · 新建報告

**問**　Unilever 的冰淇淋分拆、生產力計畫與美妝營收成長，各自有哪些可檢驗的營運傳導？

**提問深度 · 主評 4／8**（1／1／1／1）　涵蓋分拆、節省與美妝成長三個議題，仍需指定可比的分部指標和能區分其各自貢獻的觀察。

**提問深度 · 複評 3／8**（1／1／0／1）　題目點到三條營運路徑，宜先指定如何觀察分拆節省、資金撥入及美妝銷售成長之間的連結。

**答**

- **bull · 美妝銷量延續成長**　在相同價格下，增加的銷量使部門基礎銷售高於銷量持平情境。　預測 第二季部門銷量與基礎銷售均較上年同期增加。　推翻條件 第二季同部門銷量或基礎銷售較上年同期持平或減少。　引文 ul-q1:beauty、ul-q1:original
- **base · 節省依公司預期覆蓋協同損失**　已實現節省若足以覆蓋同期協同損失，兩項因素合計可守住集團營業利益。　預測 該期已實現節省至少覆蓋全部協同損失。　推翻條件 同期間、同範圍的已實現節省低於協同損失。　引文 ul-q1:portfolio
- **bear · 分拆損失先於節省入帳**　相較保留共用安排，未被節省覆蓋的成本差額將減少集團營業利益。　預測 該期節省扣除協同損失後為負值。　推翻條件 同期間、同範圍的節省扣除協同損失後為零或正值。　引文 ul-q1:portfolio
- **wait · 等待分拆完成公告以確定營收範圍**　若 Ice Cream 停止併表，相較持續合併該業務，生效日後集團合併營收會少計該業務對外銷售。　預測 期限內公司確認分拆生效，Ice Cream 自生效日起移出合併範圍。　推翻條件 期限內公司明示分拆延至 2025 年底以後且 Ice Cream 仍併表，或確認分拆生效後仍合併該業務。　引文 ul-q1:portfolio
- 待查　公司給出三年目標，未承諾在研究期內公開同口徑淨額；提早達成抵銷屬情境假設。
- 待查　僅有集團營業利益率時，量價及業務組合也會影響結果，無法據此判斷分拆淨成本。
- 待查　完成與會計範圍公告可判定營收口徑，實際營收差額仍需分部財務資料。
- 來源 [ul-q1:beauty](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 來源 [ul-q1:original](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 來源 [ul-q1:portfolio](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 程式檢查 通過，耗時 84.2 秒。

**模型覆核 · 通過**　三項傳導均有查核口徑：分拆看生效日與合併範圍，生產力計畫看同期間、同範圍的已實現節省與協同損失，美妝看第二季銷量與基礎銷售年增率。約 8 億歐元維持為三年目標，未用來推算當期效益。

#### 第 2 輪 · 展開多立場

**問**　展開「集團節省」、「分拆協同損失」與「美妝自身成長」的不同劇本，區分可觀察口徑。

**提問深度 · 主評 6／8**（2／2／1／1）　把節省、協同流失及美妝自身成長分開，還需指定各劇本對應的費用、量價及比較期間。

**答**

- **多方 · 集團節省若已實現，生產力計畫應可降低經常性營運費用**　在相同業務範圍及活動量下，完成生產力措施後，維持營運所需的經常性支出下降。即使原料價格或售價也帶動利潤率改善，只有可歸因於計畫的費用減少才能驗證此機制。　預測 截至檢視日，公司可量化至少一個報告期已實現的節省，且該期可比經常性費用因此低於基準。　推翻條件 公司揭露措施已執行，但同口徑核算顯示當期已實現節省為零，或措施本身使經常性費用增加。若僅重申三年目標，則仍待驗證。　引文 ul-q1:portfolio
- **空方 · 分拆若留下無法同步移除的共用成本，持續經營業務的利潤率將承壓**　若共用職能的費用無法隨冰淇淋業務移出，持續經營業務便須以自身營收負擔更多成本。先固定業務範圍，再比較新增成本與已實現節省，可排除單純移除冰淇淋業務所造成的利潤率組合變化。　預測 若期內已發生協同損失，可比資料將顯示持續經營業務承擔的經常性成本超過同期抵銷額，對利潤率形成負貢獻。　推翻條件 同口徑揭露顯示沒有新增經常性成本，或同期已實現抵銷額足以覆蓋協同損失。若截至檢視日尚無涵蓋成本發生期間的資料，則保留判斷。　引文 ul-q1:portfolio
- **基準 · 若美妝與健康業務延續銷量增長，部門基礎銷售應持續成長**　部門銷量增加可直接推升基礎銷售。以部門自身的銷量與價格拆解檢驗，可區分銷量帶動、定價帶動，以及冰淇淋分拆後美妝占集團營收比重上升這三種解釋。　預測 截至檢視日，最新已揭露可比期間的部門基礎銷售與銷量年增率均為正。　推翻條件 最新可比期間的銷量持平或下降，即使價格上升仍帶動基礎銷售成長，也推翻銷量持續驅動的解釋。若銷量增加但基礎銷售持平或下降，則推翻預測的財務結果。　引文 ul-q1:beauty
- 待查　截至 2024-04-25，尚缺生產力計畫各期已實現節省與一次性執行支出的對照。
- 待查　分拆完成時點仍屬計畫。驗證淨利潤率影響，需要涵蓋成本實際發生期間的同口徑披露。
- 待查　美妝兩個子業務的雙位數成長尚缺個別量價拆解，部門銷量成長只能在部門層級驗證。
- 待查　2025-12-31 為公開觀察截止日；若當時最新業績僅涵蓋部分年度，判斷僅適用於已揭露期間。
- 來源 [ul-q1:beauty](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 來源 [ul-q1:portfolio](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 程式檢查 通過，耗時 48.5 秒。

**模型覆核 · 通過**　三個劇本分別以集團當期已實現節省、持續經營業務的分拆淨成本，以及美妝分部量價拆解查核。固定業務範圍可區分分拆淨成本與移出冰淇淋造成的利潤率組合變化。

#### 第 3 輪 · 延伸追問

**問**　要檢驗選中機制是否由分拆帶動，下一次只看一項公開資料時，應查哪個資金流向？

**提問深度 · 主評 6／8**（2／2／1／1）　針對分拆是否觸發降本追問資金流向，仍需界定款項用途和原定支出，才能區分分拆所致與原有計畫。

**答**

- **多方 · 只查一筆資金流向：Unilever 為冰淇淋分拆而執行生產力措施的重組現金付款**　若分拆促使公司重整共用職能，執行措施時可能先發生現金付款，之後才顯現經常性費用節省。付款用途可區分兩種解釋：分拆觸發了重組，或集團原本就會推動降本，只是用其節省抵銷分拆損失。　預測 截至檢視日，至少有一筆已付重組款可追溯至分拆新增的生產力措施，增量現金流出大於零。這支持分拆觸發該項措施，後續節省額仍須另行驗證。　推翻條件 若公司完整交代該期生產力重組付款，並確認即使沒有分拆也會支付相同金額，則該期分拆所致增量為零。若只披露合計付款、重組準備或分拆交易費，則無法判定。　引文 ul-q1:portfolio
- 待查　截至研究截點，已供披露未列出分拆觸發的個別生產力措施、實付金額或原定支出，無法確認已有資金流向這些措施。
- 待查　即使找到一筆可歸因的付款，也只能確認該項措施的起因。要判斷它對集團經常性費用的貢獻，仍缺同一措施其後已實現的節省額。
- 來源 [ul-q1:portfolio](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 程式檢查 通過，耗時 26.7 秒。

**模型覆核 · 通過**　聚焦一項公開資料：財報附註中已實付、且明確歸因於分拆新增生產力措施的重組款。付款用途可檢驗分拆是否觸發該措施，對母假說所指的經常性費用影響，仍需同一措施的已實現節省額。

#### 第 4 輪 · 自訂立場

**問**　假設美妝只靠既有品牌與銷量成長，冰淇淋資源未重新配置，應如何解讀分部表現？

**提問深度 · 主評 7／8**（2／2／1／2）　無資源重配的假設會移除分拆對美妝的貢獻，但既有品牌帶動的幅度仍需同口徑品牌銷量確認。

**答**

- **沒有移轉預算 · 若美妝延續第一季的成長模式，銷量仍應是基礎銷售成長的主要來源**　若既有品牌售出更多產品，即使美妝沿用原有預算，也能推升分部基礎銷售。第一季數字支持銷量是主要動力，但仍容許價格貢獻。兩個子業務的雙位數成長也未拆分量價。　預測 下一個可比報告期，美妝基礎銷售與銷量均年增，且銷量對成長的貢獻高於價格。若品牌資料亦顯示增量來自既有品牌，才可進一步支持分析師對成長來源的判斷。　推翻條件 若基礎銷售增加而銷量持平或下降，或價格貢獻高於銷量，則該期不支持銷量主導。若公司量化指出新增品牌帶來正的銷量貢獻，也足以推翻「只靠既有品牌」的說法。　引文 ul-q1:beauty
- **沒有移轉預算 · 若冰淇淋預算未轉入美妝，可歸因於該移轉的美妝增量支出應為零**　即使日後確認分拆觸發重組付款，付款本身也只說明執行措施耗用現金。要把分拆連到美妝表現，還須追到原屬冰淇淋的預算轉入美妝，並用於支持品牌或通路。美妝以原有預算擴大銷量，也能產生相同的分部銷售走勢。　預測 若公司完整交代該期預算流向，冰淇淋轉入美妝的金額及其支應的美妝支出均為零。屆時可在解讀該期美妝成長時排除這項資金來源。　推翻條件 若公司明示有正額預算由冰淇淋轉入美妝，即推翻「沒有移轉預算」。若該筆款項已用於美妝營運，也推翻增量支出為零的預測。款項對銷量的效果仍須另行驗證。　引文 ul-q1:portfolio
- 待查　截至研究截點，美妝僅有分部層級的銷量成長率。要驗證「只靠既有品牌與銷量」，仍缺既有品牌的個別銷量貢獻，以及價格對成長的完整拆解。
- 待查　已供披露未交代冰淇淋與美妝之間的預算流向。若截至觀察期限仍只見集團節省額或重組付款合計，「沒有移轉預算」應維持待驗證。
- 來源 [ul-q1:beauty](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 來源 [ul-q1:portfolio](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 程式檢查 通過，耗時 36.8 秒。

**模型覆核 · 通過**　第一季數據支持分部成長以銷量為主要動力。要確認成長全來自既有品牌銷量，仍需品牌別貢獻與完整量價拆解。答案也承接母假說，指出重組付款只能追到措施的執行支出，冰淇淋預算是否流入美妝仍需資金來源與用途的披露。

#### 第 5 輪 · 延伸追問

**問**　若公司只公布集團節省額，哪些資料仍不足以確認 Beauty & Wellbeing 的財務增益？

**提問深度 · 主評 7／8**（2／2／1／2）　清楚保留美妝財務增益未決，尚需點明分部可歸屬節省及分拆新增費用的揭露口徑。

**答**

- **沒有移轉預算 · 若美妝留存自身降本的節省，即使沒有冰淇淋預算移轉，分部營業利益也會受益**　即使沿用原有預算，美妝也可能因執行生產力措施而降低費用。在相同銷量、價格及產品組合下，留存的淨節省會增加分部營業利益。銷量增加也可能提高營業利益，因此須從分部利益變動中辨認降本的獨立貢獻。　預測 若美妝確有留存節省，至少一個已披露期間的同口徑分部利益拆解應顯示，扣除相關費用後，生產力措施對美妝營業利益的貢獻大於零。　推翻條件 若完整拆解顯示節省全數歸於其他業務，或美妝節省被相關費用完全抵銷，則該期淨貢獻為零或負值。若公司揭露冰淇淋預算確已轉入美妝，則推翻「沒有移轉預算」的前提，移轉效益須另行量化。僅公布集團節省額時，兩項判斷均待驗證。　引文 ul-q1:portfolio、ul-q1:beauty
- 待查　即使公司公布集團已實現節省，仍缺美妝實際承擔哪些成本、節省在哪一期進入分部損益，以及同期間有哪些費用抵銷節省。
- 待查　要驗證「沒有移轉預算」，仍缺冰淇淋與美妝之間的預算流向及共用成本分攤變動。美妝總支出持平也可能掩蓋一筆移入與另一筆削減。
- 待查　2024 年第一季美妝基礎銷售成長 7.4%、銷量成長 5.6%，可供比較銷售動力。要驗證成長全來自既有品牌銷量，仍缺品牌別量價貢獻。要量化銷量成長帶來的利益，還缺相應毛利與增量費用。
- 來源 [ul-q1:beauty](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 來源 [ul-q1:portfolio](https://www.unilever.com/news/press-and-media/press-releases/2024/improved-volume-growth-led-by-power-brands/)
- 程式檢查 通過，耗時 27.3 秒。

**模型覆核 · 通過**　只公布集團節省時，仍缺美妝分部的節省歸屬、認列期間及同期抵銷費用。答案也承接母假說的銷量機制，指出量化其獨立獲利貢獻仍需相應毛利與增量費用。

### Amazon · qa03

#### 第 1 輪 · 新建報告

**問**　Amazon 加碼 Anthropic 的股權投資，如何透過 AWS 訓練用量或 Bedrock 商業化形成不同假說？

**提問深度 · 主評 6／8**（2／2／1／1）　訓練用量與 Bedrock 商業化是兩條清楚的路徑，仍需定義新增計費量及比較期間。

**答**

- **bull · 新模型開始使用 Trainium 訓練**　AWS 提供更多訓練服務後，有機會較既有供應關係多認列算力收入。　預測 公開配置確認該輪有主要訓練使用 Trainium。　推翻條件 公開配置確認同一輪主要訓練全程使用其他平台。　引文 amzn-ai:event、amzn-ai:compute
- **base · 既有 Claude 服務延續**　在量價持平的情境下，既有 Claude 服務延續原收入基礎，新增股權投資本身不產生服務收入。　預測 期末 AWS 公開目錄仍列有正式可用的 Claude 模型。　推翻條件 AWS 文件確認截至同一期末已全面終止 Bedrock 上的 Claude 服務。　引文 amzn-ai:channel、amzn-ai:event
- **bear · 新型號整合支出先於商用**　相較僅維護既有型號，新增成本先發生，Bedrock 在等待期間無法以新型號用量回收支出。　預測 當日公告明示 Bedrock 仍待整合或驗證後開放。　推翻條件 同一型號首次商用當日已可透過 Bedrock 正式付費使用。　引文 amzn-ai:event、amzn-ai:channel
- **wait · 等待 Inferentia 正式推論部署證據**　若計畫落實，AWS 可能改變供應推論服務的單位成本；成本方向取決於利用率、折舊及被替代平台的成本。　預測 若部署計畫已落實，該配置會列出 Inferentia 承接正式推論流量，可據此進一步查成本。　推翻條件 同次完整配置確認全部正式推論流量由其他硬體承接。　引文 amzn-ai:compute
- 待查　公開部署里程碑無法區分新增需求與 AWS 內部平台切換。
- 待查　通路延續可核，收入持平仍是量價假設。
- 待查　若公告只列不同上架日，仍無法區分技術整合與商業排程。
- 待查　期內若無完整配置，部署狀態仍未決；即使確認採用，單位成本方向仍待同範圍成本資料。
- 來源 [amzn-ai:channel](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:compute](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:event](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:original](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 程式檢查 通過，耗時 106.3 秒。

**模型覆核 · 通過**　公告支持主要訓練夥伴安排與既有 Claude 通路。新模型的訓練配置及首次商用日的 Bedrock 狀態可檢驗不同路徑，營收與成本的判斷仍取決於用量、淨價及費用資料。

#### 第 2 輪 · 展開多立場

**問**　分開評估股權投資、工作負載遷移與模型供應三種傳導，哪個能產生 AWS 收入條件？

**提問深度 · 主評 6／8**（2／2／1／1）　將投資、遷移與模型供應分別連到 AWS 收入，下一步須指定認列金額及原有用量的比較基準。

**答**

- **多方 · 訓練遷入 AWS，且新增付費金額超過被取代的用量，才會推升 AWS 營收**　訓練地點從其他平台移至 AWS，讓 AWS 取得原先收不到的服務費。若只在 AWS 內部從其他晶片切換至 Trainium，即使 Trainium 用量上升，也須比較切換前後的服務收入才能判斷淨效果。　預測 若外部工作確實遷入並付費，公開資料應能辨認已執行的遷移，且相關 AWS 服務收入高於原配置。　推翻條件 若公開資料顯示相關工作全由既有 AWS 運算轉至 Trainium，或遷入後 AWS 淨服務收入持平或下降，便推翻訓練遷移帶來營收增量的解釋。　引文 amzn-ai:event、amzn-ai:compute、amzn-ai:channel
- **基準 · Bedrock 的 Claude 付費需求可獨立於訓練遷移帶來收入**　這條路徑的付費方是使用 Bedrock 的客戶。即使 Anthropic 的訓練地點維持原狀，客戶擴大付費使用仍可提高 AWS 營收。模型已經上架，因此要觀察的是後續付費轉換或擴用。　預測 若模型供應轉化為新增需求，應可觀察到客戶擴大 Claude 付費推論，且扣除其他 AWS 服務支出的減少後，仍有可歸屬的正營收增量。　推翻條件 若公開資料顯示 Claude 付費用量沒有增加，或增加的服務收入全由同一批客戶削減其他 AWS 支出抵銷，便推翻此通路帶來淨增收入的解釋。　引文 amzn-ai:channel
- **觀望 · 單獨看 40 億美元股權加碼，AWS 服務營收增量為零**　股權交易的資金由 Amazon 流向 Anthropic。要形成 AWS 服務收入，還需要另一筆交易，即 Anthropic 採購且 AWS 交付雲端服務。這項假說檢驗的是融資是否改變採購決策。　預測 若融資未改變採購，取得可比較的採購與履約資料時，應看到可歸因於加碼的新增 AWS 服務收入為零。　推翻條件 若公開條款或資金用途說明能將加碼連結到原本不會發生的 AWS 採購，且 AWS 已交付服務並認列新增收入，便推翻融資未改變採購的前提。　引文 amzn-ai:event、amzn-ai:channel
- 待查　截點公告未揭露訓練工作原先的平台、遷入用量或被取代的 AWS 收入，因此無法估算 Trainium 遷移的淨額。
- 待查　Bedrock 已供應 Claude，但缺少截點付費用量、後續增量及客戶改用 Claude 時削減的其他 AWS 支出。AWS 或 Bedrock 整體成長不足以確認 Claude 的貢獻。
- 待查　缺少加碼資金用途與新增採購、服務交付及收入認列之間的公開連結。若截至 2025-12-31 仍缺少分項資料，歸因應列為未確認，不能據此判定實際收入為零。
- 待查　供給資料不足以支持獨立的看空假說。要主張 AWS 營收下降，仍需證據顯示被取代的既有服務收入高於新增收入。
- 來源 [amzn-ai:channel](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:compute](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:event](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 程式檢查 通過，耗時 55.8 秒。

**模型覆核 · 通過**　股權加碼須另有新增採購與服務交付才會間接帶來 AWS 營收。訓練遷入與 Claude 付費擴用則各有可核對的收入條件，兩者都須扣除被取代的 AWS 收入。

#### 第 3 輪 · 延伸追問

**問**　沿目前節點，哪個公開訊號最能區分部署成功和具規模的付費用量？

**提問深度 · 主評 6／8**（2／2／1／1）　付費使用可以區分部署與商業化，但要判斷規模及增量仍缺原用量和同期被替代用量的口徑。

**答**

- **多方 · 同一批客戶在部署後持續擴大 Claude 付費用量，才支持 Bedrock 帶來營收增量**　客戶把更多正式業務請求交給 Claude 處理，帶動 Bedrock 推論用量與服務收入。即使訓練工作的執行平台不變，這條收入路徑仍可成立。模型上線或部署客戶數增加，只能確認服務可用或採用範圍擴大。　預測 若部署已轉化為持續擴大的付費需求，同一批客戶在部署初期之後的連續可比期間應維持較高的絕對計費量，且扣除其他 AWS 服務替代效果後，AWS 可歸屬收入仍高於基準期。　推翻條件 若公開數據顯示同批客戶部署後的計費量持平、下降，或試用結束後回落至初期水準，即推翻持續擴量的解釋。若計費量持續增加，但 AWS 可歸屬的淨收入持平或下降，則推翻營收增量的預測。　引文 amzn-ai:channel、amzn-ai:compute
- 待查　截點披露確認 Bedrock 提供 Claude，但缺少同批客戶的部署初期基準、後續絕對計費量、有效單價及 AWS 可歸屬收入。僅有成長率仍無法判斷起始規模。
- 待查　若截至 2025-12-31 只看到模型上線、客戶數、未區分免費與付費的請求量，或 AWS 整體營收，付費規模與財務貢獻均應列為未確認。缺少揭露本身不能推翻假說。
- 待查　即使確認 Bedrock 付費需求擴大，仍需能連結模型訓練、部署與客戶採用的公開資料，才能把該增量歸因於本次加碼投資或上層假設的訓練遷移。
- 來源 [amzn-ai:channel](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:compute](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 程式檢查 通過，耗時 30.7 秒。

**模型覆核 · 部分通過**　同批客戶跨期的絕對計費量可區分 Bedrock 上線與付費推論規模，但父節點追問的是外部訓練工作遷入 AWS。回答漏掉該批訓練工作的實際計費量與可歸屬收入。

#### 第 4 輪 · 自訂立場

**問**　假設 Anthropic 仍列 AWS 為主要合作夥伴，但訓練遷移進度偏慢，哪個指標首先受影響？

**提問深度 · 主評 5／8**（1／2／1／1）　合作夥伴稱號與訓練進度可以分開判斷，還需原訂遷移排程，並交代為何母假說的 Bedrock 推論用量會受影響。

**答**

- **遷移不及預期 · 若訓練遷移延後，最先落後原排程的是遷入工作在 AWS 的付費訓練用量**　若同一批訓練工作晚於原排程才開始在 AWS 執行，最先出現缺口的是截至原訂里程碑的累計付費訓練時數，對應服務收入也隨之遞延。上一節點追蹤的是 Bedrock 客戶對已部署 Claude 的付費推論量。既有模型仍可承接請求，因此訓練遷移延後本身無法推導推論量下降。　預測 若分析師前提成立，公開進度應顯示原訂工作延後在 AWS 啟動，且原訂里程碑時的累計付費訓練時數低於計畫。在按量認列收入的條件下，該批工作當期為 AWS 貢獻的訓練收入也會低於原排程。　推翻條件 若同一批工作按期或提前遷入並完成原訂訓練里程碑，即推翻遷移偏慢的解釋，即使效率改善使付費時數低於計畫。若遷移確實延後，但合約收費使同期可歸屬收入仍達原排程水準，則推翻當期收入短缺的預測。　引文 amzn-ai:event、amzn-ai:compute、amzn-ai:channel
- 待查　截點公告未提供可識別的外部遷入工作、原訂時程或付費時數。若期限內仍缺少事前基準，便無法判定進度是否「不及預期」。
- 待查　截點披露未列保證雲端用量、單價或可歸屬收入。即使公開資料確認延後開跑，收入缺口仍須以計費及認列條款驗證。
- 待查　若後續僅重申合作夥伴地位，或僅公布 Trainium 整體用量、Bedrock 推論量或 AWS 部門營收，遷移進度與財務影響都應列為未確認。
- 來源 [amzn-ai:channel](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:compute](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:event](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 程式檢查 通過，耗時 30.0 秒。

**模型覆核 · 通過**　把遷移偏慢保留為假設，以同批工作的首個付費執行日及累計訓練時數對照事前排程，並指出效率改善也可能降低時數。收入是否遞延取決於計費條款，父節點的既有 Claude 推論用量須另行驗證。

#### 第 5 輪 · 延伸追問

**問**　若新品已在 Bedrock 上架，同期還缺什麼才能把 AWS 成長歸因於這項合作？

**提問深度 · 主評 7／8**（2／2／1／2）　上架只確認可用性，歸因 AWS 成長仍須把合作增加的訓練或推論收入扣除被替代的既有收入。

**答**

- **遷移不及預期 · 若 Claude 新品上架促使客戶把原在 AWS 以外付費的推論工作轉入 Bedrock，合作可解釋部分 AWS 營收成長**　新品上架改變客戶執行推論的地點，使 Amazon 取得原由其他平台承接的服務收入。即使分析師所設想的訓練遷移延後，這筆推論收入仍可在客戶切換後出現。若客戶只是把既有 Bedrock 請求改送新版 Claude，新品用量同樣會增加，但 AWS 的收入效果取決於切換前後的收入差額。　預測 若新品促成轉單，應可找到原在 AWS 以外執行的工作，在新品可用後因採用該模型而開始於 Bedrock 付費執行，且同一工作對 AWS 的同期淨收入貢獻高於切換前。　推翻條件 若客戶紀錄顯示該工作原已在 Bedrock 執行，或客戶在新品可用前已決定遷移且決策與該模型無關，即推翻該筆轉單由新品促成的解釋。若新品確實促成外部工作轉入，但被取代的 AWS 收入等於或高於新認列收入，則推翻正向營收貢獻的預測。　引文 amzn-ai:channel、amzn-ai:event、amzn-ai:compute
- 待查　截至截點，公告只確認 Bedrock 提供 Claude。特定新品的上架日期、由外部平台轉入的工作及客戶採購原因均待確認。
- 待查　若截至期限只觀察到新品用量與 AWS 部門營收同步上升，仍無法區分外部轉單、既有模型替換及其他 AWS 業務成長。若缺少可歸屬收入，合作貢獻的金額仍待確認。
- 待查　即使能驗證新品帶來付費轉單，要將該收入進一步歸因於本次加碼投資，仍需公開資料連結加碼與新品供應條件或時程的改變。訓練遷移是否偏慢，則須另以事前排程及實際進度核對。
- 來源 [amzn-ai:channel](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:compute](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 來源 [amzn-ai:event](https://www.aboutamazon.com/news/aws/amazon-invests-additional-4-billion-anthropic-ai)
- 程式檢查 通過，耗時 33.8 秒。

**模型覆核 · 通過**　要求用同一工作切換前後的平台、客戶採購原因與同期淨認列收入驗證新品帶來的貢獻，並把父節點的訓練延後假設留待另查。若要再歸因於股權加碼，仍需證據顯示加碼改變了新品的供應條件或時程。

### PepsiCo · qa04

#### 第 1 輪 · 新建報告

**問**　PepsiCo 零食與北美飲料部門公布不同走勢，如何區別個別成本與資源移轉的解釋？

**提問深度 · 主評 6／8**（2／2／1／1）　辨別部門自身成本與跨部門移轉仍須核對兩邊同期間、同一支出項目的對應變動。

**答**

- **bull · 飲料新增銷售繼續貢獻利益**　相較有機營收持平，新增銷售若具正向利益貢獻，飲料部門核心利益可續增。　預測 飲料有機營收與核心固定匯率營業利益均年增。　推翻條件 同季飲料有機營收或核心固定匯率營業利益年增率為零或負值。　引文 pep-q3:pbna
- **base · 北美飲料帳面營收維持穩定**　若第三季兩種營收口徑的差異延續，飲料帳面營收可維持上年水準，集團展望更新本身不改變部門已認列收入。　預測 第四季飲料 GAAP 營收年增率按公司分部表精度列示為 0%。　推翻條件 同一季度、同一飲料分部的 GAAP 營收年增率按相同精度列示為正值或負值。　引文 pep-q3:pbna、pep-q3:outlook
- **bear · 零食銷售疲弱放大獲利降幅**　相較銷售維持上年水準，既有成本由較少銷售承擔，使部門利益更易下滑。　預測 零食營收年減，核心固定匯率營業利益年減幅度大於營收年減幅度。　推翻條件 同季零食營收持平或年增，或營收年減而核心固定匯率營業利益年增率等於或高於營收年增率。　引文 pep-q3:flna
- 待查　兩項指標同升只能確認營運走勢，增量銷售對利益的貢獻仍待拆解。
- 待查　持平是延續情境，未取得公司對飲料分部的營收指引。
- 待查　若落差持續，仍須區別成本吸收、產品組合與費用分攤。
- 待查　等待 PepsiCo 在截至 2025-06-30 可取得的第四季或後續分部說明中，量化共用費用或資源配置的變動。若公司列出零食移出、飲料承接的同一項目、期間及金額，可檢驗移轉對雙方利益的方向與規模。若公司明示同期分攤基礎及配置未變，並將落差對應至各部門成本，則支持個別成本解釋。僅見分部利益一升一降，或未提配置，歸因仍未定。
- 來源 [pep-q3:flna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:outlook](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:pbna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 程式檢查 通過，耗時 72.9 秒。

**模型覆核 · 通過**　第三季分部數字與引文相符。要辨別資源移轉與個別成本，回答指出應核對公司是否揭露同一項目在同期由零食移出、由飲料承接的金額，或確認配置未變並將獲利落差歸因至各分部成本。

#### 第 2 輪 · 展開多立場

**問**　展開交叉促銷、部門各自量價、以及成本結構改變的假說，請保留各自分部口徑。

**提問深度 · 主評 6／8**（2／2／1／1）　保留各分部口徑並提出不同傳導，仍需指定哪項分部量價或共同活動費用能排除另一路徑。

**答**

- **多方 · 偏多｜若聯合促銷費用由 FLNA 轉由 PBNA 承擔，零食部門利益年增率將回升**　同一筆促銷支出改由 PBNA 承擔，可使 FLNA 在銷量未回升時仍改善利益。辨識這項機制須將兩部門方向相反的費用變動連到同一活動，單看利益增速差縮小無法排除各自量價改善或成本變動。　預測 若費用轉移主導走勢，FLNA 利益年增率將高於負 9%，PBNA 將低於正 7%，且公司揭露可將兩邊的費用變動對應至同一促銷活動。　推翻條件 若公司揭露同一活動的費用分攤維持不變，或 PBNA 承擔額反而減少，即推翻此解釋。若只看到利益增速收斂，分攤假說仍待確認。　引文 pep-q3:flna、pep-q3:pbna
- **基準 · 基準｜若飲料的淨售價與產品組合足以抵銷量減，PBNA 利益可維持年增**　PBNA 每單位銷售帶來的毛利提高，即可在銷量偏弱時維持利益成長。FLNA 若少賣的產品所貢獻的毛利高於價格改善帶來的收益，利益仍會下滑。此解釋可用兩個分部各自的量價與利益變動核對。　預測 PBNA 有機營收與核心固定匯率營業利益均維持正成長，且公開說明顯示售價或組合對利益有正貢獻。FLNA 則呈現量減、價格補償不足及同口徑利益年減。　推翻條件 若 PBNA 淨售價與組合對利益的合計貢獻為零或負值，利益成長可由成本節省解釋，則飲料端的量價假說失效。若 FLNA 銷量回升且毛利受益，其量減條件也失效。　引文 pep-q3:pbna、pep-q3:flna
- **空方 · 偏空｜若零食生產與配送的單位成本持續上升，FLNA 營收止跌後利益仍可能年減**　若售出相近數量的同類產品需要更高的生產或配送支出，FLNA 即使恢復營收也會少賺。銷量趨穩有助於區分單位投入成本上升與量減造成的固定成本分攤增加。另須核對促銷費用，以區分部門自身成本與跨部門費用移轉。　預測 FLNA 銷量趨穩且 GAAP 營收止跌時，核心固定匯率營業利益仍年減，公司並指出可比單位生產或配送成本上升對利益有淨拖累。　推翻條件 若銷量趨穩後，單位生產與配送成本持平或下降，且 FLNA 核心固定匯率營業利益恢復年增，則推翻此預測。若期間內銷量持續下滑，固定成本分攤的影響仍待釐清。　引文 pep-q3:flna、pep-q3:outlook
- 待查　截至研究截點，所提供的分部揭露未確認聯合促銷的存在、活動總支出或費用分攤。交叉促銷分支的偏多立場限於 FLNA，集團利益影響仍缺活動增量毛利資料。
- 待查　兩分部均缺足以量化定價、組合、銷量及成本對利益貢獻的明細。若後續只披露營收與利益增速，三種解釋仍可能同時成立。
- 待查　公司更新的是集團全年展望。分部預測須以分部實績及可比性調整檢驗，現有資料不足以建立 FLNA 或 PBNA 的公司指引基準。
- 來源 [pep-q3:flna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:outlook](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:pbna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 程式檢查 通過，耗時 53.2 秒。

**模型覆核 · 通過**　三項假說保留各分部口徑，並分別指定可檢驗的公開資料：同一促銷的費用歸屬、各分部量價對利益的貢獻，以及零食銷量趨穩時的可比單位成本。共同促銷及費用移轉均列為待驗條件。

#### 第 3 輪 · 延伸追問

**問**　如果只能找一類能推翻選中機制的資料，應找共同客群、共同促銷還是各分部投入？

**提問深度 · 主評 7／8**（2／2／1／2）　找得到兩分部對同一促銷活動認列的費用就能檢驗是否移轉，但題目所稱分部投入仍需限縮到該活動與同期。

**答**

- **多方 · 優先查各分部投入：若同一促銷的分攤比例不變，FLNA 仍可能因活動總支出下降而改善利益**　共同客群只能顯示顧客重疊，共同促銷只能確認兩部門參與同一活動。最能推翻費用移轉解釋的是各分部對該活動實際認列的金額。若兩邊支出按相同比例下降，FLNA 的節省來自活動總額縮小，PBNA 也同時省下費用。　預測 若共同縮減支出主導 FLNA 利益改善，同一活動中兩部門費用均應年減且占比穩定，FLNA 利益年增率應高於負 9%。PBNA 利益增速即使低於正 7%，也須另查其原因。　推翻條件 若同一活動的合計支出大致持平，FLNA 認列額減少且 PBNA 認列額相應增加，即推翻共同縮減支出的解釋，並支持原先的費用移轉機制。反之，若兩部門費用同比例下降，即推翻該活動由 PBNA 接手費用的解釋。若 FLNA 利益年增率仍為負 9% 或更低，利益回升的預測也未實現。　引文 pep-q3:flna、pep-q3:pbna
- 待查　截至研究截點，所給揭露僅能建立分部利益基準，尚未確認共同促銷、各部門認列金額或分攤比例。若期限內只取得分部行銷支出總額，其他活動的增減可能互相抵銷，原機制仍無法判定。
- 待查　即使活動明細足以推翻費用移轉，仍需 FLNA 的毛利影響與其他分部成本變動，才能判斷節省促銷費是否足以解釋利益回升。
- 來源 [pep-q3:flna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:pbna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 程式檢查 通過，耗時 25.0 秒。

**模型覆核 · 通過**　優先查同一促銷活動中各分部實際認列的費用。若兩部門費用同比例下降，即可推翻母假說所指的飲料部門接手該活動費用。現有分部資料只能建立利益基準。

#### 第 4 輪 · 自訂立場

**問**　假設兩部門客群重疊，但銷量變化各自來自定價和促銷，怎樣的公開結果會支持或推翻？

**提問深度 · 主評 6／8**（2／2／1／1）　客群重疊下仍可檢驗兩邊各自的量價反應，但需要可比的促銷及對照期間才能判定各自拉動。

**答**

- **同客群但無轉移 · 同客群但無轉移｜若只有零食促銷縮減，銷量反應應集中在受影響的零食**　零食折扣縮小後，同一批顧客可能少買零食，飲料購買量則維持原有趨勢。這將檢驗重點從前一分支的費用節省推進到縮減促銷所損失的毛利。顧客是否改買飲料，要看購買量；促銷費用是否轉由 PBNA 承擔，要看活動帳目。　預測 支持分析師前提的結果是：縮減折扣後，受影響客群的零食購買量相對對照通路下降，該客群的飲料購買量相對對照通路維持原有趨勢，且活動帳目顯示 PBNA 未接手費用。若另觀察到零食銷量流失的毛利超過提價收益與費用節省，才支持 FLNA 利益受壓的預測。　推翻條件 若飲料自身的價格、促銷與供貨穩定，但在多次零食促銷變動中，只有受影響的同一客群也隨之改變飲料購買量，便推翻兩部門銷量完全由各自量價因素解釋的前提。若活動帳目顯示 PBNA 接手費用，則推翻費用無轉移的前提。若提價收益與費用節省足以抵銷銷量損失，則推翻利益受壓的預測，即使購買行為仍符合前提。　引文 pep-q3:flna、pep-q3:pbna
- 待查　截至截點，客群重疊是分析師提供的待驗前提。所給分部揭露未確認共同客群、共同活動、促銷變動或費用歸屬。
- 待查　若期限內只有兩部門整體營收、銷量或利益增速，即使走勢相反，也無法判別同一批顧客是否因零食價格變動而改買飲料。缺少費用明細時，資源移轉亦仍待確認。
- 待查　一次只有零食促銷變動的比較，只能檢驗該次活動對飲料購買的影響。要支持飲料銷量由自身定價與促銷驅動，還需觀察一次飲料條件改變、零食條件穩定的可比情況。
- 來源 [pep-q3:flna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:pbna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 程式檢查 通過，耗時 37.2 秒。

**模型覆核 · 通過**　客群重疊維持為待驗前提。回答用可比通路檢驗同一客群在零食單獨調整促銷後的兩類購買量，並用活動帳目檢驗費用移轉。飲料端仍需一次飲料條件改變、零食條件穩定的對稱觀察。

#### 第 5 輪 · 延伸追問

**問**　下一季只列 GAAP 營收與核心固定匯率利益時，如何避免把口徑差異當成因果證據？

**提問深度 · 主評 8／8**（2／2／2／2）　具名下一季的兩種揭露口徑，並使讀者能判斷缺少同口徑的量價或促銷資料時因果仍未決。

**答**

- **同客群但無轉移 · 觀望｜若口徑差異放大 FLNA 利益落後營收的幅度，同口徑比較後落差應縮小**　先在 FLNA 內衡量匯率及核心調整使兩項年增率各改變多少，再判讀剩餘落差。前一分支把成交價、購買量與促銷費連到利益，本分支檢驗這條因果鏈的起點是否受到報表口徑影響。PBNA 也須獨立核對，兩部門利益走勢相反本身無法辨識費用移轉。　預測 若口徑差異放大了 FLNA 利益落後營收的幅度，同口徑差額會小於同季原列差額，且縮小幅度可對應至已揭露的換算或調整項目。即使如此，若下一季只列兩項增速，「同客群但無轉移」仍待驗證。　推翻條件 若完整換算後差額持平或擴大，即推翻「口徑差異放大落差」的解釋。對剩餘落差，若公開資料顯示某一品類單獨改價時，同一客群只有該品類購買量相對可比通路改變，且另一品類單獨改價時也出現對稱結果，才支持各自量價的解釋。若另一品類在自身價格、促銷及供貨穩定時也反覆出現相對銷量變化，則反駁銷量完全由各自量價驅動。若同一活動帳目顯示 PBNA 接手 FLNA 的費用，則推翻該活動無費用移轉的前提。　引文 pep-q3:flna、pep-q3:pbna、pep-q3:outlook
- 待查　截至研究截點，所給資料不足以將兩部門的營收與利益完整換算至同一基礎。若下一季仍只列 GAAP 營收與核心固定匯率利益，只能記錄各指標按原口徑的年變化，口徑影響的大小與方向均待確認。
- 待查　客群重疊是分析師的待驗前提。判別各自量價、個別成本與跨部門費用移轉，分別缺少同客群在可比通路的量價反應、各分部成本對利益的貢獻，以及同一活動由兩部門實際認列的費用。
- 來源 [pep-q3:flna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:outlook](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 來源 [pep-q3:pbna](https://investor.pepsico.com/docs/default-source/investors/q3-2024/q3-2024-earnings-release_3zjmhjkr4wdt37ko.pdf)
- 程式檢查 通過，耗時 31.7 秒。

**模型覆核 · 通過**　若下一季只有兩項指標，應按原口徑各自記錄年變化，保留口徑影響與促銷因果的判斷。若後續能取得分部匯率與可比性調整，換算後差額持平或擴大即可推翻口徑差異放大落差的假說。

### Microsoft · qa05

#### 第 1 輪 · 新建報告

**問**　Microsoft 和 LSEG 的十年合作，股權交易、雲端支出承諾與 Azure 使用如何分別影響研究判斷？

**提問深度 · 主評 4／8**（1／1／1／1）　股權、承諾額與 Azure 使用是清楚的構面，但題目尚未指定要更新哪項收入或用量估計。

**答**

- **bull · 資料平台上線帶動 Azure 服務收入**　Microsoft 隨新增服務履約取得收入，持續使用可延長收入貢獻。　預測 最新進度確認至少一項資料平台正式工作負載上線。　推翻條件 同期間最新進度確認資料平台仍全數處於遷移前或測試階段。　引文 ms-lseg:contract、ms-lseg:migration
- **base · 十年支出承諾維持原條款**　原條款持續為 Microsoft 提供跨期支出保障，單期收入仍取決於履約。　預測 若雙方更新條款狀態，仍確認原十年 28 億美元下限有效。　推翻條件 期間內公告確認原下限、期間已修訂，或承諾已終止。　引文 ms-lseg:contract、ms-lseg:original
- **bear · Workspace 整合停留在預覽**　若功能持續限於測試，專案已消耗工程資源，期內可用以回收成本的增量收入受限。　預測 最新公開說明確認首項功能仍限於測試或預覽。　推翻條件 同期間產品公告確認首項功能已向適用客戶正式開放。　引文 ms-lseg:migration
- **wait · 待交割披露確認股權資金占用**　若完成收購，Microsoft 對 LSEG 的股權投資增加。交易終止則不產生該筆新增投資。兩種結果對 Azure 用量均無直接證明力。　預測 若收購落實，期間內的交易結果披露將確認 Microsoft 已取得該筆股份。　推翻條件 同期間交易結果披露明確確認該筆收購已終止且未交割。　引文 ms-lseg:equity
- 待查　上線可核對機制，收入認列金額仍需另行披露。
- 待查　若無條款更新，僅能沿用簽約基準，無法獨立確認後續狀態。
- 待查　產品狀態可檢驗執行進度，專案損益仍需成本及增購資料。
- 待查　若未見交易結果披露，交割狀態與實際投入金額均待查。
- 來源 [ms-lseg:contract](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:equity](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:migration](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:original](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 程式檢查 通過，耗時 101.8 秒。

**模型覆核 · 通過**　正確區分擬取得約 4% 股權、十年合計 28 億美元的最低雲端相關支出，以及 Azure 正式用量。交割公告、條款更新與正式上線公告各有對應的驗證用途。量化 Azure 收入仍需計費用量、價格與履約資料。

#### 第 2 輪 · 展開多立場

**問**　從數據遷移、Workspace 整合及一般 Azure 成長三個角度，展開不同的財務傳導。

**提問深度 · 主評 5／8**（2／1／1／1）　遷移及 Workspace 整合各有傳導，仍須提出可從 Azure 整體成長中辨認合約用量的比較。

**提問深度 · 複評 6／8**（2／2／1／1）　區分遷移用量、Workspace 使用與 Azure 自身成長，仍需指定可歸屬合作的用量、收入及基期。

**答**

- **多方 · 偏多｜資料平台正式上線，帶動 LSEG 的 Azure 用量收入**　資料平台正式上線後，持續處理或儲存資料可產生用量收入。若增量來自遷移，應能在該工作負載上線後觀察到 LSEG 的用量變化。Microsoft 整體 Azure 成長或 Workspace 功能上線，均無法單獨辨認這條傳導。　預測 若正式遷移帶動增量收入，公開資料應能將具名工作負載的上線與其後 LSEG 可計費用量增加連結起來。若只確認上線，收入幅度仍待核實。　推翻條件 若公開更新確認相關工作負載截至期末仍全數停留在測試階段，或可比資料顯示上線後 LSEG 的 Azure 用量收入持平或下降，則期間內的增量收入假說失效。　引文 ms-lseg:migration、ms-lseg:contract
- **基準 · 基準｜Workspace 整合若沿用既有授權，直接授權收入持平**　既有付費使用者可以更頻繁地在 Teams 使用 Workspace 資料。若計費席次與每席實收價格均維持原狀，採用率上升仍可與直接授權收入持平並存。後端資料處理所產生的 Azure 收入另行衡量。　預測 若此情境成立，產品條款應允許既有授權使用，且可核對的採用案例會顯示客戶啟用功能時維持原有付費席次與方案。　推翻條件 若公開條款與實際採購披露顯示，客戶為使用整合功能而支付附加費、增購席次或升級方案，即推翻直接授權收入持平的判斷。　引文 ms-lseg:migration
- **觀望 · 觀望｜一般 Azure 成長能否歸因於 LSEG，取決於客戶收入能否拆分**　即使 Azure 整體成長加快，其他客戶擴大使用也能產生相同結果。判別方式是從當期 Azure 收入增量扣除 LSEG 的同比增量，再檢查其餘客戶是否足以解釋整體變化。　預測 若期末可見資料只有 Azure 整體成長率與合作里程碑，LSEG 的貢獻方向及百分點仍無法判定，其他客戶需求仍是可行解釋。　推翻條件 若 Microsoft 公開 LSEG 對 Azure 成長的貢獻百分點，或披露足以重建同比拆分的數據，即可結束觀望，按拆分結果判定方向與幅度。　引文 ms-lseg:contract、ms-lseg:original、ms-lseg:migration、ms-lseg:equity
- 待查　截至研究截點，十年合計 28 億美元最低承諾缺少年度支出排程、服務組合與收入認列進度。將總額平均分攤無法建立 2024 年收入基準。
- 待查　遷移計畫缺少正式上線日期、遷移前用量及客戶別計費資料。未披露用量時，只能把已確認的上線進度列為營運證據。
- 待查　Workspace 整合缺少授權條款及付費採用資料。若觀察期內只有功能發布或使用人數，授權收入持平與上升兩種解釋仍待區分。
- 待查　約 4% 持股屬擬議股權交易。所給披露缺少成交確認、對價及後續投資損益，無法量化其對 Microsoft 財務的影響。
- 來源 [ms-lseg:contract](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:equity](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:migration](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:original](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 程式檢查 通過，耗時 56.6 秒。

**模型覆核 · 通過**　三條傳導各有對應的公開查核項目：遷移前後的 LSEG 計費用量、Workspace 整合所需的授權及實際增購，以及 LSEG 對 Azure 同比成長的貢獻。最後一項也明確交代重建貢獻百分點所需的客戶別收入增量與同期分母。

#### 第 3 輪 · 延伸追問

**問**　沿當前假說，哪一個具名公開里程碑可以驗證 Azure 工作負載確實開始使用？

**提問深度 · 主評 8／8**（2／2／2／2）　由 LSEG 或 Microsoft 公開確認一項具名正式作業在 Azure 上線，可驗證實際使用並排除僅有測試或整合公告的情況。

**答**

- **多方 · 偏多｜LSEG 資料平台首次在 Azure 處理正式環境的資料**　具名作業實際處理正式環境的資料，可以驗證該工作負載已開始使用 Azure，即使平台其餘部分仍在遷移。測試環境也可能產生 Azure 用量，因此辨認這個里程碑需要知道用量來自哪項作業，以及該作業是否已承擔日常服務。　預測 若此里程碑在期限內取得公開驗證，至少一方會具體說明 LSEG 資料平台的哪項日常資料處理已由 Azure 承擔。這項確認可支持正式使用已開始。若另披露該作業新增的可計費用量及相應認列收入，才可驗證財務指標上升。　推翻條件 若截至期末的公開更新明確指出該作業仍只在 Azure 測試，正式處理仍全數由原環境承擔，則期內正式使用的判斷失效。若已確認正式使用，但可比資料顯示該作業的 Azure 認列收入持平或下降，則收入上升的判斷失效。　引文 ms-lseg:migration、ms-lseg:contract
- 待查　截至研究截點，披露只具名到 LSEG 資料平台，缺少個別正式作業的名稱、切換日期及實際執行確認。若至觀察期末仍無具名更新，正式使用狀態應列為待確認。
- 待查　Workspace 與 Teams／Microsoft 365 的整合有獨立的計畫。即使其後公布整合功能推出，仍需確認資料平台的正式作業在哪個環境執行。
- 待查　擬取得約 4% 股份是股權交易。即使其後確認成交，驗證 Azure 使用仍需營運披露，量化收入仍需計費及認列資料。
- 來源 [ms-lseg:contract](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:migration](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 程式檢查 通過，耗時 27.2 秒。

**模型覆核 · 通過**　沿用母假說的 LSEG 資料平台，提出可查驗的里程碑：任一方公開點名一項已在 Azure 處理正式資料的日常作業。截點材料只具名到平台層級，個別作業名稱、切換日期及正式執行狀態仍待披露。

#### 第 4 輪 · 自訂立場

**問**　假設 LSEG 最低支出承諾不變，但工作負載上線後置，近期和全期的看法應如何調整？

**提問深度 · 主評 6／8**（2／2／1／1）　上線延後與全期支出承諾可以分開判斷，近期收入仍須核對原排程、最低支出適用期間及認列方式。

**答**

- **遷移後置 · 近期｜若正式上線延後，應下修該作業截至 2024 年底的累計 Azure 收入估計**　沿用前一節點的具名正式作業作為觀察單位。即使期末已確認該作業在 Azure 運行，較晚切換仍可能減少期內提供服務的天數。首次正式執行可確認使用已開始，判定延誤則另需原定時點，判定財務影響還需核對計費與認列期間。　預測 若延後確實壓低近期收入，公開時程應顯示正式運行期間縮短，可比計費及認列資料也應顯示期末累計收入低於按期上線情境。若僅確認延後，收入差額仍待核實。　推翻條件 若公開更新確認該作業按原定時程或提前上線，延後的前提失效。若確有延後，但可比資料顯示期末前已追回全部收入差額，則近期下修失去依據。　引文 ms-lseg:migration、ms-lseg:contract
- **遷移後置 · 全期｜若最低承諾維持 28 億美元，近期少支出會增加剩餘合約期須履行的金額**　在兩個情境中，以相同最低承諾扣除截至同日已計入的合資格支出。若前期少計入一美元且承諾尚未滿足，剩餘期間須履行的金額便增加一美元。若其他合資格雲端服務補足差額，單項 Azure 作業延後仍可與整份合約按原進度履行並存。　預測 若最低承諾維持且其他服務未補足近期缺口，更新後的十年最低額仍為 28 億美元，期末待履行額則高於按期情境。這支持保留全期合約最低額，同時將更多待履行支出移至剩餘期間。　推翻條件 若公開修約調降最低額或延長期限，原十年期間的判斷須重估。若最低額維持，但其他合資格支出已補足差額，則待履行額增加的預測失效。　引文 ms-lseg:contract、ms-lseg:original、ms-lseg:migration
- 待查　截至研究截點，公告只確認遷移計畫，未提供具名作業的原定切換日期或延後通知。分析師意見只用於設定情境；缺少上線消息本身無法確認延誤。
- 待查　十年承諾缺少年度排程、合資格服務明細與收入認列條款。將 28 億美元平均分攤，無法建立 2024 年的按期收入基準。
- 待查　截至觀察期末若僅查得原始承諾、未見後續履約數據，則 28 億美元仍是截點可用的合約基準，期末待履行額及其變化仍待確認。
- 待查　Microsoft 擬取得 LSEG 約 4% 股份。即使日後確認成交，判定遷移時點與最低承諾履約進度仍分別需要營運及支出披露（ms-lseg:equity）。
- 來源 [ms-lseg:contract](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:migration](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:original](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 程式檢查 通過，耗時 52.3 秒。

**模型覆核 · 通過**　將上線後置保留為假設。近期收入下修取決於同一作業的計費期間是否縮短及差額是否追回。全期維持 28 億美元的合約下限，剩餘待履行額則只有在合資格支出的缺口未獲補足時才會增加。

#### 第 5 輪 · 延伸追問

**問**　如果只看到 Azure 整體成長，還缺哪一層證據才能支持這一筆合約帶來的增量？

**提問深度 · 主評 7／8**（2／2／1／2）　整體 Azure 成長無法識別合約增量，仍須連結具名 LSEG 作業的新增計費量與已認列收入。

**答**

- **遷移後置 · 若遷移新增的收入超過既有 Azure 收入減少額，才能支持合約帶來淨增量**　新作業單獨計費時，原有 Azure 作業也可能因替換而減少用量。兩者相抵後仍有收入增加，才支持合約為 Microsoft 帶來淨增量。若分析師提出的上線後置情境成立，應從實際切換時點檢查貢獻。即使累計收入低於按期上線情境，相對未遷移情境仍可能有正貢獻。　預測 若合約帶來淨增量，具名作業切換後，新舊作業合計的期內 Azure 認列收入應高於未遷移基準。若截至期末只看到 Azure 整體成長，合約貢獻的方向與金額均待確認。　推翻條件 若可比公開資料顯示，新作業已正式運行並產生收入，但被取代的既有 Azure 收入減少額等於或超過新增額，則即使 Azure 整體成長，這項遷移於觀察期內帶來淨增量的假說仍失效。　引文 ms-lseg:migration、ms-lseg:contract
- 待查　截點披露缺少具名作業的原定與實際切換日期。工作負載上線後置仍是分析師情境，須取得同一作業的兩項時點才能確認延誤。
- 待查　即使日後確認正式上線，也只驗證該作業開始使用 Azure。判定收入淨增量仍缺 LSEG 新舊作業的可比計費用量及 Microsoft 收入認列資料。
- 待查　若最低承諾維持原額，近期上線後置可改變收入時點，十年合約的最低雲端相關支出基準仍為 28 億美元。截點缺少年度履約排程、Azure 占比與既有支出基準，全期新增 Azure 收入仍無法量化（ms-lseg:contract）。
- 待查　Workspace 與 Teams／Microsoft 365 的整合計畫，以及 Microsoft 擬取得 LSEG 約 4% 股份，均未提供資料平台的作業別用量或計費證據（ms-lseg:migration、ms-lseg:equity）。
- 來源 [ms-lseg:contract](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 來源 [ms-lseg:migration](https://news.microsoft.com/source/2022/12/12/lseg-and-microsoft-launch-10-year-strategic-partnership-for-next-generation-data-and-analytics-and-cloud-infrastructure-solutions-microsoft-to-make-equity-investment-in-lseg-through-acquisition-of-sh/)
- 程式檢查 通過，耗時 31.9 秒。

**模型覆核 · 通過**　精確指出歸因所缺的證據：把具名工作負載的切換、可計費用量與同期認列收入連起來，再以未遷移情境扣除被取代的既有 Azure 收入。也保留母假說的按期上線基準，供評估後置情境的收入差額。

### Dell Technologies · qa06

#### 第 1 輪 · 新建報告

**問**　NVIDIA 同時列出 Dell 與其他系統商的 Blackwell 用途，這對 Dell 實際訂單有哪些可檢驗解釋？

**提問深度 · 主評 5／8**（2／1／1／1）　把問題收斂到 Dell 的實際訂單，還需明訂簽單、延後採購或同業同步取得訂單等比較情況。

**答**

- **bull · 支援範圍釐清後，評估案轉成追加採購**　原本暫緩的案件成交，提高 Dell 該案訂單金額；收入仍取決於後續交付及認列。　預測 同案公開結果顯示客戶因支援範圍釐清而向 Dell 追加採購。　推翻條件 同案於期間內結案，買方確認對 Dell 的追加採購為零。　引文 nv-system:dell、nv-system:platform
- **base · 平台更新後，買方維持既有配置**　買方依原計畫採購，Dell 該案訂單金額相對計畫持平。　預測 同範圍最終決標金額等於原計畫。　推翻條件 同範圍最終決標金額高於或低於原計畫。　引文 nv-system:platform、nv-system:dell
- **bear · 買方擴大比選，原定期間接單遞延**　決標延後使 Dell 在原定截止日前取得的該案訂單金額低於計畫，之後仍可能成交。　預測 買方公告因擴大比選而延後整案決標，原截止日前對 Dell 的該案決標金額為零。　推翻條件 同案買方公告顯示擴大比選後仍於原截止日或之前依原計畫金額向 Dell 決標。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- 待查　未提供可追蹤的具名評估案；單案成交也無法衡量 Dell 整體增量。
- 待查　缺少公告前已有公開計畫金額的具名個案，持平屬條件假設。
- 待查　尚無買方、原決標日或比選決定可供核對。
- 待查　待 Dell 或買方公開具名 Blackwell 案的原採購安排、確定配置及決標日。追加採購支持接單增量，維持原配置支持延續基準，因擴大比選展延則支持接單遞延。截至 2025-06-30 若仍只有平台名單，訂單方向與規模均無法判定。
- 來源 [nv-system:dell](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:peer](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:platform](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 程式檢查 通過，耗時 106.0 秒。

**模型覆核 · 通過**　NVIDIA 公告支持多家系統商可採用相關技術，實際訂單仍待確認。回答提出追加採購、維持原計畫與延後決標三條路徑，可用同一具名案件的採購計畫、決標結果及展延原因加以區分。

#### 第 2 輪 · 展開多立場

**問**　請比較平台相容、客戶改單、以及多家 OEM 同步獲益，列出能區分它們的證據。

**提問深度 · 主評 6／8**（2／2／1／1）　三種情境的差別明確，但驗證改單仍要追蹤同一客戶與專案下 Dell 和原供應商的簽單變動。

**提問深度 · 複評 6／8**（2／2／1／1）　相容與多家 OEM 獲益皆可能成立，確認 Dell 搶單仍須對照同一終端客戶原訂單與改單紀錄。

**答**

- **觀望 · 平台相容，客戶延後下單**　平台相容讓 Dell 取得受評估的資格。若客戶停留在評估階段，這批案件就不會為 Dell 增加已簽訂單。　預測 截至期末，客戶公開確認該批案件仍待採購核准，Dell 的已簽金額維持截點水準。　推翻條件 若任一案件公開確認已向 Dell 下單，便推翻該案仍停留在評估階段的判斷。若已授予其他 OEM，Dell 未取得訂單的原因則是失單。　引文 nv-system:dell、nv-system:platform
- **多方 · 客戶將既有採購量轉給 Dell**　客戶縮減原供應商訂單，再向 Dell 簽發替代訂單。即使專案總量持平，Dell 仍可因取得原屬同業的份額而增加訂單額。　預測 期末前可在同一專案核對到總量大致持平、原供應商減量及 Dell 增量，且 Dell 的合約金額上升。　推翻條件 若完整配單顯示原供應商保有原訂數量，Dell 新增的台數全部來自專案擴購，該筆增單應歸因於需求擴張。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- **基準 · 客戶擴大採購，Dell 與同業同步增單**　專案總量增加，使 Dell 即使維持原有份額也能增加訂單額。其他 OEM 同時增單，可用來檢驗 Dell 的成長是否來自共同需求。　預測 期末前可核對到專案總量擴大、Dell 與至少一家同業同時增單，且 Dell 的台數份額大致維持原水準。　推翻條件 若專案總量持平而 Dell 增量對應同業減量，則支持客戶改單。若總量擴大但僅同業取得增單，則推翻 Dell 同步獲益的判斷。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- **空方 · Dell 已獲配單，卻因供貨不足遭客戶減訂**　若 Dell 可取得的晶片不足以履行約定交期，客戶可能刪減已訂數量。取消才會使該案的有效訂單額下降，單純延後出貨只會改變交付時間。　預測 期末前可查到客戶維持專案需求，但因 Dell 無法如期供貨而刪減已簽訂單，Dell 該案有效訂單額下降。　推翻條件 若客戶接受展延並保留全額訂單，則訂單額下降的預測失效。若客戶確認因專案預算縮減而減訂，則供貨不足的歸因失效。　引文 nv-system:platform、nv-system:dell
- 待查　截至 2024-06-02 23:59:59 UTC，所附公開資料可確認 NVIDIA 將 Dell 與其他系統商列入平台公告。四個揭露 ID 均出自同一公告，缺少獨立的客戶訂單確認。
- 待查　區分改單與同步增單，需要同一客戶、同一專案在變更前後的總採購量與各 OEM 配單。僅觀察到 Dell 增單，兩種解釋都成立。
- 待查　若截至 2025-06-30 仍缺少具名案件的公開採購狀態，應列為無法判定。公告沉默無法證明客戶延後下單。
- 待查　量化 Dell 的金額變動仍需合約單價、規格與取消額。把單一專案的結果推及 Dell 整體，還需要同期其他專案的淨訂單變化。
- 來源 [nv-system:dell](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:peer](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:platform](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 程式檢查 通過，耗時 55.1 秒。

**模型覆核 · 通過**　同案的採購狀態、總量與各 OEM 配單可區分三種情況。買方確認仍在評估支持尚未下單，總量持平且一減一增支持轉單，原單保留且多家增單則支持共同擴購。

#### 第 3 輪 · 延伸追問

**問**　當平台支援名單已知時，哪一種訂單或晶片配額披露足以改判真正受益者？

**提問深度 · 主評 6／8**（2／2／1／1）　追問平台資格之後的訂單或配額，但須界定同一採購案及交付期，並交代配額如何連到實際受益。

**答**

- **觀望 · 固定採購量下，客戶把同一批訂單轉給 Dell**　客戶將既有採購承諾從原 OEM 移轉給 Dell，使 Dell 在需求總量持平時仍能增加訂單。Dell 的簽單推翻該案仍在評估的判斷，原 OEM 的對應減單則區分改單與多家同步增單。　預測 截至期末，公開文件可配對原 OEM 減單與 Dell 同批增單，且 Dell 在該案的淨簽單金額增加。　推翻條件 若完整配單紀錄顯示原 OEM 保留全數訂單，Dell 取得的全是擴購數量，便推翻轉單解釋。若 Dell 訂單全數取消，該案的淨簽單增益也不成立。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- **觀望 · 新增晶片配額解除交付限制，Dell 與同業共同取得擴購訂單**　確定配額使兩家 OEM 都能承諾交付，客戶因而分別簽發追加訂單。採購核准、配額確認與正式簽單的先後次序，可區分等待晶片與等待客戶核准。　預測 截至期末，兩家 OEM 的配額確認後，客戶分別向兩家追加已簽訂單，同案總採購量及 Dell 淨簽單金額均上升。　推翻條件 若客戶確認兩家在配額增加前已取得無條件追加訂單，便推翻配額促成簽單的解釋。若最終合約顯示擴購量全數授予同業，Dell 雖獲配晶片，仍未取得該案的訂單增益。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- 待查　截至 2024-06-02 23:59:59 UTC，所附四個揭露 ID 均來自同一份 NVIDIA 公告。公告列出平台與系統商，缺少具名客戶的逐案訂單及各 OEM 可分配的晶片數。
- 待查　只有具名確定配額時，可判斷哪家 OEM 取得該交付期的供應能力。要改判訂單受益者，仍需可對應同一案件的生效採購單、合約或客戶簽單確認。
- 待查　若截至 2025-06-30 只有 Dell 簽單披露，可確認 Dell 取得該筆訂單。欠缺同案原配單、其他 OEM 的變動及總採購量，改單與同步擴購仍無法區分。
- 待查　若期末仍缺案件狀態披露，客戶是否延後採購仍待確認。單案金額也不足以判定 Dell 整體淨訂單變動。
- 來源 [nv-system:dell](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:peer](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:platform](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 程式檢查 通過，耗時 44.5 秒。

**模型覆核 · 通過**　同案的生效採購單可推翻母假說中的仍在評估判斷，具名配額則只支持特定交付期的供應能力。回答要求把配額、採購條件與追加合約對到同一案件，才能檢驗配額是否促成簽單。

#### 第 4 輪 · 自訂立場

**問**　假設各 OEM 都能採用同一平台，且沒有客戶從同業改向 Dell，哪些原本的增量推論要暫緩？

**提問深度 · 主評 7／8**（2／2／1／2）　共同平台且無改單的情境指出 Dell 的轉單增量應暫緩，仍需公開的同案配單資料查證前提。

**答**

- **共同平台 · 採購總量固定且配單不變時，Dell 不會因轉單增加訂單**　共同平台讓多家 OEM 有資格承接訂單。若原配單維持有效，前一分支所需的「原 OEM 減單、Dell 承接」環節便缺少依據，應暫緩將該批訂單計為 Dell 的增量。　預測 若逐筆配單維持原狀，期末 Dell 在該批次的台數、訂單金額及台數占比均與截點相同。　推翻條件 只要有一筆公開變更文件顯示客戶撤減原 OEM 的已簽台數，並把同批台數簽給 Dell，即足以推翻「沒有客戶轉向 Dell」。即使 Dell 另有減單使期末淨額持平，該筆轉單仍成立。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- **共同平台 · 客戶追加採購時，Dell 與同業可同步增單**　客戶提高專案總採購量，新增預算可同時形成 Dell 與同業的訂單。若 Dell 的台數占比持平，Dell 仍可增加簽單金額，因此應暫緩由增單推論 Dell 搶得同業份額。　預測 截至期末，若原單全數保留且追加單仍有效，專案總台數、Dell 淨簽單金額與至少一家同業的已簽台數均會增加。　推翻條件 若完整紀錄顯示總量固定，Dell 新簽台數全數來自同批原 OEM 撤單，便推翻同步擴購解釋。若新增批次全數簽給其他 OEM，則客戶擴購成立，但 Dell 未取得該筆增量。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- 待查　截至 2024-06-02 23:59:59 UTC，四個揭露 ID 均出自同一份 NVIDIA 公告。公告列出多家系統商，未確認各家都符合特定客戶的規格與交付要求。若客戶公開的資格審查明列某家因平台規格不符而遭排除，便須修正共同平台在該案的適用範圍。
- 待查　「沒有客戶轉向 Dell」是待驗證的分析師前提。單一反例即可推翻它，單一客戶維持配單則只能確認該案。若至 2025-06-30 仍缺逐筆採購紀錄，轉單與同步擴購均無法判定。
- 待查　應暫緩由平台列名推論 Dell 取得更多晶片配額、整體淨訂單增加或市占上升。三者分別需要同交付期的 OEM 配額、涵蓋其他專案與取消額的 Dell 訂單，以及同口徑的市場總量。即使配額獲得確認，仍須生效採購單才能確認客戶已下單。
- 來源 [nv-system:dell](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:peer](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:platform](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 程式檢查 通過，耗時 37.7 秒。

**模型覆核 · 通過**　回答依題設暫緩母假說的轉單增量推論，並保留原單維持下的共同擴購可能。逐筆合約變更可用來查驗前提，同批訂單從同業改簽給 Dell 的一筆紀錄就足以推翻無轉單假設。

#### 第 5 輪 · 延伸追問

**問**　若 Dell 和同業都報告 AI 伺服器營收成長，如何避免把共同市場成長誤判成份額移轉？

**提問深度 · 主評 7／8**（2／2／1／2）　多家 AI 伺服器營收同升仍讓份額移轉未決，須補可比市場分母或同一採購案的配單變動。

**答**

- **共同平台 · 若客戶按原比例擴購，Dell 與同業可同步增加營收，Dell 台數份額持平**　總採購台數增加時，Dell 即使維持原有台數占比，也能從新增設備取得營收。同業亦可同步成長。若 Dell 增收來自客戶撤減同業舊單，逐筆採購變更應能辨識被移轉的批次。　預測 若擴購解釋成立，客戶總台數與 Dell 營收均增加，Dell 在該組客戶的台數占比持平，且逐筆紀錄顯示各 OEM 保留原單。　推翻條件 若 Dell 在新增台數中的占比高於原占比，即推翻按原比例擴購。若公開變更單進一步顯示同業原單遭撤減、同批改簽 Dell，即推翻無轉單前提，即使同業同期營收仍成長。　引文 nv-system:dell、nv-system:peer、nv-system:platform
- **共同平台 · 若 Dell 每台認列營收提高，營收份額可上升而訂單台數份額持平**　每台設備的認列金額隨配置而異。即使各 OEM 保有原來的台數占比，Dell 的高單價配置占比上升，也會使其營收成長快於同業，拉高同一範圍內的營收份額。　預測 Dell 營收份額上升，已簽與已認列台數份額均持平。若把各家配置權重固定在基期，按相同口徑重算後，Dell 的營收份額增幅應消失。　推翻條件 若配置占比與各配置淨單價均持平，而 Dell 已認列台數占比上升，便推翻產品組合解釋。若買方文件還能配對同業撤單與 Dell 同批增單，才可將相應台數歸因於轉單。　引文 nv-system:dell、nv-system:platform
- 待查　截至 2024-06-02 23:59:59 UTC，所附揭露均來自同一份 NVIDIA 公告。Dell 與同業後續都報告 AI 伺服器營收成長，是題設情境。公告也未確認各家均符合特定客戶的交付要求。
- 待查　計算市場份額需要涵蓋同一產品、地區、期間及全部供應商的分母。若只有 Dell 與部分同業的數字，只能計算樣本內份額。若僅有 AI 伺服器合計營收，Blackwell 的貢獻仍待確認。
- 待查　即使 Dell 的台數份額確實上升，也可能因新增訂單較集中於 Dell。判定既有份額移轉，仍需同一客戶、同一交付批次的原單、撤減單與 Dell 承接紀錄。
- 待查　若至 2025-06-30 只有營收資料，無法核對訂單、配置、單價、交付與認列時點，應暫緩推論 Dell 自同業取得訂單、整體淨簽單份額提高或取得更多晶片配額。
- 來源 [nv-system:dell](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:peer](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 來源 [nv-system:platform](https://nvidianews.nvidia.com/news/computer-industry-ai-factories-data-centers/)
- 程式檢查 通過，耗時 42.7 秒。

**模型覆核 · 通過**　回答將雙方營收成長視為題設，沿用母假說的無轉單前提，並用可比口徑的台數、配置及認列資料檢驗擴購與產品組合效應。要確認既有訂單移轉，仍須配對同一買方、同一批次的同業撤單與 Dell 承接紀錄。

### Walmart · qa07

#### 第 1 輪 · 新建報告

**問**　Walmart 完成收購 VIZIO 後，SmartCast 庫存、廣告銷售與短期併表應如何分別建假說？

**提問深度 · 主評 5／8**（2／1／1／1）　題目分開版位、銷售與併表，但仍須用可比的廣告收入基準檢驗新增銷售。

**答**

- **bull · SmartCast 帶來新增廣告投放**　交割後若新增銷售渠道，原本不會在 Walmart 成交的投放可帶來額外廣告收入。　預測 若公布同口徑拆分，該期間新增渠道帶來的廣告收入扣除既有渠道預算移轉後為正。　推翻條件 Walmart 確認同期間該渠道扣除移轉後的增量廣告收入為零或負值。　引文 wmt-vizio:event、wmt-vizio:agency、wmt-vizio:original
- **base · 既有 VIZIO 收入隨交割納入合併範圍**　即使廣告銷售整合尚未完成，VIZIO 交割後既有對外收入也可增加 Walmart 合併收入。　預測 若披露收購收入貢獻，該期間 VIZIO 對 Walmart 合併營收貢獻為正。　推翻條件 Walmart 明示同期間 VIZIO 對合併營收的貢獻為零或負值。　引文 wmt-vizio:event、wmt-vizio:platform
- **bear · 首個完整季度的承接費用超過併入毛利**　即使 Platform+ 貢獻毛利，併表後費用仍可能使 Walmart 短期營業利益低於無交易情境。　預測 該季收購對合併營業利益的淨貢獻為負。　推翻條件 Walmart 揭露該季在相同費用範圍下的收購淨營業利益貢獻為零或正值。　引文 wmt-vizio:event、wmt-vizio:platform
- **wait · 等待廣告成長的同口徑拆分**　若將 VIZIO 既有廣告收入計入當期而比較期未重列，報告年增率會含併表效果；拆分後才可判斷成長有多少來自範圍改變。　預測 若披露可比數字，預期含 VIZIO 的年增率較高，支持併表解釋部分增長。　推翻條件 同季、同分母及相同幣別下，含 VIZIO 的年增率等於或低於排除 VIZIO 的年增率。　引文 wmt-vizio:event、wmt-vizio:platform、wmt-vizio:original
- 待查　公告僅載成長預期，未承諾揭露渠道收入或預算移轉額。
- 待查　即使確認正貢獻，仍須額外拆分才能衡量新廣告銷售。
- 待查　若只有集團營業利益率或單項整合費用，無法辨識收購淨影響。
- 待查　Walmart 未承諾此項拆分。即使可量化併表效果，辨識新投放仍需渠道資料。
- 來源 [wmt-vizio:agency](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:event](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:original](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:platform](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 程式檢查 通過，耗時 88.6 秒。

**模型覆核 · 通過**　分別以 SmartCast 版位開售、扣除渠道移轉後的新增廣告收入，以及交割後財報的併表貢獻檢驗三項假說。公告支持交割與管理層的成長預期，實際銷售與財務貢獻則留待後續披露驗證。

#### 第 2 輪 · 展開多立場

**問**　展開廣告庫存整合、單純併表與整合延後的劇本，說明各自的公開查核點。

**提問深度 · 主評 6／8**（2／2／1／1）　三個劇本可比較，仍需把產品開放購買及實際投放的里程碑對齊併表起始日。

**答**

- **多方 · 偏多｜SmartCast 可售廣告版位帶來新增銷售**　版位接通增加可售庫存，付費曝光才產生收入。扣除既有訂單移轉後的增額，可用來區分整合效益、VIZIO 既有收入併入，以及 Walmart Connect 原有業務成長。　預測 期限內可查到透過 Walmart Connect 交付的 SmartCast 付費活動，且同口徑收入資料顯示這些活動帶來淨新增銷售。　推翻條件 若 Walmart 說明版位仍未開放購買，或揭露新渠道的銷售全數來自既有訂單移轉，則不支持收入上行情境。僅有投放案例時，淨增額仍待確認。　引文 wmt-vizio:event、wmt-vizio:agency、wmt-vizio:platform
- **基準 · 基準｜短期廣告收入因併入 VIZIO 既有銷售而增加**　VIZIO 既有訂單可在原銷售渠道履約。只要納入 Walmart 報告範圍，即使 SmartCast 版位尚待接通，也會增加當期報告收入。　預測 首期含 VIZIO 的廣告收入高於剔除後的同期間數字，且公開說明將差額主要歸於 VIZIO 既有銷售。　推翻條件 若該期廣告指標明確排除 VIZIO，或公司揭露差額主要來自整合後新取得的訂單，則單純併表無法解釋該指標的變化。　引文 wmt-vizio:event、wmt-vizio:platform、wmt-vizio:agency
- **空方 · 偏空｜投放整合延後，使新增訂單收入遞延**　廣告主已下單，但投放功能未就緒，因而減少期內已交付、可認列的廣告收入。訂單存在且交付改期，是區分技術延後與廣告需求疲弱的查核點。　預測 公開更新將已售活動的交付改期歸因於整合進度，且至少部分原定收入遞延至 2025-12-31 之後。　推翻條件 若同批訂單如期投放，或延誤的曝光已在期限內全數補投並認列，則期限內收入減少的預測失效。若公司將缺口歸因於訂單不足，則支持需求面的解釋。　引文 wmt-vizio:agency、wmt-vizio:event
- 待查　截至研究截點，公告僅表達 Walmart Connect 的成長預期，缺少可驗證整合延誤的原定上線日期與已售訂單交付時程。後續若仍缺這兩項資料，延誤情境應列為未確認。
- 待查　缺少 SmartCast 可售曝光、售出比例、實收價格及既有訂單移轉金額。即使日後公布版位上線或首宗投放案例，也只能驗證銷售渠道已可使用。
- 待查　缺少 VIZIO 收購日起的對外廣告收入、Walmart 廣告指標的納入範圍及同口徑拆分。若只公布整體廣告成長率，單純併表、原有業務成長與整合新增銷售的占比仍無法判定。
- 來源 [wmt-vizio:agency](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:event](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:platform](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 程式檢查 通過，耗時 55.8 秒。

**模型覆核 · 通過**　三個劇本各有公開查核點。整合看付費交付與淨新增收入，單純併表看同口徑拆分，延後則比對原定交付、實際改期原因與補投紀錄，足以區分技術延誤和需求不足。

#### 第 3 輪 · 延伸追問

**問**　沿此節點，哪項具名產品上線或廣告主採用能比合併營收更早區分整合效果？

**提問深度 · 主評 7／8**（2／2／2／1）　具名產品上線或廣告主投放能先確認版位接通，淨收入仍須排除既有訂單移轉。

**答**

- **多方 · 偏多｜具名廣告主依 SmartCast 投放成效追加預算**　此節點檢驗首輪投放之後的預算決策。若衡量結果促成原計畫以外的追加投放，Walmart 可從同一廣告主取得更多廣告收入。比對原定預算、追加承諾及實際交付，可排除原訂分批投放、渠道移轉及 VIZIO 既有收入併表等解釋。　預測 若此機制成立，預期可在合併營收足以辨識整合貢獻前，先看到具名廣告主說明衡量結果如何改變預算，並於期限內看到追加活動已交付的公開確認。　推翻條件 若該廣告主確認第二輪投放早已核定、加碼全由既有渠道移轉，或追加訂單取消且期限內未交付，該案例即不支持收入上行。若公開案例只列成效或續投意願，則維持未確認。　引文 wmt-vizio:event、wmt-vizio:agency
- 待查　截至研究截點，所附收購公告確認 VIZIO 提供 SmartCast，並載有管理層對 Walmart Connect 成長的預期。公告未指名已上線的跨平台衡量產品、採用廣告主或追加訂單，因此無法列出已驗證的產品或客戶名稱。
- 待查　廣告主案例即使揭露投放後的零售銷售額，仍需原定預算、追加原因及交付資料，才能判斷 Walmart 的廣告收入是否增加。
- 來源 [wmt-vizio:agency](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:event](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 程式檢查 通過，耗時 29.4 秒。

**模型覆核 · 通過**　截點資料缺少具名整合產品或採用案例，回答精確指出這項缺口。沿母假說選出的早期訊號是具名廣告主確認因 SmartCast 衡量結果提高原定總預算，再以追加投放交付查核，並排除原訂續投及渠道移轉。

#### 第 4 輪 · 自訂立場

**問**　假設 VIZIO 已併表，但 Walmart Connect 還不能使用同一套串流庫存，應怎樣解讀短期成長？

**提問深度 · 主評 7／8**（2／2／1／2）　若同一套版位仍無法透過 Walmart Connect 投放，短期成長可先解讀為可能含既有收入併入。

**答**

- **技術尚未整合 · 技術尚未整合情境｜VIZIO 既有廣告收入可先推高 Walmart 報告成長率**　VIZIO 可經原渠道履行既有訂單。若 Walmart 將這些收入計入當期，去年同期的比較基數便少了一項收入來源。這可解釋部分短期成長，無須假定前一節點所述的廣告主已因投放成效加碼。剔除既有訂單貢獻後，仍須分辨 Walmart 原業務成長、VIZIO 新接訂單及跨渠道追加投放。　預測 若假設成立，涵蓋未共用庫存期間的業績資料應顯示，扣除 VIZIO 既有廣告收入後，Walmart 該項廣告收入年增率較低。若公司只披露整體增速，這項貢獻仍無法辨識。　推翻條件 若相關廣告指標明確排除 VIZIO，或當期納入的既有對外廣告收入為零，該指標的成長就無法由這項併表機制解釋。若有日期的案例證實 Connect 在所檢驗期間已透過自身系統對同一批 SmartCast 版位完成付費交付，則自交付日起推翻「尚不能共用庫存」的前提。該案例仍須有原定預算、追加決策及交付金額，才能驗證前一節點的加碼假說。　引文 wmt-vizio:event、wmt-vizio:agency、wmt-vizio:platform
- 待查　截至截點，收購公告確認交易完成，並載有管理層對 Walmart Connect 成長的預期。所附資料未確認 VIZIO 收入納入哪一項 Walmart 廣告指標，也未確認 Connect 當時可使用哪些 SmartCast 版位。缺少上線案例本身不足以證明技術尚未整合。
- 待查　Platform+ 占 VIZIO 全部毛利屬於 VIZIO 的毛利口徑，無法據此推算 Walmart 納入的廣告收入、成長百分點或毛利率影響。
- 來源 [wmt-vizio:agency](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:event](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:platform](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 程式檢查 通過，耗時 35.4 秒。

**模型覆核 · 通過**　把已併表及尚未共用庫存視為情境前提，並核對廣告指標的納入範圍。在相同去年同期基數下，以扣除 VIZIO 既有廣告收入前後的年增率差衡量併表貢獻。具日期的 Connect 付費交付可推翻庫存前提，母假說仍須另查預算是否追加。

#### 第 5 輪 · 延伸追問

**問**　未來只公布集團廣告收入時，哪一項缺少的比較基準會妨礙歸因於 SmartCast？

**提問深度 · 主評 7／8**（2／2／1／2）　集團廣告收入須有排除併表口徑變化的同期基準，才能進一步檢驗 SmartCast 的貢獻。

**答**

- **技術尚未整合 · 觀望｜缺少雙渠道原定收入，便無法從集團成長辨認 SmartCast 整合增額**　上一節點估算 VIZIO 既有收入對集團年增率的貢獻。本節點檢驗共用庫存有沒有改變客戶的總支出。即使日後出現 Connect 訂單，只要它取代等額的 VIZIO 原訂單，雙渠道合計收入就沒有增加。若尚未共用庫存，VIZIO 自行取得的新訂單也可能推高集團收入。　預測 若未共用庫存的前提成立，受檢期間可核實的 SmartCast 訂單應經 VIZIO 原渠道交付，共用庫存帶來的增額為零。若屆時只公布集團廣告收入，即使該數字上升，增額仍應列為無法辨識。　推翻條件 若具日期案例確認 Connect 已透過自身系統交付該批 SmartCast 付費曝光，即自交付日起推翻技術前提。若另有公開資料確認，該交付使客戶雙渠道合計認列收入高於原定基準，且差額來自為使用共用庫存而追加的訂單，即推翻零增額預測。　引文 wmt-vizio:event、wmt-vizio:agency
- 待查　截至截點，收購公告確認交易完成，管理層亦表達對 Walmart Connect 成長的預期。所附披露未確認集團廣告指標納入 VIZIO 的範圍，亦未確認共用庫存的啟用或首次付費交付日期。
- 待查　即使取得去年同期已納入 VIZIO 的雙方合計收入，也只能改善集團年增比較。缺少同批客戶在未共用庫存時的原定訂單與後續交付拆分，仍無法區分 SmartCast 整合增額、原渠道自然成長與訂單移轉。
- 來源 [wmt-vizio:agency](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 來源 [wmt-vizio:event](https://corporate.walmart.com/news/2024/12/03/walmart-completes-acquisition-of-vizio)
- 程式檢查 通過，耗時 29.9 秒。

**模型覆核 · 通過**　指出缺少同一期間、同一批廣告主在未共用庫存情境下，經 Walmart 與 VIZIO 原有渠道合計會認列的收入基準。兩邊採用相同併表範圍，再查核原訂訂單、預算移轉及付費交付，才能區分整合增額、原渠道成長與訂單移轉。

### Target · qa08

#### 第 1 輪 · 新建報告

**問**　Target 美妝和食品同時成長，怎麼判斷是同一顧客交叉購買或各品類的獨立拉動？

**提問深度 · 主評 6／8**（2／2／1／1）　直接比較同客交叉購買與品類獨立成長，但需要同一批顧客的跨品類交易及自然同買的比較基準。

**答**

- **bull · 美妝來客加買食品**　相較於各品類僅增加單一目的來客，同次加購會增加每次來客的銷售額。　預測 第四季差值高於負 2.1 個百分點。　推翻條件 第四季差值等於或低於負 2.1 個百分點。　引文 tgt-q3:beauty、tgt-q3:overall
- **base · 兩品類延續各自需求**　若各自的客群維持購買，兩品類可比銷售可同時成長，並延續美妝增幅領先的排序。　預測 兩品類均年增，且 Beauty 增幅高於 Food & Beverage。　推翻條件 任一品類可比銷售持平或年減，或 Beauty 增幅等於或低於 Food & Beverage。　引文 tgt-q3:beauty、tgt-q3:original
- **bear · 維持品類成長需要更深折扣**　相較於以原折扣售出相同商品，每筆促銷交易留下的毛利減少，可能擴大全店毛利率年減幅。　預測 合併毛利率年減超過 0.2 個百分點。　推翻條件 合併毛利率年減不超過 0.2 個百分點、持平或上升。　引文 tgt-q3:beauty、tgt-q3:margin
- 待查　全店差值無法將改善金額歸因於食品加購。
- 待查　增幅排序可檢驗銷售動能是否延續，客群是否獨立仍需交易資料。
- 待查　第三季未揭露品類成長是否由折扣帶動。第四季即使毛利率下滑，也需公司歸因以區分促銷與其他成本。
- 待查　辨識顧客重疊需等待 Target 公開美妝交易中含食品的比率，以及美妝顧客在同一季購買食品的比率，兩者均須有上年同期對照。前者上升支持同籃購買增加，僅後者上升則支持跨次重疊增加。要估算增量銷售，仍需可比對照與消費金額。現有證據未顯示這些指標會在 2025-06-30 前公開。
- 來源 [tgt-q3:beauty](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:margin](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:original](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:overall](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 程式檢查 通過，耗時 70.0 秒。

**模型覆核 · 通過**　全店可比銷售與客流的增速差可檢驗客單改善的預測。要區分同籃加購、同一顧客分次購買與各品類獨立成長，答案具體指出須取得同籃率及同季顧客重疊率，並與上年同期比較。

#### 第 2 輪 · 展開多立場

**問**　請從購物籃、促銷與各品類自身比較基期展開不同解釋。

**提問深度 · 主評 5／8**（2／1／1／1）　列出購物籃、促銷及基期三條路徑，仍需指出哪項可比交易變化能辨認促銷效果或品類本身成長。

**答**

- **多方 · 偏多｜食品客加購美妝，帶動每筆食品交易的美妝收入**　若美妝本身更受歡迎，即使兩類購買決策彼此獨立，同籃率也可能上升。可比較食品交易與全店交易的美妝購買率，並追蹤去年同期只買食品的同一批顧客，檢驗增量是否來自既有食品客。　預測 食品交易的美妝購買率相對全店升高，每筆食品交易的美妝淨額也增加。若有顧客群組資料，去年同期只買食品的顧客應可觀察到新增同籃購買。　推翻條件 美妝整體購買率上升，但在相同促銷條件下，食品交易的美妝購買率相對全店持平或下降，且每筆食品交易的美妝淨額未增。　引文 tgt-q3:beauty、tgt-q3:overall
- **基準 · 基準｜兩類各自面對較低基期，年增率同向**　去年同期銷售是年增率的分母。若基期主導表現，各品類增速放緩的先後應跟隨自身去年銷售回升的時點，兩類不必在同一季轉弱。　預測 對先遇到較高基期的品類，其一年增速應先放緩，而兩年累積增幅相對平穩。　推翻條件 歷史數據顯示兩類在去年同期都沒有低基期，或兩類在基期提高時一年增速與兩年累積增幅仍同步加快。　引文 tgt-q3:beauty
- **空方 · 偏空｜兩類促銷各自拉高銷量，折扣壓低毛利率**　折扣可讓顧客在單一品類多買幾件，同時降低每元銷售帶來的毛利。以兩類各自的促銷與非促銷交易作比較，再核對公司對毛利率變動的歸因，可檢驗是否由促銷拉動。　預測 兩類的銷量增幅都集中在促銷商品，且公司揭露折扣拖累毛利率，合併毛利率低於去年同期。　推翻條件 兩類皆由非促銷商品帶動成長，且公司揭露折扣對毛利率持平或有利。即使合併毛利率因其他成本下降，促銷解釋仍遭否證。　引文 tgt-q3:beauty、tgt-q3:margin
- 待查　截至 2024-11-20，第三季揭露的合併可比銷售增幅為 0.3%，客流增幅為 2.4%。全店數據無法辨識哪些顧客買了哪兩類商品。
- 待查　同籃資料可辨識同筆交易的交叉購買。同一顧客若分次購買兩類，還需可跨交易追蹤的匿名顧客群組資料。
- 待查　缺少美妝及食品飲料各自的歷史同期序列，也缺少分品類的促銷銷量、折扣與供應商補貼資料。若截至 2025-06-30 仍僅有品類銷售及合併毛利率，三種解釋仍可並存。
- 來源 [tgt-q3:beauty](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:margin](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:overall](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 程式檢查 通過，耗時 55.6 秒。

**模型覆核 · 通過**　三種解釋各有對應檢驗：以全店美妝購買率校正同籃率、以分品類促銷銷量及毛利歸因檢查折扣效應、以各品類歷年同季增速及兩年累積增幅檢查基期效應。低基期與促銷拉動均列為待驗條件。

#### 第 3 輪 · 延伸追問

**問**　沿這項機制，哪類同店或同一購物籃的證據能影響食品部門的量化假設？

**提問深度 · 主評 5／8**（2／1／1／1）　將問題移到食品估計，仍需指明比較同籃食品件數或整季食品淨額，並找食品購買頻率相近的對照。

**答**

- **多方 · 偏多｜若同籃購物增加食品件數，可上修每筆食品交易的銷售額假設**　前一節點追蹤食品交易帶來多少美妝收入。要把這項觀察用於食品預估，須拆出同一張收據上的食品件數與食品淨額。追蹤同一批顧客加購美妝前後的變化，可檢驗原本就買得較多的顧客是否集中在同籃組。再看整季食品支出，可辨別單次多買是否只是提前採購。　預測 轉為同籃購買者的每筆食品件數及食品淨額，均較比較組多增，整季每位顧客的食品淨額差異也為正。若交易占比一併公開，即可估計對食品銷售的貢獻。　推翻條件 若同籃率上升，但調整價格及促銷後，每筆食品件數與食品淨額相對比較組持平或下降，則撤回食品客單上修。若每筆食品淨額相對增加、整季每位顧客食品淨額卻未相對增加，則撤回對季度食品銷售的增量推估。　引文 tgt-q3:beauty
- **多方 · 偏多｜若美妝回購帶來額外食品交易，可上修同店食品交易筆數假設**　這條路徑改變的是食品購買頻率。把每位顧客整季的食品單買筆數與同籃筆數加總，便能檢查新增同籃行程是否取代原有食品行程。以同店顧客作比較，還可檢驗食品交易增加是否只是全店客流普遍成長。　預測 同籃組每人新增的同籃筆數超過減少的食品單買筆數，整季食品交易次數與食品淨額的增幅均高於比較組。即使每筆食品件數持平，仍可觀察到交易筆數的正貢獻。　推翻條件 若新增同籃筆數被減少的食品單買筆數完全抵銷，或同籃組整季食品交易次數增幅與比較組相同或更低，則撤回由美妝回購帶動的食品交易筆數上修。　引文 tgt-q3:overall、tgt-q3:beauty
- 待查　截至 2024-11-20，所附揭露只有品類銷售增幅及全店指標，缺少食品交易筆數、每筆食品件數及折扣後食品淨額，無法量化兩條路徑。
- 待查　同籃收據可拆出當次食品與美妝金額。辨認顧客是否把下次食品採購提前，還需可跨交易追蹤的匿名顧客群組，以及購買前的比較基期。
- 待查　若到 2025-06-30 只公開同籃率、整籃金額或全店客流，食品部門的客單與交易筆數假設仍缺乏上修依據。即使兩組出現差異，顧客回店是否由美妝驅動，仍需促銷條件或其他可比對照佐證。
- 來源 [tgt-q3:beauty](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:overall](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 程式檢查 通過，耗時 47.4 秒。

**模型覆核 · 通過**　承接食品客加購美妝的母假說，具體說明哪些同店、同通路的顧客對照可支持上修食品客單或交易筆數，並用整季食品支出檢查單次多買是否只是提前採購。現有揭露缺少量化所需的交易資料。

#### 第 4 輪 · 自訂立場

**問**　假設美妝與食品的成長主要來自兩批顧客，應如何修正關於美妝幫食品引流的說法？

**提問深度 · 主評 7／8**（2／2／1／2）　食品增量主要來自另一批顧客時應調降美妝引流歸因，兩群顧客的交易頻次及淨額仍待核實。

**答**

- **品類獨立 · 品類獨立｜若食品增量主要來自另一批顧客，食品預估可保留成長，美妝引流貢獻暫估為零**　前一節點問的是一次同籃購物能否增加食品件數。引流要另外檢驗美妝是否讓顧客多一次食品採購。把同一顧客的同籃及分次購買都計入整季交易筆數，可辨別美妝行程新增了食品交易，還是顧客把原定的食品採購併入美妝行程。　預測 兩類支出皆增加者對兩個品類各自的增量均未過半。開始或增加購買美妝後，該組每人整季食品交易筆數相對對照組持平，即使同籃率升高，仍維持零引流貢獻的假設。　推翻條件 若兩類支出皆增加者貢獻了兩個品類各自過半的增量，便撤回成長主要來自兩批顧客的解釋。即使兩批顧客仍各占主要增量，若美妝購買增加後，該組整季食品交易筆數及食品淨額均較對照組多增，且差異在調整原有趨勢與食品促銷後仍存在，就應撤回零貢獻假設，按觀察到的額外交易估算引流規模。　引文 tgt-q3:beauty、tgt-q3:overall
- 待查　「主要」以超過各品類淨銷售增量的一半作為檢驗門檻。計算時須納入支出下降者的負貢獻，並交代新增、流失及無法跨交易辨識的顧客如何影響分組結果。
- 待查　截至研究截點，所附公告僅提供品類及全店指標。全店客流或同籃率都無法單獨辨認美妝是否新增食品採購。若截至 2025-06-30 仍缺少跨交易群組與可比對照，零貢獻僅是預估假設，實際引流幅度仍待確認。
- 來源 [tgt-q3:beauty](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:overall](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 程式檢查 通過，耗時 33.4 秒。

**模型覆核 · 通過**　在兩批顧客各自帶動成長的前提下，將美妝引流貢獻暫設為零個百分點。答案提出以跨交易顧客資料及可比對照檢查整季食品交易與淨額是否增加，並交代何時撤回零貢獻假設。

#### 第 5 輪 · 延伸追問

**問**　若只有全店客流和分品類營收，哪些地方可以建立觀察條件，哪些因果仍未決？

**提問深度 · 主評 8／8**（2／2／2／2）　具體指出全店客流及分品類營收可追蹤總體走勢，而美妝是否新增食品採購仍須跨交易顧客資料。

**答**

- **品類獨立 · 觀望｜若食品飲料銷售增速高於全店客流，每次全店來客對應的食品營收就會上升**　每次全店來客對應的食品營收，等於含食品交易占全部交易的比例，乘以每筆含食品交易的食品淨額。若食品營收跑贏客流，至少有一項上升。食品客買得更多、食品價格或品項組合改變，以及美妝客順手買食品，都可能產生相同結果。　預測 若食品飲料銷售增速高於客流，可上修該季每次全店來客對應的食品營收。美妝引流對食品可比銷售的貢獻仍暫估為零個百分點，僅作模型假設。　推翻條件 若同口徑食品飲料銷售增速等於或低於客流，則每次來客食品營收持平或下降，撤回上修。要推翻零引流假設，仍需觀察到增加美妝購買的顧客，其整季食品交易筆數及食品淨額均較原有趨勢相近的對照組多增，且差異在控制食品促銷後仍存在。　引文 tgt-q3:beauty、tgt-q3:overall
- 待查　全店客流與品類營收無法辨識新增來客買了哪一類，也無法判定兩類增量是否主要來自不同顧客。即使美妝與食品連續數季同升或分歧，兩批顧客的前提仍未獲確認。
- 待查　若公開食品交易筆數，可將每次全店來客的食品營收拆成食品交易占比與食品客單。若再公開同籃率，可辨識同筆交叉購買，但顧客是否把原定食品採購併入美妝行程，仍需跨交易的顧客資料及可比對照。
- 待查　若至 2025-06-30 仍只有全店客流與品類營收，美妝引流的方向與幅度均未決。食品可比銷售可依本身的公開數據更新，美妝引流貢獻則缺少獨立估值依據。
- 來源 [tgt-q3:beauty](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 來源 [tgt-q3:overall](https://corporate.target.com/press/release/2024/11/target-corporation-reports-third-quarter-earnings)
- 程式檢查 通過，耗時 30.0 秒。

**模型覆核 · 通過**　在銷售與客流口徑一致時，增速比較可判定每次全店來客對應品類營收的方向。第三季食品飲料的低個位數增幅不足以判定是否高於客流的 2.4%，而客群重疊與美妝引流仍須跨交易顧客資料及可比對照。

### Uber · qa09

#### 第 1 輪 · 新建報告

**問**　Uber 擴大 Waymo 合作後，自駕車供給增加、既有司機替代與平台報酬有哪些可測的差異？

**提問深度 · 主評 6／8**（2／2／1／1）　增加供給、替代既有運力及平台收益可以分開檢驗，仍需指定城市層級的無 Waymo 行程基準。

**答**

- **bull · 兩城開放叫車並承接新增需求**　新增運力若補足原有人類司機供給缺口，可提高完成行程並增加平台收入。　預測 兩城均確認已開放，支持新增供給。其收入效果仍取決於乘客原會如何出行。　推翻條件 截至年底，官方明確確認至少一城仍未開放本案乘客叫車。　引文 uber-av:network、uber-av:scale
- **base · 依公告分工啟動營運**　實際履行車隊管理增加本案維運作業量；服務費及補償決定淨報酬。　預測 至少一城上線，且已上線城市均確認由 Uber 承接本案車隊管理。　推翻條件 截至年底，任一已上線城市的官方公告確認車隊管理已全數改由 Waymo 或其他業者承接。　引文 uber-av:fleet、uber-av:original、uber-av:network
- **bear · 維運支出早於開放載客**　合作新增的作業先產生成本，拉低 Uber 整備期營業利益，即使其後順利上線也可能發生。　預測 至少一城明確顯示維運先行，支持前置成本風險。　推翻條件 截至年底，兩城紀錄均明確顯示維運自當地開放叫車當日或之後才開始。　引文 uber-av:fleet、uber-av:network
- 待查　需城市級增量需求分析，才能從可叫車推進到收入增量。
- 待查　履約可確認作業責任，淨損益仍需服務費及成本資料。
- 待查　未揭露起日則無法判讀時序，提前投入本身也不足以證明虧損。
- 待查　等待 Uber 公開兩城上線前後、具可比對照的總完成行程、人類司機行程及扣除維運後的貢獻。總量增加且淨貢獻改善才支持平台受益，總量持平且司機行程減少則較支持替代。現有資料未顯示年內會發布此分析，無法設定可信的公開財務檢驗。
- 來源 [uber-av:fleet](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:network](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:original](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:scale](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 程式檢查 通過，耗時 91.3 秒。

**模型覆核 · 通過**　逐城上線公告可驗證服務覆蓋，營運公告可核對維運分工。要區分新增需求與司機行程替代，仍需有對照的城市總趟數與人駕趟數。平台淨報酬另需合作對價及維運成本。

#### 第 2 輪 · 展開多立場

**問**　展開城市上線、替代既有乘車和平台新需求的不同立場，分開營運規模與財務變化。

**提問深度 · 主評 6／8**（2／2／1／1）　題目能分開開城與新增需求，但還要列出全城成交量及每趟預訂額的可比口徑。

**答**

- **多方 · 看多｜若 Waymo 承接原本無車可派的需求，Uber 城市總預訂額上升**　乘客原本已提出叫車請求，卻因無車可派而未成交。若 Waymo 提高這批請求的完成率，即使叫車請求量持平，平台也能增加行程與預訂額。這項解釋預期改善集中於先前供給吃緊的時段，可與促銷帶動請求量增加的效果區分。　預測 若此機制成立，原先供給吃緊時段的完成率相對對照區改善，人駕行程減量小於 Waymo 行程增量，城市總預訂額相對基準上升。　推翻條件 若相同區域與時段內，Waymo 新增行程被人駕行程等量抵銷，完成率與總預訂額也未相對改善，則不支持填補未成交需求的解釋。　引文 uber-av:network、uber-av:scale
- **基準 · 基準｜若乘客只是改搭 Waymo，車隊擴張可與總預訂額持平並存**　若原本會由司機完成的訂單改派 Waymo，每新增一趟自駕行程便少一趟人駕行程。付費行程的組成會改變，平台成交總量與總預訂額則可接近原有水準。　預測 Waymo 行程增加時，覆蓋區的人駕行程相對對照區近乎等量減少，平均車資相近，全平台總預訂額相對基準持平。　推翻條件 若車資相近且已校正全城需求變化，Waymo 行程持續增加而人駕行程未見對應減量，城市總預訂額同步增加，則一比一替代無法解釋結果。　引文 uber-av:network、uber-av:scale
- **空方 · 看空｜若車庫先投入而付費趟數不足，車隊管理會壓低 Uber 的城市貢獻利益**　若每輛可用車每日完成的付費趟數偏低，每趟分攤的車庫與排班成本就較高。即使城市總預訂額上升，Uber 仍可能因管理支出增加而減少城市貢獻利益。要辨識此機制，需觀察成本是否隨使用率上升而被攤薄。　預測 若使用率不足造成虧損，低使用率期間的每趟管理成本應較高，且合作對城市貢獻利益的增量為負。　推翻條件 若低使用率期間公開的管理對價已覆蓋新增管理成本，計入行程替代後城市增量貢獻仍為零或正值，則固定支出攤提不足的看空解釋失效。　引文 uber-av:fleet、uber-av:scale
- **觀望 · 觀望｜先驗證兩城何時開始付費載客，再估算可歸屬的行程收入**　車輛到位、開始測試與完成付費行程是不同里程碑。若只有一城開始載客，期限內可歸屬於合作的付費行程收入只能從該城估算。這項檢驗可區分收入偏低究竟源於尚未上線，還是已上線後每車趟數偏低。　預測 若服務啟動時間是兩城趟數差異的主因，較晚上線城市的累計付費趟數應較低，但按相同上線天數比較後，差距應縮小。　推翻條件 若兩城均已確認付費載客，按相同上線天數比較後趟數差距仍持續，則啟動時點不足以解釋差異，須再核對可用車數與每車趟數。　引文 uber-av:network、uber-av:scale
- 待查　截至 2024-09-13，所附公告僅支持兩城合作規劃與營運分工。兩城實際公眾付費上線日、服務範圍及完成趟數均待確認。
- 待查　「日後擴大至數百輛」未提供 2025-12-31 的車隊目標、兩城分配、可用車數或每車每日付費趟數。
- 待查　辨識新增需求與人駕替代，需取得同城、同區、同時段的請求數、完成率、分車型趟數與實付車資，並核對促銷及原有需求趨勢。
- 待查　判斷 Uber 的財務報酬，仍缺行程分成、管理服務對價、成本補償、收入認列與城市成本資料。若期限內只公開上線或車隊消息，營運里程碑可核實，預訂額與貢獻利益假說仍待驗證。
- 來源 [uber-av:fleet](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:network](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:scale](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 程式檢查 通過，耗時 69.1 秒。

**模型覆核 · 通過**　以分區分時的完成率和人駕趟數檢驗未成交需求是否被承接，並分別衡量上線規模、總預訂額與貢獻利益。若公開資訊只有上線及車隊消息，答案也明確指出哪些財務推論仍待驗證。

#### 第 3 輪 · 延伸追問

**問**　沿上一個機制，用哪個城市層級公開觀察最能判斷供給已上線？

**提問深度 · 主評 8／8**（2／2／2／2）　具名城市經 Uber App 對一般乘客開放付費叫車的公開紀錄，可將商業上線與測試區分。

**提問深度 · 複評 7／8**（2／2／1／2）　把城市實際上線設為增量行程假說的必要條件，仍需指明可核實公眾付費使用的城市公告或服務資料。

**答**

- **多方 · 看多｜以各城首度公開確認的 Uber App 公眾付費完程，判定 Waymo 供給已上線**　付費完程代表該城至少有一輛 Waymo 車已透過 Uber App 實際載客成交，可區分商業營運與測試、展示或僅開放登記。這是檢驗前一假說的起點。即使該趟完全取代人駕行程，也能確認供給已上線。　預測 若規劃轉為商業營運，至期限前應能在已上線城市確認至少一趟符合條件的行程，該城 Waymo 行程預訂額因而由零轉正。　推翻條件 若截至期限的城市營運披露明確記載 Uber App 的 Waymo 公眾付費完程仍為零，或確認仍限非付費測試，即否定該城已開始付費營運。若只缺完程披露，則結論為待確認。　引文 uber-av:network、uber-av:scale
- 待查　截點前的公告未提供任一城市的實際上線日、付費完程數或車資。「日後擴大至數百輛」也未說明各城何時有車可供一般乘客搭乘。
- 待查　單趟完程只驗證供給已開始成交。要驗證前一假說所指的新增需求，仍缺原先供給吃緊區域與時段的請求數、完成率、人駕與 Waymo 趟數及車資。
- 來源 [uber-av:network](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:scale](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 程式檢查 通過，耗時 34.1 秒。

**模型覆核 · 通過**　各城首筆可公開核對的 Uber App 公眾付費完程，可區分實際載客與測試。首次公開確認只界定最遲何時已有服務，是否承接原先未成交的需求仍需另行驗證。

#### 第 4 輪 · 自訂立場

**問**　假設 Waymo 上線後多數行程取代 Uber 既有運力，對新增行程和單趟經濟要怎麼調整？

**提問深度 · 主評 6／8**（2／2／1／1）　替代既有 Uber 乘車壓低淨新增趟數，單趟經濟仍須比較費率與車隊成本。

**答**

- **行程替代 · 若過半 Waymo 行程取代人駕，Uber 淨新增趟數將少於 Waymo 趟數的一半**　原本就會搭乘 Uber 的乘客改搭 Waymo，平台仍只成交一趟。若原司機轉往別區完成原本無車承接的訂單，該趟仍計入全城增量。因此，應以全城人駕趟數相對無 Waymo 情境的淨減量估計替代。　預測 若多數替代成立，校正需求趨勢及跨區調車後，D/W 將高於一半。若兩類行程平均每趟預訂額相同，城市預訂額增量也將低於全數新增估算的一半。　推翻條件 若可靠的全城比較顯示人駕淨減量至多為 W 的一半，即推翻該城「多數替代」前提。若趟數支持多數替代，但 Waymo 平均車資明顯較高，則須按實際車資重算預訂額，趟數的一半門檻不能直接套用到金額。　引文 uber-av:network、uber-av:scale
- **行程替代 · 若 Waymo 每趟貢獻低於人駕，替代行程會拉低 Uber 城市平均單趟貢獻**　每取代一趟人駕行程，Uber 取得 Waymo 行程貢獻，同時放棄原可取得的人駕行程貢獻。只有真正新增的趟數可計入完整的 Waymo 每趟貢獻。管理服務對價、成本補償與每輛車承載的付費趟數都可能改變兩者的差額。　預測 若 Uber 承擔的每趟車隊成本超過其相對人駕多取得的對價，則 cW 低於 cH。在其餘行程組成穩定時，Waymo 趟數占比上升將使全城平均每趟貢獻下降。　推翻條件 若同城可比資料顯示，計入管理對價、補償與直接成本後，cW 等於或高於 cH，即推翻替代會稀釋單趟貢獻的解釋，即使過半 Waymo 行程確實取代人駕亦然。　引文 uber-av:fleet、uber-av:scale
- 待查　截至 2024-09-13，所附公告支持兩城合作規劃及車隊分工。各城實際付費上線時間、完成趟數及替代率仍待確認。「日後擴大至數百輛」無法換算為期限內的付費趟數。
- 待查　「多數替代」是分析師提出的待驗前提。若期限內僅公開 Waymo 趟數，缺少全城總趟數、需求趨勢及司機跨區調度資料，便無法判定替代率是否過半。
- 待查　公告未列雙方費率或單趟貢獻。若只取得乘客車資或 Uber 整體財務數字，仍無法確認城市層級的管理對價、成本歸屬及每趟貢獻差額。
- 來源 [uber-av:fleet](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:network](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:scale](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 程式檢查 通過，耗時 49.3 秒。

**模型覆核 · 失敗**　淨增趟數與總貢獻的拆解合理，但全城平均單趟貢獻的方向判斷有口徑錯誤。即使 Waymo 單趟貢獻低於被替代的人駕行程，若仍高於原全城平均，未替代的新增 Waymo 趟數仍可能拉高全城平均。

#### 第 5 輪 · 延伸追問

**問**　若只能觀察上線城市與車隊數，哪個判斷可以推進，哪個營收推論仍需要更多資料？

**提問深度 · 主評 8／8**（2／2／2／2）　開城與車隊數可更新營運覆蓋與供給規模，預訂額增量仍須有替代率及可比車資。

**答**

- **行程替代 · 可營運車輛增加可確認供給擴張；營收方向取決於車隊管理如何計價**　新增上線城市可確認服務覆蓋擴大，同一城市的可營運車數增加可確認該觀察日的供給增加。若管理費按車日計算，收入便隨計費車日增加。若管理費只按付費完程計算，即使可營運車數增加，仍須知道每車完成多少趟才能推估收入。　預測 若同城可營運車數增加，可確認該城在觀察日有更多車可供叫用。若後續亦確認按車日計價且計費車日增加，則同城管理服務收入應高於基期，即使全城付費總趟數持平亦然。　推翻條件 若同口徑資料顯示新增車輛全屬測試用途，而可營運車數持平，即推翻該城供給已增加的判斷。若公開條款確認管理對價全按完程計費，即推翻按車日增收的解釋。若只揭露車隊數，收入效果仍待確認。　引文 uber-av:network、uber-av:fleet、uber-av:scale
- 待查　截至 2024-09-13，所附公告只確認兩城規劃與營運分工。仍缺各城實際付費上線及可營運車數的確認；若車隊總數含測試或待命整備車輛，只能確認部署規模。
- 待查　「多數行程取代既有人駕」是分析師的待驗前提。逐城淨新增趟數等於 Waymo 付費趟數減去相對無 Waymo 情境的人駕淨減量。若校正需求變化及司機跨區調度後，人駕淨減量至多為 Waymo 趟數的一半，即推翻多數替代前提。城市數與車數無法辨識這兩個量。
- 待查　推估 Uber 城市叫車營收增量，須從 Waymo 行程帶給 Uber 的收入扣除被替代人駕行程原有的收入，並依認列口徑計入管理對價一次。仍缺分車型付費趟數、可比車資、雙方分成及管理費條款。
- 待查　判斷每趟對 Uber 的貢獻是否改善，還需知道清潔、維修與車庫成本、成本補償及可分攤這些成本的實際完程數。即使管理服務收入上升，也可能因每車完程偏少而使每趟貢獻下降。
- 來源 [uber-av:fleet](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:network](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 來源 [uber-av:scale](https://investor.uber.com/news-events/news/press-release-details/2024/Uber-and-Waymo-Expand-Partnership-to-Bring-Autonomous-Ride-Hailing-to-Austin-and-Atlanta/default.aspx)
- 程式檢查 通過，耗時 32.7 秒。

**模型覆核 · 通過**　上線城市可驗證服務覆蓋，同口徑的可營運車數可驗證觀察日的供給。估算城市營收增量仍需付費趟數、人駕淨減量、分成及管理費條款。按車日增收明確以計價條款獲確認為前提。

### FedEx · qa10

#### 第 1 輪 · 新建報告

**問**　FedEx Freight 分拆計畫發出後，如何區別已完成的現金回購與未來分拆資金的可能用途？

**提問深度 · 主評 7／8**（2／2／1／2）　時間順序使本季回購與未來分拆款用途可分開，實際用途仍要由交割款及資金配置文件確認。

**答**

- **bull · 分拆條款為母公司帶來淨現金**　分拆若帶來正額淨收款，母公司交割後可支配現金增加；是否回購須另有資本配置決定。　預測 母公司依條款可取得的淨現金大於零。　推翻條件 同期間公開條款明示母公司淨收款為零或淨支出。　引文 fdx-sep:capital、fdx-sep:decision
- **base · 分拆仍在籌備，母公司尚無交易現金流入**　若研究期內僅推進籌備，分拆本身不增加母公司現金；已完成的第二季回購仍歸屬原財季。　預測 在該報告日，母公司累計實收分拆款為零。　推翻條件 FedEx 披露截至同一報告日母公司已收到正額分拆款。　引文 fdx-sep:decision、fdx-sep:capital、fdx-q2:repurchases
- **bear · 獨立上市籌備先產生費用**　即使尚無分拆收款，籌備支出也可能先壓低 FedEx 合併營業利益。　預測 同期間累計分拆相關營業費用大於零。　推翻條件 FedEx 明確揭露同期間累計分拆相關營業費用為零。　引文 fdx-sep:decision
- **wait · 待資金用途文件確認是否編列回購**　若母公司從分拆淨收款中指定一部分用於回購，可提高未來回購資金的可見度；現金支出及股數影響仍取決於實際執行。　預測 若回購獲選為用途，完整分配文件將列出正額回購款。　推翻條件 同期完整分配文件明列回購分配為零，或將全部淨收款指定作其他用途。　引文 fdx-sep:capital、fdx-q2:repurchases
- 待查　研究期早於公告所述 18 個月目標期末，可能只能查到預定條款。
- 待查　未交割本身無法排除先行付款，仍需公司確認收款狀態。
- 待查　現有公告未披露費用；若後續只公布合併營業利益，無法分離分拆影響。
- 待查　交易條款與用途決定可能晚於研究截止日；其間即使觀察到另一筆回購，財源仍待核實。
- 來源 [fdx-q2:repurchases](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-second-quarter-diluted-eps-of-3-03-and-adjusted-diluted-eps-of-4-05)
- 來源 [fdx-sep:capital](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 來源 [fdx-sep:decision](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 程式檢查 通過，耗時 75.6 秒。

**模型覆核 · 通過**　第二季財報確認已完成 10 億美元回購。分拆公告未量化母公司收款或指定用途，回答分別以交易條款、交割披露及用途文件查核預定收款、實際到帳與資金配置。

#### 第 2 輪 · 展開多立場

**問**　展開無母公司實收款、有可支配款項及條件延後等情境，分別看資本配置。

**提問深度 · 主評 6／8**（2／2／1／1）　將無收款、實收可用款和延後分開推演，仍須指定哪份交割或董事會披露足以判定可配置的金額及用途。

**答**

- **基準 · 基準情境｜分拆如期推進，母公司仍可能沒有現金入帳**　若交易只改變股權歸屬，母公司可用於回購、還債或保留的現金就不會因分拆而增加。即使後續出現回購，也須另查資金來源。　預測 若條款確認母公司不收款，可歸因於分拆款的新增回購或還債資金均為零。　推翻條件 交易文件明列母公司可取得正額現金，即推翻無收款安排的前提。若期末仍未披露支付條款，此情境仍待驗證。　引文 fdx-sep:capital、fdx-q2:repurchases
- **多方 · 偏多情境｜母公司收到可支配淨額，並將其中一部分用於新增回購**　母公司取得可支配現金後，若用於既有安排以外的回購，分拆就會增加對股東的現金返還。保留現金、償債或僅替換原定回購的資金來源，都不會產生同樣的新增回購效果。　預測 若此情境成立，截至期末可核對到一筆正額的新增已執行回購，且 FedEx 披露該筆支出由分拆實收款支應。　推翻條件 母公司確認可支配淨額為零，或確認款項全數留存、用於償債或支應原定回購。若只公布回購授權，新增支出仍待確認。　引文 fdx-sep:capital、fdx-q2:repurchases
- **觀望 · 觀望情境｜核准或交割條件延後，使已安排的分拆款在期末仍不可動用**　即使金額與預定用途已確定，付款條件尚未達成仍會使現金留在母公司可動用資金之外。辨認此情境需要同時看到收款安排與延後原因。　預測 期末可辨認出一筆已安排但因條件延後而未支付的款項，母公司在觀察期內可用於回購或還債的分拆資金因而少於條件如期達成的情境。　推翻條件 公開資料顯示母公司已於期內取得該筆可支配款，或最終條款確認根本沒有母公司收款安排。若僅知期末尚未收款，延後原因仍待確認。　引文 fdx-sep:decision、fdx-sep:capital
- 待查　截至 2024-12-19，尚缺母公司是否收款、何時收款、可支配淨額及指定用途。預期免稅資格無法補足這些交易條款。
- 待查　尚缺未來回購的原定執行額及資金來源。即使後續同季出現分拆收款與回購，也須有用途披露才能判斷分拆是否增加回購。
- 待查　現有資料未量化強制償債、分拆費用或其他現金負擔，故無足夠依據另列母公司流動性惡化的偏空情境。
- 來源 [fdx-q2:repurchases](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-second-quarter-diluted-eps-of-3-03-and-adjusted-diluted-eps-of-4-05)
- 來源 [fdx-sep:capital](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 來源 [fdx-sep:decision](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 程式檢查 通過，耗時 50.8 秒。

**模型覆核 · 通過**　三個情境可用付款條款、實收金額及條件進度區分。要確認分拆款帶來新增回購，還須核對原定回購安排、實際執行額及公司披露的財源。

#### 第 3 輪 · 延伸追問

**問**　哪個文件能同時證明資金已流入及董事會同意的用途，而能檢驗這一枝假說？

**提問深度 · 主評 8／8**（2／2／2／2）　同時要求實收紀錄與董事會對同一筆款項的用途授權，可從公開交割文件及其附件核對兩個必要環節。

**提問深度 · 複評 7／8**（2／2／1／2）　款項實收與董事會核定用途都是必要查核，但兩者可能要從不同文件分別確認。

**答**

- **基準 · 基準分支追問｜若母公司已收款，董事會決議能否把該筆款項連到回購？**　母公司實收正額款項，即可推翻上一枝的無收款前提。董事會決議若進一步指明資金來源與回購用途，才能將核准配置額歸因於分拆。一般回購授權也可能由日常營運現金支應，單憑授權與收款發生在同季，無法區分兩種解釋。　預測 若兩項條件成立，文件可核出一筆大於零的分拆款回購配置額。其後若要判斷實際回購多少，仍須核對執行披露。　推翻條件 若最終交割明細確認母公司實收為零，則上一枝的無收款情境成立。若母公司已收款，但決議明列全部款項用於其他用途，則無收款前提被推翻，分拆款回購配置額仍為零。若只披露實收款而欠缺用途決議，回購配置額仍待確認。　引文 fdx-sep:capital、fdx-q2:repurchases
- 待查　截至 2024-12-19，所供資料中沒有同時證明母公司已收款與董事會核准用途的文件。公告所述預期免稅資格無法證明任一事項。
- 待查　董事會當時以 18 個月內完成分拆為目標，仍須符合條件並取得核准。若截至 2025-12-31 尚無交割披露，不能據此判定最終收款為零。
- 待查　即使後續確認分拆款獲指定用於回購，仍缺原定回購執行額及可追溯至該筆款項的實際支出，無法據此量化分拆使總回購增加多少。
- 來源 [fdx-q2:repurchases](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-second-quarter-diluted-eps-of-3-03-and-adjusted-diluted-eps-of-4-05)
- 來源 [fdx-sep:capital](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 程式檢查 通過，耗時 32.2 秒。

**模型覆核 · 通過**　截至截點，所供文件無法同時證明實收與董事會核准用途。回答指出可查同一份公開交割申報及附件，核對母公司實收日期、金額，以及明確指定該筆款項用途的董事會決議。

#### 第 4 輪 · 自訂立場

**問**　假設分拆符合當時描述的條件，但母公司未取得可分配現金，對資本配置如何推演？

**提問深度 · 主評 7／8**（2／2／1／2）　無可分配現金時分拆款帶來的自主配置增量歸零，仍需交易條款區分未收款與收款後用途受限。

**答**

- **分拆無可分配現金 · 分拆無可分配現金時，即使母公司收到款項，也無法用該款增加回購**　若母公司沒有可自由配置的分拆款，董事會便無法從這筆款項增撥現金回購、主動還債或保留現金。若交易條款要求將實收款全數清償債務，債務仍可能下降，但原因是履行交割義務。若同期另有回購，則須查其資金來源，才能區分使用營運現金與使用分拆款兩種解釋。　預測 若前提成立，交割收付與限制條款可勾稽出 0 美元的可配置淨額，可由董事會從分拆款增撥給回購的金額亦為零。公司整體回購額仍取決於其他資金來源與董事會決策。　推翻條件 若公開文件顯示母公司在扣除強制支付與用途限制後仍有正額現金可自行決定用途，或原受限款項在期末前解除限制並可自由動用，即推翻分析師前提，即使董事會最終選擇保留現金亦然。單見正額收款或同期回購，仍不足以判定可配置淨額。　引文 fdx-sep:capital、fdx-sep:decision、fdx-q2:repurchases
- 待查　截至研究截點，公告僅述預期符合美國聯邦所得稅免稅分離資格，未量化母公司實收款或指定用途。無可分配現金是待驗前提，強制償債及用途限制也都需要交易文件確認。
- 待查　公告以 18 個月內完成為目標，且仍須符合條件並取得核准。若截至 2025-12-31 尚無交割，或公開資料不足以算出可配置淨額，應記為待驗，不能據此將最終淨額列為零。
- 待查　現有資料欠缺未來原定回購額、其他資金來源及實際執行額，因此無法由分拆可配置現金為零，推算公司整體回購或償債金額會增加或減少多少。
- 來源 [fdx-q2:repurchases](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-second-quarter-diluted-eps-of-3-03-and-adjusted-diluted-eps-of-4-05)
- 來源 [fdx-sep:capital](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 來源 [fdx-sep:decision](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 程式檢查 通過，耗時 36.4 秒。

**模型覆核 · 通過**　將無可分配現金保留為待驗假設，並以實收額扣除強制支付及受限款項來檢驗。正額可自由配置淨額可推翻前提，強制償債也與董事會自主配置分開處理。

#### 第 5 輪 · 延伸追問

**問**　若只查到交易進度更新，應如何避免把這季已完成回購回溯歸因給分拆？

**提問深度 · 主評 8／8**（2／2／2／2）　指定只有交易進度資料的情境，足以保留本季已完成回購的來源歸因，直至出現可對期核對的資金證據。

**答**

- **分拆無可分配現金 · 若後續只披露分拆進度，第二季已完成的 10 億美元回購應維持原有歸因**　沿用上一枝「母公司未取得可分配現金」作為待驗前提，這一枝改查付款時序。即使後來證實母公司取得可分配款，若收款晚於回購付款，該筆款項也無法直接支付先前的回購。由既有現金支付仍是可能解釋，實際來源須有付款紀錄或公司披露才能確認。　預測 若期末仍只有進度更新，第二季已完成回購額維持 10 億美元，其中有公開證據可歸因於分拆款的金額維持 0 美元。母公司最終是否取得可分配現金仍待驗證。　推翻條件 若後續公開文件揭露母公司在第二季回購付款前或當時已取得可分配的分拆款，且明列其中正額款項實際支付該季回購，可確認的歸因額即由零轉正。若文件只證實付款後才有可分配款，則可推翻原先的無可分配現金前提，但不足以改寫第二季付款來源。　引文 fdx-q2:repurchases、fdx-sep:capital、fdx-sep:decision
- 待查　第二季披露確認回購總額，所供資料未列付款日或資金來源。既有現金或其他資金各支應多少，均無法量化。
- 待查　截至研究截點，分拆公告未量化母公司實收款或指定用途。董事會以 18 個月內完成為目標，仍須符合條件並取得核准。若至 2025-12-31 只見進度公告，母公司最終可分配金額仍未知。
- 來源 [fdx-q2:repurchases](https://newsroom.fedex.com/newsroom/global-english/fedex-reports-second-quarter-diluted-eps-of-3-03-and-adjusted-diluted-eps-of-4-05)
- 來源 [fdx-sep:capital](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 來源 [fdx-sep:decision](https://newsroom.fedex.com/newsroom/global-english/fedex-announces-intent-to-separate-fedex-freight-creating-two-industry-leading-public-companies)
- 程式檢查 通過，耗時 26.3 秒。

**模型覆核 · 通過**　進度更新只能確認交易進展，第二季回購的實際財源仍待查。要將已完成的回購歸因於分拆款，公開文件須同時證明款項在回購付款時已可動用，且確實用於該批回購。

### lululemon · qa11

#### 第 1 輪 · 新建報告

**問**　lululemon 與 Peloton 的合作，對內容成本、會員留存與服飾新通路有哪些分開的可驗證預測？

**提問深度 · 主評 5／8**（2／1／1／1）　三項營運結果可分開追蹤，還需指定會員對照群及服飾通路增量的比較基準。

**答**

- **bull · 以外部課程取代既有內容支出**　在可比服務範圍下，停止原投入並改付較低的外部供應成本。　預測 期間內至少一項原內容供應由 Peloton 取代。　推翻條件 官方確認期間內全數原供應項目保留，Peloton 僅提供額外課程。　引文 lulu-pton:original、lulu-pton:subscription
- **base · 開通時維持原會員價格**　在折扣及計費週期相同時，課程切換本身維持每名續訂會員的牌價收入。　預測 生效時同方案、同計費週期的標準收費持平。　推翻條件 生效條款顯示同方案、同計費週期的標準收費上調或下調。　引文 lulu-pton:subscription
- **wait · 等待 Peloton 通路正式開賣**　正式開賣解除終端購買限制；收入影響仍取決於需求及供貨條款。　預測 若通路按計畫啟用，期間內可觀察到首次開賣。　推翻條件 官方確認期內未曾開賣，或確認首次開賣延至期末後。　引文 lulu-pton:sales、lulu-pton:terms
- 待查　須有同範圍成本比較，才能由內容替代進一步驗證淨節省。
- 待查　公告未提供會員實付均價。
- 待查　內容切換可能降低既有會員續訂率，但現有資料只提供同價開通計畫。需 lululemon 公開切換前後可比到期群組的續訂率，才能檢驗下行假說；課程上架與公司整體營收均無法代替。
- 待查　開賣公告可解決通路是否啟用的疑問。財務貢獻仍待公司披露該安排的收入或銷售規模。
- 來源 [lulu-pton:original](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 來源 [lulu-pton:sales](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 來源 [lulu-pton:subscription](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 來源 [lulu-pton:terms](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 程式檢查 通過，耗時 84.4 秒。

**模型覆核 · 通過**　分別提出內容替代、既有會員續訂率及聯名服飾開賣的檢驗。公告只支持合作安排，淨節省仍需同口徑成本資料，留存須比較切換前後的可比到期群組，開賣後的營收貢獻也需另行揭露。

#### 第 2 輪 · 展開多立場

**問**　展開會員留存、服飾增量與既有通路移轉三種不同的發展路徑。

**提問深度 · 主評 6／8**（2／2／1／1）　新銷售與舊通路移轉是可區分的路徑，仍缺能追蹤兩通路淨銷量的期間和口徑。

**答**

- **基準 · 同價加入 Peloton 課程，若能提高續訂率，既有會員的訂閱收入將增加**　課程若讓既有會員延後取消，每人平均付費月數便會增加。單獨追蹤切換前已付費的會員，可排除新增會員帶來的收入成長。　預測 在實付月費相近時，切換後既有會員的續訂率與每名期初會員的累計訂閱收入均高於基準，且課程使用與續訂改善相符。　推翻條件 若可比既有會員的續訂率持平或下降，留存帶動增收的預測即失效。若改善僅出現在獲得額外折扣的會員，則課程效果仍缺確認。　引文 lulu-pton:subscription
- **多方 · 若 Peloton 帶來原本不會成交的服飾訂單，lululemon 服飾淨營收將增加**　若合作帶來新增購買，原有通路可維持原本的銷售水準，合作通路則額外貢獻收入。追蹤首批到貨後的終端銷售，可區分消費需求與合作方首次備貨。　預測 若合作款有持續終端銷售，上市市場的全通路服飾淨營收將高於可比基準，原通路的降幅不足以抵銷合作收入。　推翻條件 若合作款持續售出，但原通路同類服飾淨營收相對基準的減額已抵銷合作收入，則新通路未帶來預期的淨增量。　引文 lulu-pton:sales、lulu-pton:terms
- **空方 · 若既有顧客改到 Peloton 購買，較低的每件毛利可能拖累服飾毛利額**　原通路流失一件銷售時，lululemon 失去該件毛利，改取得合作交易的毛利。若兩者有落差，即使全通路總銷量持平，毛利額也可能下降。　預測 合作款銷量上升時，上市市場原通路同類商品的銷量相對比較市場下降，且可辨識的通路毛利差使同類服飾毛利額低於基準。　推翻條件 若合作款售出時原通路銷量仍達到可比基準，通路移轉的解釋便缺乏支持。若移轉已獲確認，但合作通路每件毛利相同或更高，則移轉造成毛利損失的預測失效。　引文 lulu-pton:sales、lulu-pton:terms
- 待查　會員方案公告提供生效日及當時同價的條件。若後續僅公開總會員數，便無法辨識既有會員續訂、課程使用與折扣各自的影響。
- 待查　商品上架與補貨可確認通路活動。要判斷增量或移轉，仍需終端淨銷量、原通路可比銷售及 lululemon 可認列的金額；判斷毛利損失還需兩通路的每件毛利。
- 待查　獨家內容供應安排本身無法量化成本節省。需取得可避免的原內容製作支出、Peloton 內容費及轉換成本，才能檢驗內容成本是否下降。
- 來源 [lulu-pton:sales](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 來源 [lulu-pton:subscription](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 來源 [lulu-pton:terms](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 程式檢查 通過，耗時 52.3 秒。

**模型覆核 · 通過**　三條路徑各有可比基準與反證。留存追蹤既有會員並檢查折扣影響，服飾則以全通路淨營收、舊通路銷量及單件毛利判斷是新增需求，還是移轉後侵蝕毛利。

#### 第 3 輪 · 延伸追問

**問**　沿當前解釋，哪項上架或使用訊號可以先驗證安排已落地，又有哪些金額仍待查？

**提問深度 · 主評 8／8**（2／2／2／2）　既有會員成功開課可驗證內容交付，仍須增量付費月數及每月可認列金額才能更新訂閱收入。

**答**

- **基準 · 同價會員成功開課可確認內容已交付，訂閱增收仍取決於 lululemon 能認列的金額**　課程上架可驗證目錄已更新。若再有可歸屬於既有 All-Access 會員的成功播放紀錄，就能確認會員實際取得課程。這補上前一假說中「取得課程」到「可能因使用而續訂」之間的一步。原本就會續訂的活躍會員也可能率先試用，因此首次播放本身無法辨識增收。　預測 若安排落地，應可查到原方案包含 Peloton 課程，且既有會員能成功播放。若使用進一步帶來額外付費月數，且每月可認列金額不變，則每名期初會員的累計訂閱收入應高於基準。　推翻條件 若公開方案條款顯示既有會員必須另付費才能播放，便推翻同價交付的預測。若確認已有會員使用，但可比群組每名期初會員的累計訂閱收入持平或下降，則增收預測失效。只有上架資訊時，實際使用與收入效果均待確認。　引文 lulu-pton:subscription
- 待查　截至研究截點，供給資料只有生效安排。仍缺生效後的課程目錄與可辨識 All-Access 既有會員的使用紀錄。Peloton 全平台播放量無法識別這批會員。
- 待查　若要從訂閱收入推算獲利，還需查明 lululemon 支付的內容費、轉換成本及可避免的原內容製作支出。獨家供應安排未提供這些金額。
- 來源 [lulu-pton:subscription](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 程式檢查 通過，耗時 31.2 秒。

**模型覆核 · 通過**　承接既有會員留存假說，以原方案課程目錄核對上架，再以可歸屬於既有會員的成功播放紀錄檢驗實際交付。若要估算增收，仍缺可歸因於課程的額外付費月數與每月可認列收入。

#### 第 4 輪 · 自訂立場

**問**　假設 Peloton 通路的服飾銷量多由 lululemon 舊通路轉來，會如何影響淨增量的判斷？

**提問深度 · 主評 7／8**（2／2／1／2）　由舊通路轉來的成交會縮小淨增量，幅度仍依賴無合作時兩通路的可比銷量。

**答**

- **既有需求移轉 · 若 Peloton 通路過半銷量來自舊通路，lululemon 的淨新增件數將低於該通路銷量的一半**　沿用前一節點對「已交付」與「已增收」的區分，將查核對象從會員開課改為服飾成交。若顧客改在 Peloton 購買原本會向 lululemon 購買的服飾，該筆成交同時帶來新通路收入與舊通路收入損失。既有顧客也可能額外買一件聯名商品，因此辨識移轉須估計少掉多少舊通路購買。　預測 若多數銷量確由舊通路移轉，排除促銷、缺貨與市場共同變動後，舊通路相對基準少售的件數將超過 Peloton 終端淨銷量的一半。跨通路淨新增件數將低於另一半，營收估算須扣除舊通路少認列的金額。　推翻條件 若 Peloton 已有終端成交，且可比資料足以確認舊通路因移轉而少售的件數至多相當於 Peloton 淨銷量的一半，即可推翻「多數移轉」。若舊通路銷量維持基準、跨通路總銷量接近按 Peloton 銷量等額增加，則支持額外購買的解釋。　引文 lulu-pton:sales
- 待查　截至研究截點，公告僅確認通路與供應安排。仍缺實際上架、終端成交及退貨資料。供貨或補貨量與終端淨銷量之間可能有庫存差額。
- 待查　仍缺能估計舊通路原可達銷量的公開比較資料。若只有集團總營收、單一市場的銷售下滑或新通路買家的既有顧客占比，移轉比例仍無法確認。
- 待查　仍缺 lululemon 在兩通路每件可認列的淨收入，以及供貨認列與終端成交的期間差異。即使確認過半件數移轉，也無法據此判定淨營收增量的正負。
- 來源 [lulu-pton:sales](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 程式檢查 通過，耗時 31.7 秒。

**模型覆核 · 通過**　把過半移轉保留為待驗假設。若每筆移轉件數相同且無連帶購買，淨新增件數低於 Peloton 終端淨銷量的一半。可比市場資料可用來檢驗移轉比例，淨營收的正負仍取決於兩通路可認列的金額。

#### 第 5 輪 · 延伸追問

**問**　哪一個公開觀察能幫忙區分新通路帶來的增量銷售和季節促銷帶來的變化？

**提問深度 · 主評 6／8**（2／2／1／1）　把季節促銷列作對手解釋有助於歸因，仍須找同商品及同促銷期間的通路對照。

**答**

- **既有需求移轉 · 促銷結束後，已上架市場的跨通路累計淨銷量是否仍高於可比市場？**　季節促銷可能讓顧客把原定於下一購買週期的消費提前。即使促銷當期銷量跳升，促銷後少買的件數也可能抵銷升幅。若 Peloton 通路帶來額外購買，將促銷期和促銷後合併計算，已上架市場的跨通路累計淨銷量仍應出現增量。　預測 若新通路帶來額外購買，促銷後的累計件數差額應仍為正。在每筆移轉件數相同、沒有其他連帶購買且已排除促銷時點差異的條件下，若累計增量至少達同期 Peloton 終端淨銷量的一半，即推翻「過半移轉」。正增量若低於一半，仍與過半移轉相容。　推翻條件 若促銷週出現的正差額在下一個正常購買週期末回到零或轉負，則觀察期內持續淨增量的預測失效。若促銷後的銷量缺口抵銷促銷週升幅，結果支持購買提前。要進一步確認舊通路移轉，仍須觀察舊通路相對基準少售的件數。　引文 lulu-pton:sales
- 待查　截至研究截點，所附公告僅揭露通路安排。商品頁可供後續核對上架與促銷時點，終端成交、退貨及可比市場銷量仍待公開資料確認。
- 待查　若缺少促銷條件相近的對照市場，或截至 2024-12-31 尚無完整的促銷後購買週期，便無法用這項比較區分通路增量與購買提前。
- 來源 [lulu-pton:sales](https://corporate.lululemon.com/newsroom/press-releases/2023/09-27-2023-211026323)
- 程式檢查 通過，耗時 29.6 秒。

**模型覆核 · 通過**　指定一項公開檢驗，追蹤已上架市場相對於促銷條件相近的未上架市場，跨通路累計淨銷量的差額是否延續到下一個正常購買週期末。若促銷期的正差額消失，持續淨增量的預測便失效。

### NIKE · qa12

#### 第 1 輪 · 新建報告

**問**　NIKE Direct 與批發營收跌幅不同，如何檢驗消費者轉移、品類組合及庫存調整？

**提問深度 · 主評 6／8**（2／2／1／1）　辨別轉購、產品組合與庫存調整仍需在同款同市場比對零售售出與 NIKE 對批發夥伴的出貨。

**答**

- **bull · 零售端售出後補貨，支撐批發收入**　與夥伴維持原採購安排相比，追加且已認列的批發銷售可緩衝 Direct 收入流失。　預測 第三財季批發營收年增率高於 −3%。　推翻條件 第三財季批發營收年增率等於或低於 −3%。　引文 nike-q2:wholesale、nike-q2:direct
- **base · Direct 持續落後批發**　延續第二財季的銷售結構時，Direct 對公司營收的拖累持續，無須假設消費者已轉購或夥伴已追加訂單。　預測 Direct 營收年增率低於零，且低於批發。　推翻條件 Direct 營收年增率達零或以上，或達到或超過同期批發營收年增率。　引文 nike-q2:direct、nike-q2:wholesale
- **bear · 數位商品折價清理，毛利率跌幅擴大**　相較同批商品按原定價格售出，清貨會降低單位毛利，若規模足夠，集團毛利率年減幅將擴大。　預測 第三財季毛利率年減超過 1 個百分點。　推翻條件 第三財季毛利率年減至多 1 個百分點，或較上年同期持平、上升。　引文 nike-q2:direct、nike-q2:margin
- **wait · 等待數位與門市拆分，辨識差距如何收斂**　若差距因數位改善而收斂，數位銷售對 Direct 營收的拖累可較第二財季減輕。若只因門市走弱而收斂，則無法支持這項判斷。　預測 若數位銷售相對改善，數位年增率將高於 −21%，且門市減數位的差值將低於 19 個百分點。　推翻條件 第三財季數位年增率等於或低於 −21%，或門市減數位的差值等於或高於 19 個百分點。　引文 nike-q2:direct、nike-q2:original
- 待查　批發收入可檢驗財務結果。辨識轉購仍需終端售出與消費者來源資料。
- 待查　各通路銷售額的品類、數量與單價拆分不足，無法估計通路差距會持續多大。
- 待查　集團毛利率也受成本及銷售組合影響。確認清貨歸因需要 NIKE 對折扣的公開說明。
- 待查　通路拆分可辨識哪一端改善。若未另行披露分品類銷售與折扣，品類調整、促銷及消費者轉購的個別影響仍待查。
- 來源 [nike-q2:direct](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:margin](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:original](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:wholesale](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 程式檢查 通過，耗時 85.1 秒。

**模型覆核 · 通過**　第二財季基準與揭露一致，第三財季批發增速與集團毛利率都設有可推翻預測的門檻。答案也指出，歸因仍需終端售出與顧客來源、通路別品類明細，以及折扣與清貨資料。

#### 第 2 輪 · 展開多立場

**問**　請列不同立場，說明通路改配、共同需求走弱或折扣差異如何反映在指標上。

**提問深度 · 主評 6／8**（2／2／1／1）　指定通路重配、需求走弱及價差三種解釋，仍需對齊終端銷量、折扣和供貨的觀察單位及期間。

**答**

- **多方 · 偏多｜若消費者轉向批發夥伴購買，同款商品的終端銷售應先出現抵銷**　消費者改變購買通路後，批發夥伴先多賣出商品，NIKE 再因補單認列批發營收。用同款商品比較可控制品類組合差異，用終端銷量與出貨的先後順序可辨別夥伴是否只是補庫存。　預測 在價格相近的同款商品中，Direct 終端銷量年減，批發夥伴終端銷量年增，抵銷部分減量。補單後，NIKE 批發營收年增率高於負 3%。　推翻條件 若同款商品在兩通路的終端銷量均年減，而 NIKE 批發出貨改善只伴隨夥伴庫存增加，則出貨回升支持補庫存解釋，推翻消費轉移帶動補單的預測。　引文 nike-q2:direct、nike-q2:wholesale
- **基準 · 基準｜若數位通路折扣較深，成交單價與毛利率應同步承壓**　較低成交價使數位營收跌幅大於銷量跌幅，也壓低每件商品的毛利。鎖定同市場、同款商品，可區別折價與低價品類占比上升造成的平均單價下降。　預測 若折扣持續，數位同款成交單價年減幅大於門市，數位營收跌幅大於銷量跌幅，且集團毛利率低於上年同季。　推翻條件 若數位同款成交單價持平或上升，數位銷量降幅足以解釋營收下降，則即使集團毛利率下滑，也推翻數位折價造成該通路營收弱勢的解釋。　引文 nike-q2:direct、nike-q2:margin
- **空方 · 偏空｜若兩通路需求共同走弱，批發夥伴應在終端銷量下滑後縮減訂單**　Direct 直接反映消費者購買，批發營收則隨夥伴進貨調整。若是共同需求轉弱，應先看到夥伴對消費者的銷量下降，再看到對 NIKE 的訂單減少。若終端銷量穩定而夥伴先削減進貨，則更符合主動去庫存。　預測 多個可比品類在兩通路的終端銷量均低於上年同季，隨後夥伴縮減訂單，NIKE 批發營收年增率低於負 3%。　推翻條件 若同品類批發終端銷量持平或成長，夥伴在庫存下降時縮減進貨，則批發營收即使惡化，也推翻共同需求下滑導致減單的解釋。　引文 nike-q2:direct、nike-q2:wholesale
- **觀望 · 觀望｜若 Direct 偏重弱勢品類，統一品類權重後通路差距應縮小**　即使同品類在兩通路的銷售表現相近，品類權重不同仍會使整體營收增速分歧。把兩通路各品類的年增率套用同一組上年同期營收權重，可檢驗有多少差距源自品類組合。　預測 對批發增速高於 Direct 的季度，統一權重後，兩者增速差的絕對值應小於該季原始差距，且縮小部分可追溯至 Direct 占比較高的弱勢品類。　推翻條件 若統一權重後差距持平或擴大，且 Direct 在相同品類內仍普遍落後，則品類組合無法解釋通路差距。若缺交叉明細，結論維持待驗。　引文 nike-q2:direct、nike-q2:wholesale
- 待查　截至 2024-12-19，所附揭露只有通路銷售與集團毛利率等彙總數字。批發夥伴對消費者的銷量、對 NIKE 的補單及庫存變動仍待確認。
- 待查　即使同款商品在兩通路的銷量一增一減，也只能間接支持消費轉移。確認同一批顧客改換通路仍缺可比的購買行為資料。
- 待查　區分折扣、銷量與品類組合，需要同市場的實際成交價、件數及通路別品類營收。將折扣影響換算為集團毛利率另需銷售權重與成本資訊。
- 待查　2025-06-30 為檢視期限。屆時若公開資料仍缺必要明細，對應機制應保留為待驗。
- 來源 [nike-q2:direct](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:margin](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:wholesale](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 程式檢查 通過，耗時 63.5 秒。

**模型覆核 · 通過**　同市場同款的終端銷量、成交價及補單與庫存的先後順序，可在有揭露時區分通路轉購、共同需求走弱與折扣效應。固定品類權重也提供組合檢驗，所需交叉明細已列為缺口。

#### 第 3 輪 · 延伸追問

**問**　若要驗證上一步歸因，應比較哪些同款、同市場或相同期的資料？

**提問深度 · 主評 7／8**（2／2／1／2）　同款同市場同期的比較能控制組合差異，仍需指定終端售出與補單資料的來源以辨識轉購。

**答**

- **多方 · 偏多｜若缺碼促使顧客轉向批發夥伴，Direct 恢復供貨後應收回部分銷售**　若顧客因缺碼改向批發夥伴購買，Direct 恢復供貨後，受影響尺碼的銷售應回流。同款同週的其他尺碼可控制品類組合與共同需求變動。比較批發夥伴賣給消費者的件數，可排除單靠夥伴進貨所造成的表面改善。　預測 相對持續供貨的尺碼，受影響尺碼在 Direct 恢復供貨後的淨銷售額上升，同市場批發夥伴的終端銷量下降。兩端變化應集中在恢復供貨的尺碼與週次。　推翻條件 若價格及促銷條件可比，Direct 恢復供貨後，受影響尺碼的淨銷售額仍弱於對照組，批發夥伴的同尺碼終端銷量也未回落，即推翻缺碼造成暫時轉移的解釋。若兩端銷量同步下滑，則較符合該款需求走弱。　引文 nike-q2:direct、nike-q2:wholesale
- 待查　截至 2024-12-19，所附揭露僅能確認通路營收跌幅不同，未指認特定市場、款號或缺碼事件。若至 2025-06-30 仍缺同款逐週終端銷量或實際成交價，這項歸因維持待驗。
- 待查　即使觀察到恢復供貨後兩端銷量反向變動，確認同一批顧客改換通路仍需可比的購買行為資料。估算這項轉移對 NIKE 批發營收的影響，另需夥伴期初庫存、實際補單量與 NIKE 出貨單價。
- 來源 [nike-q2:direct](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:wholesale](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 程式檢查 通過，耗時 27.0 秒。

**模型覆核 · 通過**　針對上一輪的通路轉購假說，比較同市場、同款同色同尺碼在補貨前後等長週期的兩端終端銷售，並用持續有貨尺碼作對照。缺碼事件、逐週成交價與淨銷量均列為待確認。

#### 第 4 輪 · 自訂立場

**問**　假設批發和 Direct 的跌幅差距源自不同供貨與促銷，哪個觀察能把它與顧客遷移區分？

**提問深度 · 主評 6／8**（2／2／1／1）　比較通路促銷及供貨與顧客遷移兩種解釋，仍需補同款同尺碼的顧客來源或補貨前後的對照。

**答**

- **沒有顧客遷移 · 若批發夥伴的促銷帶動既有顧客加購，新增銷量應集中在原有批發顧客**　沿用上一節點的尺碼供貨比對，這次固定兩端均有貨，觀察批發夥伴開始促銷時，增加的件數由誰購買。若主要是原有批發顧客加購，促銷可以拉開兩端的終端銷量走勢。要進一步解釋 NIKE 的批發營收，還需看到夥伴因此補單、NIKE 出貨並認列收入。　預測 在兩端持續有貨的週次，扣除對照商品的變化後，批發端新增件數主要來自原有批發顧客。原有 Direct 顧客在 Direct 的購買件數維持基準，也未增加在批發端的購買。若夥伴隨後補單且 NIKE 已認列出貨，相關商品的批發淨營收應高於對照情境。　推翻條件 若兩端均有貨，且原有 Direct 顧客在促銷期減少 Direct 購買、同時增加在批發夥伴購買同款同尺碼的件數，兩項變化均超過對照組，即推翻「沒有顧客遷移」的前提。促銷此時可能正是遷移的原因。若只見原有批發顧客加購，而夥伴全由既有庫存供應且期內未補單，則促銷帶動 NIKE 批發營收的預測也未成立。　引文 nike-q2:direct、nike-q2:wholesale
- 待查　截至研究截點，所附揭露只有彙總通路數據，無法辨認同一批顧客的去向。即使兩端銷量一升一降，也無法區分原客加購與跨通路轉購。
- 待查　固定兩端均有貨只能檢驗促銷機制。估算供貨差異另需缺碼週次、受影響尺碼的銷售權重，以及供貨恢復後的兩端成交紀錄。
- 待查　若至 2025-06-30 仍缺跨通路顧客資料，沒有觀察到遷移可能只是資料覆蓋不足。「沒有顧客遷移」應保留為待驗前提。
- 來源 [nike-q2:direct](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:wholesale](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 程式檢查 通過，耗時 32.2 秒。

**模型覆核 · 通過**　沿用上一輪的同尺碼供貨比對，在兩端皆有貨時，按促銷前的購買通路追蹤同一批顧客，可區分原有批發顧客加購與 Direct 顧客轉購。答案明確指出欠缺跨通路購買資料。

#### 第 5 輪 · 延伸追問

**問**　集團只公布合併毛利時，哪些資訊能更新整體展望，哪些通路貢獻仍無法分解？

**提問深度 · 主評 8／8**（2／2／2／2）　合併毛利可更新整體利潤率判斷，通路貢獻仍需要可比分部的售價、折扣或毛利資料。

**答**

- **沒有顧客遷移 · 若批發促銷由 NIKE 分攤，補單增加仍可能伴隨集團毛利率下降**　批發夥伴若自行吸收降價，零售成交價可以下降，NIKE 的批發淨價仍可持平。若 NIKE 以折讓分攤降價，同一件商品的批發淨營收與毛利額會一併減少。這條路徑即使沒有顧客遷移也能成立，但折讓本身無法驗證顧客是否轉換通路。　預測 若兩項條件成立，促銷商品的 NIKE 批發淨價應較對照商品走弱，集團毛利率亦應年減。若只公布合併毛利率年減，可據以更新集團獲利基準，批發折讓的貢獻仍待確認。　推翻條件 若公開資料顯示夥伴全額吸收降價，且 NIKE 對同款商品的批發淨價相對對照商品持平或上升，即推翻折讓壓低毛利率的解釋。若確認 NIKE 有新增折讓，但集團毛利率持平或上升，則集團毛利率年減的預測落空，須核對其他抵銷因素。　引文 nike-q2:margin、nike-q2:wholesale、nike-q2:direct
- 待查　合併毛利率是一個加權結果。即使取得各通路營收權重，仍缺 Direct 與批發的毛利率或毛利額，無法分解通路權重改變與各通路自身毛利率變動的貢獻。品類組合與單位成本的影響也需另外揭露。
- 待查　「沒有顧客遷移」仍是待驗前提。能區分兩種解釋的觀察，是在同市場、同款同尺碼且兩端都有貨時，原有 Direct 顧客是否比未促銷對照組更明顯地減少 Direct 購買、同時增加批發端購買。若觀察到這組變化，即使另有 NIKE 分攤折扣，也應推翻沒有遷移的前提。所附資料缺少可跨通路追蹤的顧客紀錄。
- 待查　批發營收反映 NIKE 對夥伴認列的銷售。缺少夥伴終端銷量、期初與期末庫存及補單出貨資料，仍無法判斷批發營收跌幅較小有多少來自顧客加購或庫存調整。
- 來源 [nike-q2:direct](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:margin](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 來源 [nike-q2:wholesale](https://investors.nike.com/sec-filings/all-sec-filings/content/0000320187-24-000069/q2fy25exhibit991er.htm)
- 程式檢查 通過，耗時 32.7 秒。

**模型覆核 · 通過**　後續集團毛利率、管理層展望與變動說明可更新整體預期。分解通路權重與各通路毛利率的影響仍需通路別毛利資料，量化上一輪促銷情境對 NIKE 的影響則需折讓金額或公司揭露的影響基點。

### Adobe · qa13

#### 第 1 輪 · 新建報告

**問**　Adobe 終止 Figma 收購後，如何分開一次性現金支出與設計產品的長期競爭影響？

**提問深度 · 主評 6／8**（2／2／1／1）　終止費可從現金支出單列，競爭影響仍須指定可追蹤的同產品續約、用量或席次指標。

**答**

- **bull · 免付原收購現金對價**　免付現金對價降低取得 Figma 股權的現金支出。可保留多少資金，還要扣除終止費。　預測 文件確認原交易未交割，該協議下的股權收購現金支出為零。　推翻條件 同期間文件確認原交易已交割，且 Adobe 依該協議支付正額股權收購現金。　引文 adbe-joint-release:regulation、adbe-termination:fee
- **base · Figma 收入維持在 Adobe 合併範圍之外**　沿用交易交割前的合併範圍，Adobe 的營收不增加來自收購併表的 Figma 收入。　預測 Adobe 的交易或合併說明確認 Figma 維持獨立，觀察財季的併表營收增量為零。　推翻條件 Adobe 披露已取得 Figma 控制權，且同一觀察財季已納入其營收。　引文 adbe-joint-release:regulation、adbe-termination:fee
- **bear · 終止費形成短期現金流出**　相對於原協議繼續待審的情境，Adobe 因終止費單項減少現金。　預測 Adobe 確認在約定窗口實付 10 億美元。　推翻條件 Adobe 確認該窗口實付額異於 10 億美元，或確認全額付款日期晚於該窗口。　引文 adbe-termination:fee
- 待查　免付對價能解釋資金需求的方向，現有資料無法支持再投資收益或設計產品競爭優勢。
- 待查　合併範圍只能界定營收口徑，無從識別 Adobe 自有設計產品的續約或市占變化。
- 待查　若季報僅載季度實付額，精確付款日仍無法驗證。
- 待查　待查 2024 年 12 月 31 日前 Adobe 已公開的季報或業績說明，是否提供具名設計產品的付費續約、收入及可比前期，並交代與 Figma 的競爭影響。若有同口徑升降及客戶選擇原因，才可判斷競爭方向。兩份公告未建立此類指標的披露慣例，整體營收升降或未披露細項均無法判定。
- 來源 [adbe-joint-release:regulation](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbedecember182023pressrel.htm)
- 來源 [adbe-termination:fee](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbe-20231217.htm)
- 程式檢查 通過，耗時 76.2 秒。

**模型覆核 · 通過**　清楚區分 10 億美元終止費的付款義務、未交割而免付的收購對價，以及長期產品競爭。競爭方向仍待具名產品的可比續約或收入數據與客戶選擇原因佐證。

#### 第 2 輪 · 展開多立場

**問**　從終止費用、獨立產品開發及競爭壓力展開不同劇本。

**提問深度 · 主評 4／8**（1／1／1／1）　終止費可追查，自研與競爭壓力則仍須連到明確產品、客群及預期財務差異。

**答**

- **基準 · 基準｜終止費使 Adobe 現金一次性減少 10 億美元**　付款當期的現金流出來自解除收購協議。將這筆付款單列後，後續期間的現金流變化須由其他收支解釋。　預測 財報確認 Adobe 在約定期間支付 10 億美元，後續披露未出現同一終止義務的追加付款。　推翻條件 Adobe 披露延期、減額或分期付款，或確認同一終止義務產生額外現金支出。　引文 adbe-termination:fee
- **多方 · 偏多｜自研設計功能若帶來付費升級，可提高訂閱收入**　同一批客戶改買較高價方案，使每席訂閱收入增加。若升幅可由普遍調價或席次增加解釋，就不足以歸因於產品開發。　預測 Adobe 推出自研功能後披露客戶因該功能付費升級，扣除普遍調價影響後，相關客群的每席收入上升。　推翻條件 Adobe 確認相關功能延至期限後推出，或披露推出後相關客群的升級收益已被折讓與降級損失抵銷。　引文 adbe-joint-release:regulation、adbe-termination:fee
- **空方 · 偏空｜客戶若將設計席次移往 Figma，Adobe 續約收入將減少**　客戶即使保留部分 Adobe 訂閱，也可能因設計工作轉移而減購席次。要辨識競爭替代，須能把減購與轉用 Figma 連結，並排除客戶整體縮編。　預測 有可核對的客戶在轉用 Figma 後減購 Adobe 席次，相關續約金額下降，且降幅超過人力變化相近的對照客群。　推翻條件 可核對的轉用客群維持或增加 Adobe 續約金額，或其席次降幅可由人力縮減解釋，與對照客群相當。　引文 adbe-joint-release:regulation、adbe-termination:fee
- 待查　兩份截點披露確認終止協議、監管背景與付款義務。實付日期、財報現金流分類及費用認列期間仍待核對。
- 待查　截點資料未提供獨立開發計畫、功能推出時間或付費升級資料。若後續僅披露功能上線，偏多劇本的收入效果仍待驗證。
- 待查　截點資料未提供設計產品續約基準或客戶轉用紀錄。若截至期限僅有 Adobe 整體訂閱收入，兩個產品劇本均無法據此判定。
- 來源 [adbe-joint-release:regulation](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbedecember182023pressrel.htm)
- 來源 [adbe-termination:fee](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbe-20231217.htm)
- 程式檢查 通過，耗時 46.9 秒。

**模型覆核 · 通過**　三個劇本分別追蹤終止費實付、自研功能帶動付費升級，以及轉用 Figma 造成的席次流失。兩個產品劇本均列為待驗情境，並用客群對照檢查普遍調價與客戶縮編等替代解釋。

#### 第 3 輪 · 延伸追問

**問**　以同一證據截點，哪項日後披露能區分費用影響與長期產品成長的傳導？

**提問深度 · 主評 6／8**（2／2／1／1）　未來披露可區分終止費與產品成長，仍需指出付款的現金流項目及產品端的比較口徑。

**答**

- **基準 · 基準｜若設計產品的付費續約率提高，既有客群可保留更多訂閱收入**　若設計產品更能滿足既有團隊的工作需求，原本到期可能流失的付費席次就有更多獲得續約。固定單價、剔除新增席次後，續約率提高仍會增加原有客群保留的訂閱收入。終止費的付款與認列時點均不會直接改變客戶的續約決策。　預測 可比客群的付費席次續約率上升，按固定單價計算的每席保留收入隨之增加，且公開的續約原因能將改善連結至產品使用需求。　推翻條件 若可比客群的席次續約率持平或下降，即使設計訂閱收入因調價或擴席而上升，也足以否定續約改善這條傳導。若續約率提高但原因未披露，則產品競爭力的解釋仍待確認。　引文 adbe-termination:fee、adbe-joint-release:regulation
- 待查　截至研究截點，已知的是終止費付款義務。實付日期、現金流分類與損益認列期間仍待財報確認。
- 待查　兩份披露均未提供設計產品的續約基準或客戶續約原因。若截至 2024-12-31 僅見 Adobe 整體訂閱收入或終止費消退後的利潤回升，產品成長的傳導仍無法判定。
- 待查　即使觀察到續約改善，將改善進一步歸因於收購終止，仍需 Adobe 公開說明終止後哪些產品決策發生改變，以及這些改變如何影響到期客群。
- 來源 [adbe-joint-release:regulation](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbedecember182023pressrel.htm)
- 來源 [adbe-termination:fee](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbe-20231217.htm)
- 程式檢查 通過，耗時 27.1 秒。

**模型覆核 · 通過**　承接終止費的現金影響，提出以財報附註核對實付及認列，再用固定單價的可比客群續約率檢驗產品成長。續約率持平或下降即可反證該傳導，若要歸因於交易終止，仍需產品決策變更的證據。

#### 第 4 輪 · 自訂立場

**問**　假設 Adobe 用自研產品填補部分協作功能，應如何驗證其採用與財務效果？

**提問深度 · 主評 5／8**（2／1／1／1）　自研功能的採用與財務效果可以分開查，但還要用同一批團隊的持續使用及淨付費席次排除免費使用。

**提問深度 · 複評 5／8**（2／1／1／1）　追問自研協作功能的採用和財務連結，仍需同一到期客群的採用對照，以及可歸因的續約收入指標。

**答**

- **內生研發接替 · 內生研發接替｜若既有團隊持續使用 Adobe 自研協作功能，且為此增購席次，每個團隊的年化訂閱收入將提高**　若原本只接收設計成果的同事開始在 Adobe 內持續參與協作，且其所需操作必須使用付費席次，團隊就有理由增購。這條路徑先看工作是否移轉，再看使用者是否轉為淨新增付費席次。若免費權限已足以完成工作，功能可以獲得採用，卻沒有這項收入增量。　預測 若假說成立，客戶會先將具體協作工作移至 Adobe 並跨專案重複使用，隨後為參與該工作的同事增購席次。採用組每團隊按固定淨年費計算的淨增席次收入，應比可比對照組增加更多。　推翻條件 若公開資料顯示團隊試用後仍將同一項協作工作留在原有工具，便否定該工作已由 Adobe 承接。若工作確已移轉，但參與者持續使用免費權限，且採用組淨增席次收入的增幅等於或低於對照組，則付費擴席的預測不成立。若增購發生在採用前，該次增購亦不能歸因於功能採用。　引文 adbe-termination:fee、adbe-joint-release:regulation
- 待查　截至截點，兩份披露確認終止協議、監管背景及付款義務。分析師的情境假設仍缺 Adobe 對自研功能、開發決策及實際開放時間的公開確認。即使後來推出功能，若要歸因於交易終止，仍需公司說明終止後哪項開發決策發生改變。
- 待查　若至 2024-12-31 僅有功能上線公告或單一客戶案例，可核對功能是否存在或個案是否採用。要估算財務效果，仍缺同一客群的持續使用、淨增付費席次、淨年費與對照組資料。
- 待查　終止費實付日期、現金流分類及損益認列期間仍待財報核對。席次年化收入衡量的是合約規模，換算當期認列收入另需訂閱生效日與服務期間。
- 來源 [adbe-joint-release:regulation](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbedecember182023pressrel.htm)
- 來源 [adbe-termination:fee](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbe-20231217.htm)
- 程式檢查 通過，耗時 39.2 秒。

**模型覆核 · 通過**　將自研接替保留為待驗前提，沿用既有設計團隊，依序檢驗工作移轉、跨專案持續使用及淨增付費席次。若只有上線公告或單一客戶案例，也明確指出估算財務效果仍缺哪些客群資料。

#### 第 5 輪 · 延伸追問

**問**　若新品公告只有功能介紹，哪些指標才足以調整付費採用或現金流假設？

**提問深度 · 主評 6／8**（2／2／1／1）　淨付費席次能更新採用假說，現金流還須連到合約金額及收款期間。

**答**

- **內生研發接替 · 既有席次升級｜若團隊為持續使用自研協作功能而升級方案，每席年化訂閱收入將提高**　沿用前一節點的既有設計團隊，固定觀察期初已付費的席次。若原方案的權限不足以完成已移入 Adobe 的工作，團隊可能為原有成員購買較高階方案。即使席次總數持平，實付方案價差仍可增加收入。　預測 採用團隊在試用後出現可連結至協作權限的付費升級，升級後持續使用，且每個期初席次的方案變更收入較對照組增加更多。　推翻條件 若原方案已足以完成該工作，持續使用的團隊也沒有較高的付費升級率，則協作需求帶動升級的預測不成立。若升級率提高但折扣或降級抵銷全部價差，則每席收入提高的預測不成立。　引文 adbe-joint-release:regulation、adbe-termination:fee
- **內生研發接替 · 收款時點｜即使協作功能已有付費訂單，延後收款仍會降低期限內的營業現金流入**　若同額新增年約改採分期支付，部分款項可能在觀察期限後才到期。付費採用可以成立，但期限內可計入的客戶現金流入會低於按原有付款條款推算的金額。終止費須按實付期間另行核對。　預測 若付款時程造成差額，同批訂單按新條款於期限內到期的比例會低於基準，實收比例也較低，而已到期款項的收回率與可比合約接近。　推翻條件 若同額、同齡合約的累計實收比例等於或高於基準，則期限內現金流入較低的預測不成立。若到期比例相同、差額集中於逾期欠款，則應檢驗客戶延遲付款的解釋。　引文 adbe-termination:fee
- 待查　截至研究截點，兩份披露可確認交易終止、監管背景與終止費義務。自研功能能否承接協作工作仍是分析師前提。若要進一步歸因於交易終止，仍需 Adobe 說明終止後改變了哪項開發決策。
- 待查　功能介紹只能界定要追蹤的工作與權限。若截至期限僅見使用量或個別客戶案例，缺少合資格客群分母、實際合約變更與淨價差，付費採用率及收入假設均缺乏調整依據。
- 待查　若僅披露公司整體營業現金流或應收款，仍無法辨認協作產品的收款效果。終止費的 10 億美元是已披露的付款義務，實付日期、現金流分類及損益認列期間仍待核對。
- 來源 [adbe-joint-release:regulation](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbedecember182023pressrel.htm)
- 來源 [adbe-termination:fee](https://www.sec.gov/Archives/edgar/data/796343/000079634323000254/adbe-20231217.htm)
- 程式檢查 通過，耗時 51.0 秒。

**模型覆核 · 通過**　承接付費擴席假說，補上既有席次升級與訂單收款兩項檢驗。調整付費採用假設需合資格席次分母、實際升級與淨價差，調整期限內現金流入則需同批訂單的到期額、實收額與逾期額。

### ExxonMobil · qa14

#### 第 1 輪 · 新建報告

**問**　ExxonMobil 收購 Pioneer 後，怎樣區分併入既有產量和相鄰資產真正提高採收率？

**提問深度 · 主評 6／8**（2／2／1／1）　對照併入既有產量與真正提高採收率，仍需固定資產範圍並用可比井組的累計產量追蹤。

**答**

- **bull · 跨界開發增加同區塊可採桶數**　原方案難以動用的油氣若能經濟採出，可增加區塊全期現金流。　預測 受評區塊新方案的預估最終採收率高於原方案。　推翻條件 同一期間披露的同區塊、同口徑評估顯示，新方案預估最終採收率等於或低於原方案。　引文 xom-pioneer:acreage
- **base · 既有產量併入即擴大報告規模**　即使每一區塊沿用原開發方式，既有售油量併入也會擴大 ExxonMobil 二疊紀上游銷售收入的基礎。　預測 該季同口徑盆地平均日產量高於 ExxonMobil 原有資產的 2023 年日產規模。　推翻條件 該季同口徑盆地平均日產量等於或低於 ExxonMobil 原有資產的 2023 年日產規模。　引文 xom-pioneer:output
- **bear · 重新設計延後原定投產**　相較沿原排程開發，受影響井組可在研究期內售出的桶數減少，收款遞延。　預測 至少一組因跨區重新設計而逾原訂日期投產，或已逾期且經公司確認仍待投產。　推翻條件 公司確認同一期間該批井組全數按原訂日期或提前投產。　引文 xom-pioneer:acreage
- 待查　公司未承諾公開區塊級比較，工程估計仍需後續生產歷史驗證。
- 待查　產量與售出量可能因庫存及時點而異，亦缺原有資產日產量的精確值。
- 待查　公告未列原排程。若公司只披露盆地總產量，須取得原井組計畫與實際投產紀錄才能核對。
- 待查　等待 ExxonMobil 公開同區塊、同地質分母的新舊開發方案比較，以及增量開發支出。採收率上修可支持資源增益；持平或下修則削弱此解釋。兩種結果都須配合採出時點與成本才能判斷價值。至 2025-12-31 若仍僅有盆地產量，財務歸因維持未決。
- 來源 [xom-pioneer:acreage](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 來源 [xom-pioneer:output](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 程式檢查 通過，耗時 79.4 秒。

**模型覆核 · 通過**　將每日 130 萬桶油當量用作依 2023 年產量估算的合併基準，並提出以同一地質範圍、相同假設比較新舊方案的預估最終採收率。若只公布盆地總產量，採收率改善仍無法驗證。

#### 第 2 輪 · 展開多立場

**問**　展開基期併表、井距與開採協同、以及整合延宕的不同營運路徑。

**提問深度 · 主評 6／8**（2／2／1／1）　分列併表、開採協同與延宕，仍需指定井組、投產月齡及整合時點等可比較的觀察。

**答**

- **基準 · 基準｜既有產量併表，營收增加可由收購範圍解釋**　即使每口既有井沿原遞減曲線生產，ExxonMobil 也會因取得 Pioneer 的銷售量而增加營收。把兩家公司交割前的產量合在一起作比較，即可估算這項範圍變動的貢獻。　預測 相對 ExxonMobil 單體，交割後固定價格營收上升。改以雙方合計基準並校正遞減與新井後，產量差額應在公開資料的計量與歸屬誤差內。　推翻條件 若校正後仍連續多期出現超出誤差的正差額，且可追溯至同一批井的額外產量，單靠併表就無法解釋該部分營收增量。　引文 xom-pioneer:output
- **多方 · 偏多｜相鄰區塊統一安排井距，使同一地層多採出油氣**　若井距調整減少重複排採或讓原先未充分排採的區域產出油氣，受影響區內新舊井合計的可採量會增加。計入鄰井損失並追蹤後期遞減，可區分額外回收、產量在井間移轉及提前採出三種情形。　預測 若協同在期限內已有成效，協同區每英畝合計累產優勢應延續至較晚的可比月齡，且足以提高同期每英畝淨現金流。這是最終採收率提升的早期訊號。　推翻條件 若新井增產被鄰井減產抵銷，或早期累產優勢隨井齡增加而消失，則觀察結果支持井間移轉或提前採出。若累產優勢保留但新增支出吃掉收益，則推翻現金流上升的預測。　引文 xom-pioneer:acreage
- **空方 · 偏空｜跨原資產邊界的開發整合延宕，使銷售收入遞延**　併表後既有井仍可貢獻產量，但若原定接續投產的井組延後首產，觀察期內可出售的油氣就會減少。比較同區單側井組的進度，可檢驗盆地普遍放慢開發這項競爭解釋。　預測 跨界井組從開工到首產所需時間較長，且截至期限的累計銷量低於按期投產基準，使固定價格營收出現缺口。若公司同時指出跨界協調耽擱進度，才有直接的歸因依據。　推翻條件 若跨界井組依期投產，或其落後幅度與可比單側井組相當，跨界整合延宕的解釋失去支持。若期限內補足銷量，則同期營收缺口的預測失效。　引文 xom-pioneer:acreage、xom-pioneer:output
- 待查　截至研究截點 2024-05-03，所附公告缺少雙方各自的分產品銷量、既有井遞減曲線與交割後收入拆分。130 萬桶油當量／日不能直接換算為收購新增營收。
- 待查　尚缺原資產邊界、實際井距變更、受影響鄰井及井組成本的對應資料。若公開產量只到租區層級，須確認租區範圍足以涵蓋受影響井群。
- 待查　採收率需要同一地層的原始油氣量及最終可採量估計。至 2025-12-31 若只有早期累產資料，採收率是否提高仍待確認。
- 待查　尚缺事前排程與公司對延宕原因的說明。公告中的 2027 年約 200 萬桶油當量／日為較長期初估，無法據此推算 2025 年應投產井數或判定進度落後。
- 來源 [xom-pioneer:acreage](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 來源 [xom-pioneer:output](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 程式檢查 通過，耗時 65.9 秒。

**模型覆核 · 通過**　三條路徑各有可比基準：用雙方同資產範圍檢驗併表、用含鄰井的同月齡累產檢驗井距協同、用事前排程與單側井組檢驗延宕。公告中的 2027 年初估也未被當成近期進度基準。

#### 第 3 輪 · 延伸追問

**問**　選定的傳導要用什麼同口徑井組或單位成本資料驗證？

**提問深度 · 主評 6／8**（2／2／1／1）　同口徑井組切中基期問題，但單位成本本身無法分解併入產量，仍須將井組與資產範圍對齊。

**答**

- **基準 · 基準追問｜跨原邊界開發後，整個井組是否多產**　把跨界新井與兩側鄰井視為一組。若新井只是分流鄰井產量，新井增產會被鄰井減產抵銷。若新井動用額外資源，扣除鄰井損失後，整組累產仍會高於對照組。　預測 若有觀察期內的增量，計入鄰井減產後，跨界井組的累產優勢仍應在連續可比月份超出計量與歸屬誤差，換算的固定價格累計收入也應較高。　推翻條件 若新井累產領先，但納入鄰井後整組累產差額降至誤差內或轉負，井間分流足以解釋新井表現。若整組早期優勢隨月齡消退，則須考慮提前開採。　引文 xom-pioneer:acreage、xom-pioneer:output
- **基準 · 基準追問｜固定產量後，每桶生產成本是否仍下降**　共用設施若減少維護或集輸支出，在固定產量下，相關費用總額與每桶成本都會下降。這提供一個可與採收率改善分開檢驗的獲利來源。　預測 若共用設施帶來節省，啟用後受影響井組在相同產量下的相關費用及每桶現金生產成本，降幅都應大於同期對照井組。　推翻條件 若每桶成本僅在產量增加時下降，固定產量並統一費用分類後，受影響井組的成本降幅與對照組相同或更小，則資料無法支持共用設施帶來額外節省。　引文 xom-pioneer:acreage
- 待查　截至 2024-05-03，所附公告未辨認具體跨界井組、受影響鄰井、共用設施或可比成本。上述兩項機制均待公開資料驗證。
- 待查　即使截至 2025-12-31 有同口徑井組的正累產差額，採收率仍需用同一地層範圍的預估最終可採量除以原始油氣量，並檢查遞減曲線及估計誤差。早期累產僅能檢驗觀察期內是否多產。
- 待查　若公開資料只能取得盆地總產量或部門平均成本，便無法確認原邊界井組的增產或費用變化。公告的 2027 年產量初估也無法補足這兩項比較。
- 來源 [xom-pioneer:acreage](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 來源 [xom-pioneer:output](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 程式檢查 通過，耗時 51.4 秒。

**模型覆核 · 部分通過**　跨界井組累產與固定產量下的成本比較能檢驗併表以外的效果，但只間接回應母假說。仍缺直接的核對步驟：用原 Pioneer 既有井在交割後納入期間的分產品權益淨銷量，對照固定價格下的營收增幅。

#### 第 4 輪 · 自訂立場

**問**　假設初期產量增加完全是帳面併入，且單井產能尚未改善，如何修正獲利假說？

**提問深度 · 主評 7／8**（2／2／1／2）　條件足以暫緩單井協同獲利，併表本身增加多少獲利仍須核對 Pioneer 既有井的可歸屬收入和費用。

**提問深度 · 複評 7／8**（2／2／1／2）　初期併入的產量可以保留在基礎獲利，跨界開發的獲利增量仍待可比井組累產或成本資料。

**答**

- **僅併入已知產量 · 基準｜若初期增量全來自併表，新增營業利益取決於 Pioneer 既有井的利潤**　即使每口井的產能維持原有趨勢，ExxonMobil 仍會從交割日起認列 Pioneer 既有井的收入與費用。相對 ExxonMobil 單體，正的既有井利潤會增加營業利益。改以雙方原有資產合計比較時，這筆利潤已在基準內。　預測 若前提成立且既有井有正利潤，ExxonMobil 相對單體的營業利益將增加。相對雙方合計基準，在校正井齡、新井及停產天數後，固定價格下由額外產量帶來的利益差額應落在計量與歸屬誤差內。若利益差額來自單位成本下降，應歸入成本節省。　推翻條件 若既有井收入不足以覆蓋上述費用，即推翻營業利益增加的預測。若固定雙方資產範圍後，跨原邊界井組連同受影響鄰井的每單位完井長度累產，在相同生產月齡持續優於同層位對照組且超出誤差，即推翻「初期增量全由併表解釋」的前提。此時仍須檢驗是否只是提前採出。　引文 xom-pioneer:output、xom-pioneer:acreage
- 待查　截至 2024-05-03，所附公告缺少 Pioneer 既有井的淨銷量、成本及收購後折耗，無法量化營業利益貢獻或確認其為正。若後續僅揭露上游部門總利益，也無法單獨驗證這批井的利潤。
- 待查　分析師所述的單井產能未改善仍待驗證。若缺少可對應原資產邊界、受影響鄰井、完井長度及停產天數的資料，便無法排除新增鑽井或復產解釋同期產量差額。
- 待查　即使期限內觀察到額外累產，確認採收率提高仍需同一地層範圍的原始油氣量與最終可採量估計。
- 來源 [xom-pioneer:acreage](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 來源 [xom-pioneer:output](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 程式檢查 通過，耗時 30.9 秒。

**模型覆核 · 通過**　把純併表與單井產能未改善保留為待驗前提，將初期營業利益改由 Pioneer 既有井的淨銷售收入扣除成本、稅費、折耗與整合費用估算。也指出缺少分項揭露時，無法確認利益貢獻為正。

#### 第 5 輪 · 延伸追問

**問**　如果公開的是盆地總產量，還要加哪項按井或成本觀察才能排除基期解釋？

**提問深度 · 主評 7／8**（2／2／1／2）　盆地總量留下併表與井組改善的歸因未決，需補固定資產範圍的產量與既有井遞減比較。

**答**

- **僅併入已知產量 · 按井驗量｜固定同一批既有井，檢查連續生產日的產量是否高於原有趨勢**　若營運調整使既有井在相同生產天數內的產量遞減放緩，固定井組就可能比原趨勢多產。將受影響鄰井一併計入，可檢查增量是否由附近井移轉而來。已出售的額外油氣會增加固定價格下的上游銷售收入。　預測 若調整後整組每生產日的產量持續高於對照趨勢，計入鄰井後的累積淨銷量差額也超出計量及歸屬誤差，則該部分收入增量可排除單純併表的解釋。　推翻條件 若校正生產天數後差額消失，或處理井的增產被鄰井減產抵銷，則按井資料不支持這項額外收入。若初期優勢隨後回吐，提前採出仍可解釋觀察結果。　引文 xom-pioneer:output、xom-pioneer:acreage
- **僅併入已知產量 · 按成本驗利｜同一批井若能降低每桶處理費，產量沿原趨勢也能增加利益**　若共用設施降低相同處理量所需的總支出，即使既有井仍沿原曲線生產，ExxonMobil 也可在雙方原有資產合計的基準上增加營業利益。這項結果可推翻「獲利增量全來自併表」的解釋，同時容許分析師對產量的前提成立。　預測 若切換井組的每桶處理費相對對照組下降，且固定處理量後的累計淨節省為正，便可辨認既有井利潤併入以外的營業利益增額。　推翻條件 若未切換井組的每桶費用也同幅下降，或切換井組的節省被新增費用抵銷，則無法將正的營業利益增額歸因於共用設施。　引文 xom-pioneer:acreage
- 待查　截至 2024-05-03，所附公告未辨認已採用營運調整的井組或已切換的設施。若期限內只有盆地總產量及部門平均成本，兩項機制均無法判定。
- 待查　同口徑成本下降只能檢驗獲利來源。要排除產量的併表基期解釋，仍需固定資產範圍後的井組產量差額。
- 待查　截至 2025-12-31，即使同井組累產較高，確認採收率提高仍需同一地層範圍的原始油氣量及最終可採量估計，並檢查後期遞減是否抵銷早期增量。
- 來源 [xom-pioneer:acreage](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 來源 [xom-pioneer:output](https://corporate.exxonmobil.com/news/news-releases/2024/0503_exxonmobil-completes-acquisition-of-pioneer-natural-resources)
- 程式檢查 通過，耗時 46.2 秒。

**模型覆核 · 通過**　提出固定同批既有井、校正生產天數與遞減趨勢並納入鄰井後，觀察是否仍有超出誤差的累產差額。固定處理量後的淨成本節省則用來檢驗獲利來源，產量仍須用井組資料判定。

### Starbucks · qa15

#### 第 1 輪 · 新建報告

**問**　Starbucks 同店下滑且暫停指引，哪些公開訊號能區分低客流與重整成本壓力？

**提問深度 · 主評 6／8**（2／2／1／1）　同店交易量與單列重整費用可分別檢驗需求及成本，仍須指定相同期間的比較口徑。

**答**

- **bull · 美國交易回升帶動同店銷售修復**　相較延續原做法，交易回流增加既有門市銷售，並有助攤薄固定成本。　預測 美國同店銷售年增率高於 −6%，且同店交易筆數年增率為正。　推翻條件 同期美國同店銷售年增率為 −6% 或更低，或同店交易筆數年增率為零或負值。　引文 sbux-prelim:drivers、sbux-prelim:sales
- **base · 中國同店銷售延續年減**　沿用公告時的營運條件，中國既有門市銷售持續低於上年同期。　預測 FY2025 第一季中國同店銷售年增率仍低於零。　推翻條件 FY2025 第一季中國同店銷售年增率為零或正值。　引文 sbux-prelim:drivers、sbux-prelim:sales
- **bear · 新增重整費用拖累全年利益率**　相較維持既有支出，額外費用先壓低營業利益，即使同店銷售改善，全年利益率仍可能下滑。　預測 全年合併營業利益率下降，公司指出新增重整費用是降幅來源之一。　推翻條件 全年合併營業利益率持平或上升，或公司明確說明 FY2025 重整費用未較 FY2024 增加。　引文 sbux-prelim:drivers、sbux-prelim:guidance
- **wait · 等待美國交易與客單價拆分**　若交易筆數持續下滑，較高客單價可使同店銷售跌幅收斂。此時銷售改善對客流修復的支持有限。　預測 在同店跌幅收斂的條件下，美國平均客單價年增率為正，交易筆數年增率仍為負。　推翻條件 同一條件下，FY2025 第一季美國平均客單價年增率為零或負值，或交易筆數年增率為零或正值。　引文 sbux-prelim:sales、sbux-prelim:drivers
- 待查　投入內容與顧客反應之間缺乏可量化的因果證據。
- 待查　同店銷售本身無法拆分景氣、價格及競爭各自的影響。
- 待查　公告僅確認過去加碼投入及暫停指引，重整費用的規模與性質仍待揭露。
- 待查　若業績稿只列同店銷售，仍需美國同店交易筆數與客單價的公開拆分才能判讀。
- 來源 [sbux-prelim:drivers](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 來源 [sbux-prelim:guidance](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 來源 [sbux-prelim:sales](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 程式檢查 通過，耗時 81.4 秒。

**模型覆核 · 通過**　以美國同店交易筆數與客單價拆解銷售疲弱，並以全年營業利益率及公司對重整費用的歸因檢驗成本壓力。新增重整費用仍屬假設，若公司未拆分費用，成本歸因仍待確認。

#### 第 2 輪 · 展開多立場

**問**　請分別發展客流回升、促銷支出壓毛利與各地區分化的敘事。

**提問深度 · 主評 5／8**（2／1／1／1）　客流、促銷與地區分化可能同時發生，需用地區別交易量、客單與毛利來衡量各自影響。

**答**

- **多方 · 看多｜美國交易筆數回升，帶動同店銷售改善**　同店銷售取決於交易筆數與平均客單價。將兩者分拆，可辨別銷售改善來自更多交易，還是每筆消費金額提高。　預測 美國同店銷售年增率高於負 6%，且交易筆數年增率的改善對銷售回升的貢獻大於客單價。　推翻條件 若同店銷售回升，交易筆數年增率卻持平或惡化，而客單價上升足以解釋增幅，則推翻客流主導回升的解釋。　引文 sbux-prelim:drivers、sbux-prelim:sales
- **空方 · 看空｜促銷讓利換不到足夠增量交易，美國門市毛利率下滑**　既有顧客若以折扣購買原本就會購買的商品，每筆交易留下的毛利便會減少。核對折扣對實收售價的影響，可與低客流造成固定成本分攤上升、重整費用壓低營業利益等解釋區分。　預測 若公司確認加深折扣，促銷季度的美國門市毛利率將低於上年同期，且公司披露的價格或成本分析可辨認出讓利的負面貢獻。　推翻條件 若公司確認折扣增加，但同口徑毛利率持平或上升，且揭露增量交易毛利已覆蓋讓利，則推翻此機制。若僅披露營業利益率下滑，毛利假說仍待驗證。　引文 sbux-prelim:drivers
- **基準 · 基準｜中國競爭壓力延續，中美同店銷售走勢分化**　在中美交易筆數年增率接近的季度，比較客單價對同店銷售差距的貢獻。公司若另披露中國當地的定價或商品組合受競爭影響，才能進一步將差距歸因於競爭。　預測 中美同店銷售差距維持負值，未持續朝零收斂。在兩地交易筆數走勢接近的季度，中國較弱的客單價可解釋大部分差距。　推翻條件 若中國客單價年增率追平或超過美國，剩餘銷售差距主要來自交易筆數，則推翻客單價機制。若中美銷售差距持續收斂至零，亦推翻分化延續的預測。　引文 sbux-prelim:drivers、sbux-prelim:sales
- 待查　截至 2024-10-22，所附披露缺少中美第四季交易筆數與客單價分項。交易筆數可衡量購買次數，但要區分到店人數增加與既有顧客購買更頻繁，仍需顧客層級資料。
- 待查　加碼投入的用途、折扣會計處理及美國門市毛利率尚待確認。若後續僅有合併費用或營業利益率，促銷對門市毛利的影響仍無法單獨量化。
- 待查　Starbucks 因執行長交接及營運情況暫停 2025 財年指引（sbux-prelim:guidance）。判斷重整成本是否主導獲利下滑，仍需同季重整費用金額、認列科目，以及剔除該費用後的營業利益率年比。
- 待查　中美客單價差異也可能來自當地景氣、定價或商品組合。若公司未拆解這些因素，公開數字只能驗證地區分化，無法單獨確認競爭的貢獻。
- 來源 [sbux-prelim:drivers](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 來源 [sbux-prelim:sales](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 程式檢查 通過，耗時 48.8 秒。

**模型覆核 · 通過**　三條敘事各有對應的公開檢驗。中美同店年增率差距為負 8 個百分點，計算正確。促銷假說須有折扣及同口徑門市毛利率資料，合併營業利益率不足以驗證。

#### 第 3 輪 · 延伸追問

**問**　沿選中的假說，同店交易量和平均客單哪種組合才能改變目前看法？

**提問深度 · 主評 8／8**（2／2／2／2）　同區同店的交易量及客單可驗證銷售改善由哪一項帶動，以及客單下降是否抵銷交易回升。

**答**

- **多方 · 維持多方的條件｜客單下降後，新增交易仍能帶動同店銷售轉正**　客單下降時，每筆新增交易帶來的銷售額也較低，因此交易增幅必須大於客單降幅的絕對值，才可能讓同店銷售轉正。這組結果可以排除客單上升帶動銷售轉正的解釋。若要進一步歸因於促銷，仍需折扣或商品組合的公開拆解。　預測 若客單年減而交易增幅超過門檻，美國同店銷售將從基準季的年減 6% 轉為年增，可增強交易量足以支撐銷售復甦的看法。　推翻條件 若客單年減且交易雖增、增幅卻低於門檻，同店銷售仍會年減。即使跌幅已小於 6%，也只支持銷售改善，尚不足以增強對銷售轉正的看法。交易增幅恰達門檻時，銷售持平。　引文 sbux-prelim:drivers、sbux-prelim:sales
- **多方 · 轉趨觀望的條件｜客單上升掩蓋交易持續惡化**　用基準季的客單價年增率搭配觀察季的交易筆數年增率，估算客單表現若未改善時的同店銷售。若估算結果仍年減至少 6%，實際跌幅卻收窄，則客單改善足以解釋表面復甦。定價、品項組合與每筆購買件數均可能提高客單。　預測 實際同店銷售年增率高於負 6%，但固定客單表現後的估算值仍在負 6% 或以下，且交易筆數年增率沒有改善。出現這組結果時，對客流帶動復甦的看法轉為觀望。　推翻條件 若交易筆數年增率改善，且沿用基準季客單價年增率仍足以讓估算的銷售跌幅小於 6%，則交易改善本身已能帶動跌幅收窄，可推翻客單改善才使銷售回升的解釋。　引文 sbux-prelim:drivers、sbux-prelim:sales
- 待查　截至 2024-10-22，所附披露僅提供美國同店銷售初步年減 6%，缺少交易筆數與平均客單價的基準季拆解。若公開分項經四捨五入且結果貼近門檻，應以公司披露的同店銷售增幅判定是否轉正，分項貢獻則保留不確定性。
- 待查　交易筆數只衡量購買次數。要區分顧客人數回升與既有顧客增加購買頻率，仍缺顧客人數或回購頻率資料。平均客單變動的成因也需定價、折扣、商品組合或每筆件數佐證。
- 待查　交易量與客單可檢驗銷售復甦，對重整成本的判斷仍缺同季費用金額、認列科目及可比營業利益率。
- 來源 [sbux-prelim:drivers](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 來源 [sbux-prelim:sales](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 程式檢查 通過，耗時 41.2 秒。

**模型覆核 · 通過**　沿用母假說的美國同店年減 6% 基準，另算出客單下降時銷售轉正所需的交易增幅，並用固定基準季客單增速的情境檢驗跌幅收窄是否由交易改善帶動。基準季分項缺口交代明確。

#### 第 4 輪 · 自訂立場

**問**　假設門店服務改善但折扣不加碼，預期哪個公開經營指標先變化？

**提問深度 · 主評 6／8**（2／2／1／1）　固定折扣可聚焦服務效果，還要指定等候時間與交易筆數的觀察窗才能檢驗哪一項先變化。

**答**

- **先改善服務 · 服務改善若能留住排隊顧客，美國同店交易筆數年增率應先回升**　若較短的隊伍讓原本會離開的顧客完成購買，在相同來客量下也能增加交易筆數。等候時間是服務改善的直接訊號；在同店銷售分項中，預期最先反映的是交易筆數年增率。這將選中假說的檢驗點從「新增交易能否抵銷客單下降」提前到「服務改善後是否出現更多成交」。　預測 在首次可確認等候縮短且折扣未加碼的季度，美國同店交易筆數年增率高於基準季，而平均客單價年增率尚未改善。若客單價年增率大致持平，同店銷售跌幅應小於 6%。　推翻條件 若可確認等候縮短且折扣未加碼，但美國同店交易筆數年增率持平或惡化，平均客單價年增率卻先回升並帶動銷售改善，便推翻「交易筆數先改善」的預測。若交易回升時折扣也已加深或擴大，則分析師的折扣前提失效，促銷仍可解釋新增交易。　引文 sbux-prelim:drivers、sbux-prelim:sales
- 待查　截至研究截點，所附披露缺少美國基準季交易筆數與客單價分項，也未確認服務改善或折扣未加碼。客單持平仍可能是折扣、定價與商品組合互相抵銷的結果。
- 待查　若交易筆數與客單價年增率在同一季改善，季度資料無法判定季內先後。即使交易先回升，仍需可比門市的來客量、等候時間或放棄購買比例，才能區分來客增加與排隊流失減少。
- 待查　交易與同店銷售只能檢驗需求端。判斷服務改善或重整對營業利益率的影響，仍缺同季門市人力成本、重整費用及其認列科目。
- 來源 [sbux-prelim:drivers](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 來源 [sbux-prelim:sales](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 程式檢查 通過，耗時 28.4 秒。

**模型覆核 · 通過**　承接母假說的交易量機制，預測在等候時間縮短且折扣未加碼的條件下，美國同店交易筆數年增率先改善。若交易與客單同季改善，已指出季度資料無法判定季內先後。

#### 第 5 輪 · 延伸追問

**問**　若美國交易回升而中國同店仍弱，哪些資料能防止把分區訊號外推到全球？

**提問深度 · 主評 7／8**（2／2／1／2）　美中表現相反時，應以各市場同口徑交易變動及區域權重判定能否更新全球趨勢。

**答**

- **先改善服務 · 美國交易回升若能帶動全球同店銷售改善，須先通過地區銷售權重檢驗**　先用美國交易筆數與客單價檢查當地銷售，再看各地對全球同店銷售的加權貢獻如何改變。中國即使仍年減，只要跌幅較 14% 收窄，在權重相近時也能推動全球年增率改善。分析師提出的「服務改善且折扣未加碼」只影響美國交易回升的歸因，全球效果另取決於地區權重與其他市場表現。　預測 若美國帶動全球改善，全球同店銷售年增率應高於負 7%，且美國應是加權貢獻改善最多的地區。全球銷售仍可年減。　推翻條件 若美國交易回升，但全球同店銷售年增率等於或低於負 7%，則全球改善的預測失效。若全球跌幅收窄，但中國或其餘市場的加權貢獻改善更多，則推翻美國主導的歸因。　引文 sbux-prelim:sales
- **先改善服務 · 若中國同店疲弱主要來自客單下降，全球銷售改善仍可能缺乏跨市場的交易回升**　同店銷售額等於交易筆數乘以平均客單價。若中國交易量已持穩，每筆消費下降仍可使同店銷售年減。因此，美國交易回升與中國銷售下滑可以同時出現。要判斷交易復甦是否擴及其他市場，應跨地區比較交易筆數，並逐地檢查客單價。　預測 在符合該情境的季度，中國交易筆數持平或年增，但客單價降幅足以使同店銷售額低於上年同期。　推翻條件 若中國客單價持平或年增，而交易筆數下滑足以解釋同店銷售年減，則推翻客單下降的解釋。若兩項都下降，則須量化各自貢獻，且交易量持穩的預測已失效。　引文 sbux-prelim:drivers、sbux-prelim:sales
- 待查　截至 2024-10-22，所附披露缺少美國及中國基準季的交易筆數與客單價分項。判定美國交易「回升」須比較兩季年增率，單季交易仍年減也可能代表跌幅收窄。
- 待查　全球同店銷售實績可直接檢驗全球是否改善。若公司僅公布全球、美國與中國增幅，地區主導程度仍缺其餘市場資料及可比門市銷售權重。判斷交易改善涵蓋多少市場，另需逐市場交易數據。
- 待查　服務改善與折扣未加碼均為分析師前提。即使美國交易先改善，仍需同口徑的尖峰等候時間、來客成交率及促銷深度與範圍，才能區分服務改善、來客增加與促銷的效果。中國客單下降亦需定價、折扣與商品組合資料才能歸因。
- 待查　若要把地區需求訊號連到全球獲利，仍缺同季重整費用、認列科目及剔除該費用後的可比營業利益率。
- 來源 [sbux-prelim:drivers](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 來源 [sbux-prelim:sales](https://about.starbucks.com/press/2024/starbucks-reports-preliminary-q4-and-full-fiscal-year-2024-results/)
- 程式檢查 通過，耗時 46.2 秒。

**模型覆核 · 通過**　將母假說的服務歸因限定在美國。全球同店實績可檢驗整體是否改善，地區主導程度須查其餘市場與可比門市銷售權重，全球交易回升則須查全球交易數或按上年同期交易筆數加權的各市場分項。

### Visa · qa16

#### 第 1 輪 · 新建報告

**問**　Visa 遭到扣帳卡業務起訴後，如何區別指控、可能的合約改動與已披露的全球營收？

**提問深度 · 主評 5／8**（2／1／1／1）　分清指控、可能改約及全球收入三個層次，仍需指定生效條款或美國扣帳卡路由資料以驗證傳導。

**答**

- **bull · 既有合約獲過渡安排**　若可沿用原條款，訴訟不會迫使 Visa 在約期中重談這批承諾，近期收入因強制改約而受損的風險降低。　預測 有效條文明定既有合約可沿用該承諾至原到期日。　推翻條件 同期有效條文明定同一範圍的既有合約須於原到期日前修改或取消該承諾。　引文 visa-doj:allegation、visa-doj:contracts
- **base · 全球資料處理收入延續成長**　提告本身未揭示交易或費率已變。以未發生重大營運變化為基準，可檢查全球收入原有的成長方向是否延續。　預測 Visa 公布的全球資料處理收入同比成長。　推翻條件 同季同口徑全球資料處理收入同比持平或下降。　引文 visa-q3:baseline、visa-doj:allegation
- **bear · 改約後實際轉移路由**　同一批交易分配給 Visa 的比例下降，減少可收取處理費的筆數，使收入低於未改約且路由延續的情境。　預測 改約後首個完整季度，同一批受改約交易的 Visa 路由占比低於改約前最後一個完整季度。　推翻條件 同一批交易在相同兩季的 Visa 路由占比持平或上升。　引文 visa-doj:contracts、visa-q3:baseline
- **wait · 等待生效條文釐清續約範圍**　若續約時必須放寬承諾，客戶可重新分配交易，Visa 後續處理收入取決於實際選擇；若可照原條款續約，該處置引發重新分配的依據減弱。　預測 待驗情境為生效條文明定相關合約續約時須放寬交易量承諾。　推翻條件 同期生效條文明定同一範圍的合約可按原交易量承諾續約。　引文 visa-doj:allegation、visa-doj:contracts
- 待查　過渡安排是假設。即使條文明確，仍需交易資料才能判斷實際收入。
- 待查　全球成長可掩蓋美國扣帳卡收入流失，全球下降也可能來自其他業務。
- 待查　若公開文件只有條款，仍缺實際路由結果；此時需非公開處理紀錄才能檢驗。
- 待查　案件時程未披露。若截至覆核日仍無明確處置，續約問題維持待驗。
- 來源 [visa-doj:allegation](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-doj:contracts](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-q3:baseline](https://www.sec.gov/Archives/edgar/data/1403161/000140316124000040/q32024earningsrelease.htm)
- 程式檢查 通過，耗時 82.1 秒。

**模型覆核 · 通過**　清楚區分司法部指控、假設中的合約改動與已披露的全球收入。法院命令或生效和解可驗證改約時點，實際改道與收入影響則仍缺同批交易的可比路由資料及費率。

#### 第 2 輪 · 展開多立場

**問**　展開合約修改、程序持續以及競爭路由改變的劇本，保持美國扣帳卡範圍。

**提問深度 · 主評 6／8**（2／2／1／1）　把程序持續、條款變動與實際路由分開並保留美國扣帳卡範圍，仍須固定受影響交易及生效期間。

**答**

- **多方 · 偏多｜合約放寬後，處理成本優勢帶來新增路由量**　條款放寬只提供選擇空間。若較低的處理總成本使原本走其他網路的交易轉入 Visa，且新增交易收入足以抵銷降價，美國扣帳卡資料處理收入才會增加。　預測 改約商戶的 Visa 路由占比相對對照組上升，成本比較支持轉入 Visa，計入費率優惠後的處理收入也高於原條款基準。　推翻條件 若改約商戶的 Visa 路由占比相對對照組下降，成本優勢帶動轉入的解釋即失效。若占比上升但費率優惠吃掉全部增量收入，偏多的財務判斷亦失效。　引文 visa-doj:contracts
- **基準 · 基準｜訴訟程序持續，原條款下的交易收入延續**　若交易量承諾及計費方式按原條款履行，在交易量與組合相同的比較下，程序推進本身對 Visa 美國扣帳卡資料處理收入的直接增減為零。　預測 截至期限，公開履約資料支持原條款持續適用，固定交易量和組合後的處理收入差額為零。　推翻條件 若公開文件確認業者已執行新條款，且相同交易按新舊條款計算出不同收入，即使案件仍在審理，基準劇本也失效。若只查到程序文件，履約狀態仍待確認。　引文 visa-doj:allegation、visa-doj:contracts、visa-q3:baseline
- **空方 · 偏空｜交易量承諾放寬後，商戶將既有交易轉往其他網路**　若原承諾使商戶為達交易量門檻而選用 Visa，門檻放寬後，既有交易可轉往其他網路。即使商戶的扣帳卡交易總量持平，Visa 仍會少收轉出交易的處理費。　預測 條款放寬後，原受門檻約束商戶的 Visa 路由占比相對對照組下降，其他網路占比同步上升，Visa 的相關處理收入低於維持原路由的基準。　推翻條件 若門檻放寬後，原受約束商戶的 Visa 路由占比相對對照組持平或上升，則交易轉出的解釋失效。若只有 Visa 筆數與商戶總交易量同步下降，尚不足以確認競爭網路取得交易。　引文 visa-doj:contracts
- 待查　截至 2024-09-24，所附司法部披露支持已提起民事訴訟及指控內容。違法認定、已生效的合約修改與實際路由變化均缺乏確認。
- 待查　缺少可配對的美國扣帳卡合約、門檻是否實際約束路由的紀錄、商戶交易總量、分網路筆數及費率。偏多與偏空劇本的收入幅度均待驗證。
- 待查　所附 Visa 財報只有全球口徑。若截至 2025-12-31 仍只有全球收入或訴訟程序更新，美國扣帳卡收入效果應列為未能判定。
- 來源 [visa-doj:allegation](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-doj:contracts](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-q3:baseline](https://www.sec.gov/Archives/edgar/data/1403161/000140316124000040/q32024earningsrelease.htm)
- 程式檢查 通過，耗時 52.7 秒。

**模型覆核 · 通過**　三個劇本均限於美國扣帳卡，並將改約、原條款持續履行及路由轉移列為待驗。以條款未變的相似商戶作對照，配對改約前後的路由占比與費率，可檢驗交易轉移及其收入效果。

#### 第 3 輪 · 延伸追問

**問**　下一份何種法院或公司文件會真正觸發選中機制的更新？

**提問深度 · 主評 6／8**（2／2／1／1）　鎖定法院或公司公開文件作為判斷觸發點，仍需具體要求改約生效日、受影響交易及實際路由觀察。

**答**

- **多方 · 偏多｜已執行的改約附件若證實門檻曾限制路由，才上修新增處理收入的判斷**　先驗證改約是否擴大可選交易範圍，再檢驗成本優勢。若原門檻從未約束路由，放寬條文便無法解釋其後的占比變動。若門檻確實有約束力，且執行改約後原走其他網路的交易開始選用 Visa，才有可歸因於改約的新增筆數。　預測 若修約解除原有約束，可逐筆選路的交易比例應先於或隨路由設定啟用而上升。其後，在 Visa 總成本較低的新增可選交易中，Visa 占比應相對對照組上升，計入讓利後的處理收入也應高於原條款基準。　推翻條件 若履約紀錄顯示原門檻從未限制選路，或啟用後可選比例持平，即推翻「改約開放新增交易」的解釋。若可選比例上升，但 Visa 占比相對對照組持平或下降，或讓利後收入未高於基準，則偏多收入判斷失效。　引文 visa-doj:allegation、visa-doj:contracts、visa-q3:baseline
- 待查　截至研究截點，所附司法部文件確認民事訴訟及交易量承諾的指控。違法認定、已簽署修約、原門檻實際約束了哪些交易，以及新路由設定是否啟用，均缺乏公開確認。
- 待查　若下一份文件只確認修約生效，可更新合約狀態。仍須有可配對的路由與費率資料，才能判定收入方向。若至 2025-12-31 仍缺這些資料，財務效果維持未能判定。
- 待查　Visa 2024 年第三財季合併淨營收為 89 億美元，年增 10%，資料處理收入為 45 億美元，年增 9%。兩者均為全球口徑，缺少受約美國扣帳卡交易的收入拆分。
- 來源 [visa-doj:allegation](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-doj:contracts](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-q3:baseline](https://www.sec.gov/Archives/edgar/data/1403161/000140316124000040/q32024earningsrelease.htm)
- 程式檢查 通過，耗時 30.2 秒。

**模型覆核 · 通過**　具體指出已簽署修約及履約、路由附件可更新母假說，並區分修約生效、可選交易增加及讓利後收入增加所需的證據。原門檻從未限制選路，或啟用後可選比例未升，都可推翻改約擴大選路空間的機制。

#### 第 4 輪 · 自訂立場

**問**　假設訴訟持續但商戶條款在研究期間維持，應如何推演交易量與處理收入？

**提問深度 · 主評 6／8**（2／2／1／1）　條款維持提供一條可比較的路徑，但交易總量、Visa 路由占比及實收費率仍各自可能變動。

**答**

- **程序期間條款維持 · 條款維持｜若路由占比與費率也穩定，Visa 處理筆數與收入將隨商戶交易量變動**　對每組可比交易，商戶扣帳卡總筆數乘以 Visa 處理占比，即為 Visa 處理筆數，再乘以每筆實收處理費，即得該組處理收入。若占比與費率維持基期水準，總筆數增加或減少會使該組處理收入同比例增減。商戶條款維持本身無法決定交易量方向。　預測 同組商戶扣帳卡總筆數若增加，Visa 處理筆數及收入將按基期占比與費率增加。總筆數若減少，兩者亦隨之減少。將各組當期總筆數代入後，實際收入與推算收入的差額應接近零。　推翻條件 若公開文件顯示研究期內訴訟已終結，或適用商戶的交易量承諾已變更並生效，分析師前提即失效。若條款確實維持，但同組商戶總筆數持平而 Visa 處理占比下降，則路由轉移可解釋筆數差額。若占比亦持平而每筆實收處理費下降，則費率或折讓可解釋收入短差。兩種結果均推翻僅靠商戶交易量解釋收入的假說。　引文 visa-doj:allegation、visa-doj:contracts、visa-q3:baseline
- 待查　截至研究截點，司法部披露確認已提起民事訴訟，並指稱 Visa 以交易量承諾約束商戶、收單機構與發卡機構。違法認定、條款的實際約束程度及其後是否維持，均缺少確認。
- 待查　分析師提出的情境僅作為待驗證前提。只有程序更新或期間內未見修約公告，仍不足以確認原條款持續適用，也無法據以推定路由占比或費率穩定。
- 待查　Visa 2024 年第三財季的合併淨營收為 89 億美元，年增 10%，資料處理收入為 45 億美元，年增 9%，均為全球口徑。若至 2025-12-31 仍缺少可配對的美國扣帳卡筆數、路由占比與實收費率，該批交易的收入效果應維持未能判定。
- 來源 [visa-doj:allegation](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-doj:contracts](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-q3:baseline](https://www.sec.gov/Archives/edgar/data/1403161/000140316124000040/q32024earningsrelease.htm)
- 程式檢查 通過，耗時 33.2 秒。

**模型覆核 · 通過**　將訴訟持續與條款維持保留為假設，指出交易量方向仍待觀察。按同組總筆數、Visa 處理占比及每筆實收費建立基準，可檢驗收入變動能否單由商戶交易量解釋。

#### 第 5 輪 · 延伸追問

**問**　若 Visa 只更新全球資料處理收入，還缺哪項同口徑證據才能估美國扣帳卡影響？

**提問深度 · 主評 8／8**（2／2／2／2）　以全球資料處理收入為已知限制，清楚把美國扣帳卡歸因留待該業務的同口徑處理筆數和實收費率。

**答**

- **程序期間條款維持 · 條款維持下，若路由轉向其他網路，Visa 的美國扣帳卡處理收入將低於基準**　若收單機構在原條款允許的範圍內改選其他網路，即使商戶扣帳卡總筆數持平，Visa 仍可能少處理一部分交易。以當期全網路總筆數控制需求，再以固定費率衡量轉出筆數的收入效果，可檢驗路由變動能否解釋前一假說留下的收入差額。　預測 若路由轉移成立，設定調整後，適用交易的 Visa 處理占比應低於基準，其他網路占比應相應上升。若每筆實收費維持，Visa 在這批交易的處理收入應低於按原設定推算的金額，即使其全球資料處理收入同期成長亦然。　推翻條件 若調整後 Visa 占比相對基準持平或上升，路由轉出便無法解釋收入短差。若占比下降但每筆實收費上升足以抵銷筆數損失，收入低於基準的預測即失效。若案卷顯示訴訟已終結，或相關商戶條款已改動並生效，則分析師前提失效。　引文 visa-doj:allegation、visa-doj:contracts、visa-q3:baseline
- 待查　截至研究截點，司法部已提起民事訴訟，並指稱 Visa 以交易量承諾約束交易對手。所附披露未確認違法認定、條款在研究期間持續適用，或收單機構已調整路由。
- 待查　Visa 2024 年第三財季的資料處理收入為 45 億美元，年增 9%；合併淨營收為 89 億美元，年增 10%。兩者均為全球口徑，缺少美國扣帳卡收入拆分及受觀察商戶的涵蓋率，無法由全球增幅換算本案影響。
- 待查　若截至 2025-12-31 只有受影響商戶的 Visa 筆數，仍缺全網路總筆數以區分需求與路由，也缺每筆實收處理費以估算收入。即使取得完整的商戶對帳，將結果歸因於訴訟仍需公開文件連結訴訟與選路決策。
- 來源 [visa-doj:allegation](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-doj:contracts](https://www.justice.gov/archives/opa/pr/justice-department-sues-visa-monopolizing-debit-markets)
- 來源 [visa-q3:baseline](https://www.sec.gov/Archives/edgar/data/1403161/000140316124000040/q32024earningsrelease.htm)
- 程式檢查 通過，耗時 32.6 秒。

**模型覆核 · 通過**　準確指出全球收入更新仍缺同一批美國商戶、同類扣帳卡交易、同期的全網路與分網路筆數及 Visa 每筆實收費。這些資料可區分需求、路由與費率效果，將變動歸因於訴訟則另需連結訴訟與選路決策的證據。

### Johnson & Johnson · qa17

#### 第 1 輪 · 新建報告

**問**　Johnson & Johnson 併購 Shockwave 後，IVL 產品採用、分部併表與交叉銷售如何分開？

**提問深度 · 主評 6／8**（2／2／1／1）　產品採用、交叉銷售及會計併表可分開建模，仍缺可比期間的院所用量與收入基準。

**答**

- **bull · 既有通路促成 IVL 常規使用**　新院所的重複使用可帶來補購，使 IVL 營收高於單純承接原有業務的情境。　預測 期間內至少一家符合條件，可驗證新增採用的路徑。　推翻條件 公司明確確認同期符合上述通路及常規使用條件的新增院所為零。　引文 jnj-shockwave-close:portfolio
- **base · 原有銷售隨交割納入報表**　即使客戶及使用頻率維持原狀，取得控制後的銷售仍會增加 Johnson & Johnson 報表營收。　預測 同期併入的 Shockwave 營收大於零。　推翻條件 公司明確揭露同期併入的 Shockwave 營收為零。　引文 jnj-shockwave-close:portfolio
- **bear · 整合支出壓低當期稅前利益**　在相同銷售基礎下，可歸屬本案的當期整合費用直接減少稅前利益。　預測 同期可歸屬本案的當期整合費用大於零。　推翻條件 公司明確揭露同期本案當期整合費用為零。　引文 jnj-shockwave-close:portfolio、jnj-shockwave-terms:terms
- 待查　交割公告未提供院所基期或承諾公布使用數據。
- 待查　分部成長若涵蓋其他產品或收購，不能單獨識別 Shockwave 的貢獻。
- 待查　尚無整合支出承諾或按個案拆分的費用金額。
- 待查　待 Johnson & Johnson 在截至 2025 年第三季的業績說明或投資人公告中，點名既有心血管產品，並說明 Shockwave 通路是否促成該產品的新增採購。確認新增採購可支持交叉銷售機制，仍需交付、認列期間及金額才能判斷營收影響。若公司明確確認同期新增採購為零，才可排除同期該項貢獻。現有資料僅揭露產品組合互補，尚無可追蹤的具名產品或通路指標。
- 來源 [jnj-shockwave-close:portfolio](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-Completes-Acquisition-of-Shockwave-Medical/default.aspx)
- 來源 [jnj-shockwave-terms:terms](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-to-Acquire-Shockwave-Medical/default.aspx)
- 程式檢查 通過，耗時 76.3 秒。

**模型覆核 · 通過**　以新增院所的常規使用驗證採用，以收購附註檢查併表貢獻，並指出分部總增速無法拆出 Shockwave。交叉銷售也有明確的查核缺口，須等公司揭露 Shockwave 通路是否促成具名既有產品的新增採購。

#### 第 2 輪 · 展開多立場

**問**　請從心血管介入的產品採用、新客戶通路和只反映併表三種角度展開情境。

**提問深度 · 主評 6／8**（2／2／1／1）　情境能分開既有院所用量、新院通路及併表，還須指定可定位到院所的採用或訂單資料。

**答**

- **多方 · 產品採用｜既有院所增加 IVL 使用，帶動產品營收**　Johnson & Johnson 已揭露 IVL 補充其心血管介入器材組合。若同一批院所在併購後使用更多 IVL，這批院所就能帶來額外產品營收。固定院所名單可排除新增客戶的貢獻，採用完整可比期間則可排除併表月數差異。　預測 同一批既有院所的每院 IVL 使用量與可比 IVL 營收均高於基期。　推翻條件 同院每院使用量持平或下降，即使整體 IVL 營收上升，也會推翻既有院所加深採用的解釋。若使用量上升但同院營收持平或下降，則營收預測失效。　引文 jnj-shockwave-close:portfolio
- **觀望 · 新客戶通路｜首購院所是否由 Johnson & Johnson 通路帶入**　產品組合的互補性提供交叉銷售的機會。若原通路促成首購，受引介院所的首購率應高於條件相近、未受引介的院所。這項比較可檢驗自然拓客能否解釋新增訂單，首購定義則排除舊客增加用量。　預測 若交叉銷售有效，受引介組的首購率將高於可比組，超出自然拓客水準的首購將帶來正的增量 IVL 營收。　推翻條件 若受引介組的首購率等於或低於可比組，首購率差就無法支持這條增收機制。若只公布新增院所總數，通路歸因仍待確認。　引文 jnj-shockwave-close:portfolio
- **基準 · 只反映併表｜納入既有銷售即可提高分部報告營收**　即使 IVL 的銷售規模維持基期水準，多納入數月既有銷售也能對分部報告營收年增額產生正貢獻。比較期逐步涵蓋完整併表期間後，這項月數差異便會消失。　預測 併表月數較多的季度出現正的收購範圍貢獻。調成相同月數後，IVL 營收持平；兩期皆完整併表後，月數差異的貢獻歸零。　推翻條件 若兩期皆完整併表後，公開數據仍顯示同口徑 IVL 營收成長，併表月數便不足以解釋全部增量。後續須以量價及客戶資料辨別來源。　引文 jnj-shockwave-close:portfolio、jnj-shockwave-terms:terms
- 待查　截至 2024-05-31，所附公告確認交易完成、產品組合互補及交易條件。既有院所的 IVL 使用量、實現售價與營收基準仍缺。
- 待查　新客戶通路的確認需要交易前客戶重疊情形、引介來源與首購訂單。單一成功案例可證明該院首購，無法估算整體通路增量。
- 待查　若截至 2025-12-31 只取得分部總營收或全部收購案的合計貢獻，Shockwave 併表金額與 IVL 可比成長仍無法分別驗證。
- 來源 [jnj-shockwave-close:portfolio](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-Completes-Acquisition-of-Shockwave-Medical/default.aspx)
- 來源 [jnj-shockwave-terms:terms](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-to-Acquire-Shockwave-Medical/default.aspx)
- 程式檢查 通過，耗時 52.2 秒。

**模型覆核 · 通過**　三種情境各有可區分的比較基準，包括固定院所的每院用量、受引介與可比未受引介院所的首購率，以及相同併表月數下的營收。這些資料均列為待查，且首購率比較可檢驗自然拓客的解釋。

#### 第 3 輪 · 延伸追問

**問**　哪一個公開且可定位的指標能驗證新增採用，並避開把收購對價當營收？

**提問深度 · 主評 6／8**（2／2／1／1）　題目聚焦實際 IVL 採用，仍須明訂是追蹤既有院所使用量或新院所首例，並區分使用與付費。

**答**

- **多方 · 新增採用｜以首次完成 IVL 病例的院所數驗證採用擴大**　每家完成首例的院所使 IVL 使用院所增加一家。這項指標可排除既有院所增加病例及併表月數增加兩種解釋。若新院另有付費採購並由 Johnson & Johnson 認列收入，新增採用才會帶動該批院所的 IVL 營收。　預測 至少可核實一家交易後首次完成 IVL 病例的院所。若付費採購亦形成增量，該批院所的可比 IVL 淨營收將高於交易前等長期間。　推翻條件 若找到院方交易前已有 IVL 病例的紀錄，即剔除該院。若完整可比資料顯示首次採用院所數為零，新增採用假說失效。若已確認首例，但該批院所可比淨營收持平或下降，則營收預測失效。　引文 jnj-shockwave-close:portfolio、jnj-shockwave-terms:terms
- 待查　截至 2024-05-31，所附公告可定位交易完成、IVL 產品及交易條件，未提供具名院所首例。若後續只有零星公告，核實家數僅是下限，查無公告也無法判定新增採用為零。
- 待查　首例可驗證臨床採用。要歸因於交叉銷售，仍缺該院原有 Johnson & Johnson 客戶關係、通路引介及後續首購紀錄。
- 來源 [jnj-shockwave-close:portfolio](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-Completes-Acquisition-of-Shockwave-Medical/default.aspx)
- 來源 [jnj-shockwave-terms:terms](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-to-Acquire-Shockwave-Medical/default.aspx)
- 程式檢查 通過，耗時 26.1 秒。

**模型覆核 · 部分通過**　具日期的院方首例公告可逐院驗證首次採用，也正確排除收購對價與企業價值。首例家數只衡量採用廣度，對母假說所問的既有院所每院用量是否增加，仍缺固定院所的可比用量查核。

#### 第 4 輪 · 自訂立場

**問**　假設現有院所的採購通路重疊、新採用很少，哪個增量機制須下修？

**提問深度 · 主評 7／8**（2／2／1／2）　通路重疊及新採用稀少直接削弱新院交叉銷售，仍須以舊客戶及首筆付費採購紀錄確認幅度。

**答**

- **既有院所重疊 · 若通路高度重疊且新採用稀少，應下修新院交叉銷售的 IVL 增量營收**　交易公告確認 IVL 補充 Johnson & Johnson 的心血管介入器材組合。要把前一分支的具名首例歸因於交叉銷售，還須查明該院原為 Johnson & Johnson 客戶、引介促成新增訂單，以及公司認列的銷售額。若原本可新增的客戶很少，應下修這條通路的新院營收貢獻。既有 IVL 院所增加用量及分部增加併表月數，仍可各自帶動成長。　預測 若前提成立，在可完整比對的院區中，交易前尚未採購 IVL 的客戶有限，後續經引介而成為付費新客戶的院區也少。這些院區的已認列增量淨營收將低於通路帶入較多新院的比較情境。　推翻條件 若完整名單顯示兩方客戶交集小，且多家原 Johnson & Johnson 客戶有引介促成首購及首次採用的公開紀錄，便推翻通路重疊且新採用稀少的前提。即使新院確實很少，只要其已認列增量淨營收達到或超過原情境，下修營收的預測也失效。　引文 jnj-shockwave-close:portfolio
- 待查　截至 2024-05-31，所附公告確認交易完成及產品組合互補。通路重疊與新採用稀少均為待驗證的分析師前提，尚缺交易前院區名單及可比的新增採用基準。
- 待查　零星首例公告只能提供已核實院所數的下限。缺少完整覆蓋範圍及引介來源時，公開案例少不足以判定新採用稀少，也無法區分通路引介與院方自行採購。
- 待查　分部總營收無法單獨拆出新院交叉銷售、既有院所增購及併表期間差異。收購對價與企業價值也無法補足院所訂單量、淨售價及認列期間。
- 來源 [jnj-shockwave-close:portfolio](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-Completes-Acquisition-of-Shockwave-Medical/default.aspx)
- 程式檢查 通過，耗時 32.2 秒。

**模型覆核 · 通過**　將通路重疊與新採用稀少保留為假設，據此下修原通路帶來的新院 IVL 增量淨營收。若少數新院的已認列金額達到原情境水準，即可推翻營收下修，零星首例公告則只提供家數下限。

#### 第 5 輪 · 延伸追問

**問**　若只能取得醫療器材合併增速，可以先判斷什麼，哪些 IVL 歸因要等細項？

**提問深度 · 主評 8／8**（2／2／2／2）　合併增速可更新分部整體表現，仍須 IVL 的新院付費採購、既有院所用量與併表細項才能歸因。

**提問深度 · 複評 8／8**（2／2／2／2）　合併增速可更新醫材整體表現，IVL 新院交叉銷售仍待同口徑院區、採用和認列收入明細。

**答**

- **既有院所重疊 · 若兩期併表天數不同，醫療器材合併增速可判讀分部表現，IVL 貢獻仍待拆分**　額外併表天數會把 Shockwave 的銷售納入本期分子。即使分析師所設的通路重疊、新採用稀少成立，這項期間效果仍可出現。僅有合併增速時，正負號可判斷分部營收較去年同期增加或減少；若另有前一期同口徑年增率，才可判斷成長加速或減速。兩者都無法單獨驗證新院交叉銷售應下修。　預測 若額外併表期間的 Shockwave 淨銷售為正，分部報告年增率將高於扣除該金額後的年增率，即使兩者皆為負值亦然。　推翻條件 若兩期納入 Shockwave 的期間已相同，額外天數便無法解釋當期增速。若可核對的細項顯示報告年增率等於或低於扣除後的年增率，正向貢獻的預測失效。只有分部增速時，此檢驗仍待完成。　引文 jnj-shockwave-close:portfolio
- 待查　截至 2024-05-31，所附揭露未提供可供本題比較的醫療器材分部增速，因此連實際增減方向也須等待數字。收購對價與企業價值均不能代入營收計算。
- 待查　要驗證既有院所加深採用，須比較同一批院區在等長期間的 IVL 病例或使用量，再以實現淨售價及認列數量核對營收。即使扣除額外併表天數，分部增速仍混合其他產品表現。
- 待查　要驗證新院交叉銷售下修，須核對交易前雙方院區名單、引介是否促成首筆付費訂單，以及已認列金額。具名首例可確認該院採用；零星首例公告只能給出家數下限。若完整名單顯示重疊低且多家新院經引介首購，通路前提失效。若少數新院的已認列金額已達原比較情境，下修營收的判斷也失效。
- 來源 [jnj-shockwave-close:portfolio](https://www.investor.jnj.com/investor-news/news-details/2024/Johnson--Johnson-Completes-Acquisition-of-Shockwave-Medical/default.aspx)
- 程式檢查 通過，耗時 31.2 秒。

**模型覆核 · 通過**　合併增速的正負可判讀分部營收的年增減方向。答案具體列出各項歸因所缺的資料，包括額外併表期間的 Shockwave 淨銷售、固定院所的 IVL 用量，以及母假說所需的引介、付費首購與認列金額。

### Spotify · qa18

#### 第 1 輪 · 新建報告

**問**　Spotify 美國 Premium 調價後，應如何區別變現提升、續訂流失和套餐組合改變？

**提問深度 · 主評 6／8**（2／2／1／1）　將美國提價、流失和套餐組合分開，仍需固定調價前訂戶並追蹤新價扣款、換套餐與停付。

**答**

- **bull · 新客持續按較高單價付費**　每提供一個完整付費月，較高實收單價增加該月 Premium 服務收入。　預測 三種套餐各自高於 2023 年同方案牌價。　推翻條件 期末公開價目顯示任一方案月費等於或低於其 2023 年牌價。　引文 spot-us-prices:prices、spot-prior-prices:comparison
- **base · Student 延續原價**　以相同帳戶月數衡量，此次調價對 Student 新客收入的直接價格貢獻為零。　預測 美國 Student 新客月費維持 5.99 美元。　推翻條件 期末公開價目顯示美國 Student 新客月費高於或低於 5.99 美元。　引文 spot-prior-prices:comparison、spot-us-prices:prices
- 待查　公開價目可驗證售價；新客收入增量仍須美國分套餐付費帳戶月數及實收額。
- 待查　缺少 Student 實收額與帳戶數，無法判斷其在整體套餐組合中的權重。
- 待查　原 Family 帳戶取消付費或改選 Duo 都可能侵蝕增收，兩者對留存的意義不同。現有公開管道只支持核對價格與通知計畫；須有美國原 Family 帳戶在首個續訂週期的取消率、轉方案率及可比舊價群組，才能公開檢驗流失假說。
- 待查　等待 Spotify 公開按原套餐追蹤美國既有帳戶的首次續訂結果與實收額。若留在原方案者實收上升，可辨識價格效果；若仍付費但轉至較便宜方案，可辨識組合效果；完全停止付費才計入流失。尚無此項揭露時程。
- 來源 [spot-prior-prices:comparison](https://newsroom.spotify.com/2023-07-24/adjusting-our-spotify-premium-prices/)
- 來源 [spot-us-prices:prices](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 來源 [spot-us-prices:rollout](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 程式檢查 通過，耗時 69.3 秒。

**模型覆核 · 通過**　公告支持新客牌價差與既有訂戶的通知計畫。公開價目可檢驗漲幅是否維持。要拆分變現、換套餐與流失，仍需按原套餐追蹤首次續訂的實收、去向與停付，並以可比舊價群組衡量額外流失。

#### 第 2 輪 · 展開多立場

**問**　展開提價完全傳導、用戶換套餐及流失抵銷等不同立場。

**提問深度 · 主評 6／8**（2／2／1／1）　三種劇本對月費淨增收有不同含義，仍需指定同批帳戶的首次新價帳期及續付和轉換口徑。

**答**

- **多方 · 多方：原套餐續訂，新價完整轉為月費收入**　固定同一批帳戶及其原套餐，比較首次新價扣款與前一次舊價扣款。這項比較可辨識同套餐的價格效果，再以整批帳戶的月費收入檢查換套餐及取消是否抵銷漲幅。　預測 留在原套餐的帳戶實收增額接近各自公告價差，整批帳戶的月費增收也接近按原套餐權重計算的金額。　推翻條件 若原套餐續訂帳戶的實收增額持續低於公告價差，表示價格傳導不完全。若這些帳戶足額支付，但整批增收仍明顯低於基準，則須從換套餐或取消續訂解釋差額。　引文 spot-prior-prices:comparison、spot-us-prices:prices、spot-us-prices:rollout
- **基準 · 基準：部分帳戶改選較便宜套餐，月費收入仍成長**　同一帳戶續訂後仍有月費收入，但改選套餐會改變扣款金額。逐戶比較實際新套餐與原套餐的新標價，可將換套餐造成的差額與取消後整筆月費消失區分開來。　預測 原帳戶群月費收入高於舊價帳期，但低於完全傳導基準。轉換紀錄顯示，改選較低月費套餐所減少的收入大於取消續訂所減少的收入。　推翻條件 若原帳戶大致維持原套餐，或取消續訂造成的收入缺口大於換套餐差額，則換套餐不足以解釋主要缺口。若整批月費收入持平或下滑，亦推翻此分支的增收預測。　引文 spot-prior-prices:comparison、spot-us-prices:prices
- **空方 · 空方：額外續訂流失超過留存帳戶的加價收入**　取消會消除該帳戶整筆月費。同一批帳戶中，即使留存者足額支付新價，額外取消也可能使總月費收入低於沿用舊價及平常續訂率的情境。　預測 漲價套餐出現超出原趨勢的取消，且由此減少的月費超過留存帳戶的加價收入，使原帳戶群收入低於舊價延續基準。　推翻條件 若取消率與調價前相近，或額外取消造成的月費損失小於留存帳戶的加價收入，流失抵銷提價的判斷即不成立。若收入缺口主要來自仍付費帳戶的降級，則支持換套餐解釋。　引文 spot-us-prices:rollout、spot-us-prices:prices、spot-prior-prices:comparison
- **觀望 · 觀望：首個觀察期間的增收取決於實際新價帳期占比**　即使每個帳戶首次支付新價時都足額扣款，只要當期仍含舊價帳期，平均每帳戶月費的升幅便低於完整價差。隨同批帳戶陸續進入新價帳期，升幅應擴大。　預測 漲價套餐的同群平均實收隨新價帳戶月占比提高而上升。即使沒有套餐轉換，首個期間與完整新價帳期之間也會出現可由計費時點解釋的差額。　推翻條件 若首個觀察期間已全數按新價計費，或同批帳戶全數進入新價後實收缺口仍持續，分批計費便無法解釋該缺口。　引文 spot-us-prices:rollout、spot-us-prices:prices、spot-prior-prices:comparison
- 待查　截至研究截點，資料只確認新訂戶標價、前次公告標價及既有訂戶的通知安排。既有帳戶調價前的實收、適用新價與首次扣款日期仍待確認。
- 待查　缺少美國各套餐的付費帳戶數、折扣及退款。估算月費收入需要帳戶數，尤其 Duo 與 Family 須區分付費帳戶與使用成員。
- 待查　缺少同一批帳戶的原套餐、續訂套餐、取消及恢復付費紀錄。單看期末套餐占比，無法區分既有帳戶轉換、新增帳戶選擇與原帳戶流失。
- 待查　若截至 2025-06-30 僅有全球 Premium 收入、訂戶數或平均每用戶收入，美國各分支的因果判斷仍待確認。全球彙總值無法單獨辨識美國價格、地區組合、匯率及續訂行為各自的影響。
- 來源 [spot-prior-prices:comparison](https://newsroom.spotify.com/2023-07-24/adjusting-our-spotify-premium-prices/)
- 來源 [spot-us-prices:prices](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 來源 [spot-us-prices:rollout](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 程式檢查 通過，耗時 81.1 秒。

**模型覆核 · 通過**　完整傳導、換套餐、流失抵銷及分批計費各有可區分的檢驗。公告價差用於建立條件式基準，實際傳導仍須同一批既有帳戶的扣款、套餐去向與取消資料。

#### 第 3 輪 · 延伸追問

**問**　沿主要假說，哪項資料能把美國現有訂戶的漲價效果從全球新增訂戶拆開？

**提問深度 · 主評 7／8**（2／2／1／2）　美國既有訂戶與全球新戶的明確對照可界定提價效果，還需指出哪項披露可按帳單國別與訂戶批次取得實收月費。

**答**

- **多方 · 多方假說：排除全球新增帳戶後，美國既有帳戶仍貢獻月費增收**　在調價前固定美國付費帳戶名單，依首次應付新價的帳期分組，取消者仍留在原組，停付期間收入計零。比較同套餐兩組在同一期間的每期初帳戶收入變化，再乘以已適用新價組的期初帳戶數。全球新增帳戶的收入另列，因此新增規模或新客套餐偏好不會改變這項估計。若另有續訂狀態與轉換後套餐，還可拆出取消與換套餐各自抵銷的金額。　預測 首次適用新價後，漲價套餐已適用組的每期初帳戶收入增幅高於同期尚未適用組。按批次帳戶數加總後，即使剔除全球新增帳戶收入，美國既有帳戶的估計淨貢獻仍為正。　推翻條件 若批次可比且已確認新價生效，但已適用組相對尚未適用組的收入差額加總後為零或負值，則美國既有帳戶淨增收的預測被推翻。若正差額在新價生效前已同幅出現，則批次比較不足以將差額歸因於提價。　引文 spot-us-prices:rollout、spot-us-prices:prices、spot-prior-prices:comparison
- 待查　截至研究截點，Spotify 僅表示未來一個月會通知美國現有訂戶。首次應付新價的日期、既有帳戶適用價及是否存在可比較的扣款批次，均待公開確認。
- 待查　若只揭露美國既有帳戶的整體月費收入，可與全球新增帳戶作帳務區分，但估計提價效果仍缺少同期比較組。若只揭露全球 Premium 收入、訂戶數或平均每用戶收入，連兩群的收入貢獻也無法拆分。
- 待查　若缺少原套餐、續訂套餐及取消狀態的交叉資料，只能估計調價後的淨收入差額，無法量出續訂流失與換套餐各自的影響。Duo 與 Family 的分母須使用付費帳戶數。
- 來源 [spot-prior-prices:comparison](https://newsroom.spotify.com/2023-07-24/adjusting-our-spotify-premium-prices/)
- 來源 [spot-us-prices:prices](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 來源 [spot-us-prices:rollout](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 程式檢查 通過，耗時 37.5 秒。

**模型覆核 · 通過**　延續母假說，固定美國既有帳戶並將停付計零，可排除全球新增帳戶的收入影響。若有同期尚未適用新價的可比批次，即可檢驗提價的淨貢獻。公告只確認通知計畫，實際扣款批次仍待揭露。

#### 第 4 輪 · 自訂立場

**問**　假設部分家庭方案用戶轉向較便宜的組合，應如何驗證平均收入與留存的影響？

**提問深度 · 主評 6／8**（2／2／1／1）　同時追問降轉對月費及留存的影響，仍需對照原本會續訂和本會取消的帳戶才能判定留存效果。

**答**

- **家庭方案遷移 · 家庭方案降轉可能拉低每個續付帳戶的平均月費，並保住部分原本會流失的帳戶**　沿用原假說固定的美國既有帳戶名單，將原 Family 付款人逐月分為續付 Family、改付其他套餐及停付，另標記停付後復訂者。固定續付名單，把降轉者的月費改按適用的 Family 價重算，可量出換套餐對平均月費的影響。再以全體期初帳戶為分母比較兩組的連續付費率，檢驗較容易降轉是否減少停付。如此可區分「原本會續付 Family 的人改付較少」與「原本會取消的人仍有付費」。　預測 若前提成立，將可追蹤到原 Family 付款人轉入較便宜套餐，同一續付名單的實收平均值會低於全數續付 Family 的重算值。若降轉也保住訂戶，在其他續訂條件可比時，較容易降轉的一組應有較高降轉率，且連續付費率相對比較組改善。　推翻條件 若完整帳戶紀錄顯示原 Family 付款人沒有轉入較便宜套餐，即使整體 Family 占比下降，也推翻這項遷移解釋。若降轉確實增加且平均月費受到拖累，但可比群組的連續付費率差異可精確判定為零或負值，則「降轉保住帳戶」的解釋被推翻，收入拖累仍可成立。　引文 spot-us-prices:prices、spot-us-prices:rollout、spot-prior-prices:comparison
- 待查　截至研究截點，兩次公告提供標價，2024 年公告說明未來一個月將通知美國既有訂戶。既有 Family 帳戶的實際適用價、扣款日、折扣及退款仍待確認。
- 待查　分析師提出的 Family 降轉屬待驗證前提。缺少同一付款人的套餐轉換紀錄時，Family 占比下降也可能來自 Family 帳戶取消，或新增帳戶偏好其他套餐。
- 待查　即使觀察到降轉者持續付費，仍缺少他們若無法降轉時的續訂結果。現有揭露未確認可用的降轉機會差異；若期限內只有套餐轉換表，可以估算平均月費差額，但留存的因果效果仍待確認。
- 待查　若一個 Family 帳戶拆成多個付款帳戶，估算原家庭成員合計收入及留存還需新舊帳戶的對應資料。只追蹤原付款人可回答付款帳戶層級的問題，全球 Premium 平均每用戶收入則不足以驗證這項美國假說。
- 來源 [spot-prior-prices:comparison](https://newsroom.spotify.com/2023-07-24/adjusting-our-spotify-premium-prices/)
- 來源 [spot-us-prices:prices](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 來源 [spot-us-prices:rollout](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 程式檢查 通過，耗時 44.0 秒。

**模型覆核 · 通過**　將 Family 用戶轉向低價套餐保留為待驗前提。以同一批續付帳戶重算 Family 月費可衡量平均收入差額。要驗證轉套餐是否提高留存，還需比較降轉機會不同且原有續訂傾向可比的群組。

#### 第 5 輪 · 延伸追問

**問**　若只有全球訂戶數和每戶收入，甚麼判斷可以更新，對美國提價的估計還欠哪一欄？

**提問深度 · 主評 8／8**（2／2／2／2）　全球訂戶數及每戶收入可更新集團走勢，美國提價估計仍需原套餐期初帳戶的實收與留存資料。

**提問深度 · 複評 7／8**（2／2／1／2）　全球訂戶數與戶均收入只能更新整體趨勢，美國提價效果需要按原套餐追蹤同一批帳戶的實收、降轉與停付。

**答**

- **家庭方案遷移 · 全球訂戶增加能否抵銷平均收入下降，可用兩者的變動幅度檢驗**　以全球平均付費單位數乘以每單位月均收入，重建全球 Premium 月均收入。這能檢驗全球訂戶規模是否抵銷平均收入下降。即使乘積上升，美國原 Family 付款人仍可能降轉或停付，其他地區新增訂戶也可能補足差額。　預測 若全球每單位月均收入下降，預期平均付費單位數的成長率超過抵銷門檻，兩項指標的乘積高於基期。　推翻條件 若全球每單位月均收入下降，而平均付費單位數成長率等於或低於門檻，全球月均收入便持平或下降，推翻全球增收預測。美國 Family 降轉前提須另行檢驗。若完整轉換紀錄顯示原 Family 付款人轉入較便宜套餐的帳戶數為零，即可推翻該前提。　引文 spot-us-prices:prices、spot-us-prices:rollout
- 待查　美國既有帳戶的每期初帳戶實收可隔離全球新增訂戶的貢獻。要將其變化歸因於提價，還需確認實際適用價與生效帳期，並有同一原套餐、調價前趨勢相近且同期尚未適用新價的比較組。通知安排本身無法確定扣款日期。
- 待查　要區分降轉與流失，還缺原 Family 付款人的「本期去向」欄，逐月區分續付 Family、轉入哪一套餐、停付及復訂，並對應各組實收。全球訂戶數的淨增減無法辨識原帳戶的連續付費率。
- 待查　即使確認降轉者持續付費，要估計降轉保住多少帳戶，仍需比較面對相同調價、但因與取消意願無關的原因而有不同降轉機會的群組。現有揭露尚未確認這項比較條件。
- 來源 [spot-us-prices:prices](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 來源 [spot-us-prices:rollout](https://newsroom.spotify.com/2024-06-03/adjusting-spotify-premium-prices-in-the-us/)
- 程式檢查 通過，耗時 28.6 秒。

**模型覆核 · 通過**　同口徑的全球期間平均訂戶數與每戶收入可檢驗規模成長能否抵銷單位收入下降。資料未提供實際數值，因此只能列出門檻。美國提價估計缺少按原套餐及生效帳期分組的既有帳戶每期初帳戶實收，且仍需可比批次才能歸因。

### Delta Air Lines · qa19

#### 第 1 輪 · 新建報告

**問**　Delta Air Lines 資訊系統中斷後，如何區分當季退款、額外成本與後來的旅客需求？

**提問深度 · 主評 6／8**（2／2／1／1）　當季退款、額外支出及後續需求有不同傳導，仍需指定認列季度及可比的後續訂位基準。

**答**

- **bull · 後續單位客運收入守穩**　若影響集中於已取消行程，後續每單位運能實現的客運收入可回到季節性比較基準。　預測 PRASM 至少持平。　推翻條件 同期比較 PRASM 下滑。　引文 dal-outage:cancellations、dal-outage:revenue
- **base · 退款與補償減少當季營收**　相對原可執飛的行程，退款及現金或哩程補償使9月季可認列營收減少。　預測 結算仍顯示事件使當季營收減少，以初估金額核對差異。　推翻條件 公司結算顯示同季事件直接營收影響為零或正數。　引文 dal-outage:revenue、dal-outage:cancellations
- **bear · 節油僅抵銷部分新增支出**　相較正常執飛，取消航班節油，但剩餘增支仍降低9月季營業利益。　預測 公司結算顯示淨增支為正。　推翻條件 公司結算顯示同季事件淨增支為零或負數。　引文 dal-outage:costs、dal-outage:cancellations
- **wait · 等待載客率與票價拆解後續營收**　若故障後須靠降價吸引旅客，即使座位利用率恢復，每旅客英里實現的客運收入仍可能低於季節性基準。　預測 若票價讓步支撐搭乘，載客率守穩時客運收益率將年減。　推翻條件 在相同載客率條件下，該季客運收益率年比持平或上升。　引文 dal-outage:cancellations、dal-outage:revenue
- 待查　整體收入可由票價或航線組合支撐，無法單獨驗證旅客留存。
- 待查　初估無法拆出退款現金額或 SkyMiles 補償的後續認列時點。
- 待查　全公司燃油價格與用量變動無法單獨辨識故障節油。
- 待查　須等待12月季公開業績才能區分載客率與收益率走勢。即使兩者符合預測，市場票價與航線組合仍可能解釋差異。
- 來源 [dal-outage:cancellations](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:costs](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:revenue](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 程式檢查 通過，耗時 78.9 秒。

**模型覆核 · 通過**　依公司初估區分 9 月季直接營收減項、非燃油增支及節油抵減，再用 12 月季的每可用座位英里客運收入、載客率與收益率檢驗後續預測。這些公司層級指標無法單獨確認受影響旅客是否回流。

#### 第 2 輪 · 展開多立場

**問**　從一次性取消、跨季補償與持續品牌影響展開情境，各自用不同可驗證指標。

**提問深度 · 主評 6／8**（2／2／1／1）　取消及跨季補償可從事件金額查起，持續品牌影響仍缺能控管運力與季節性的訂位比較。

**答**

- **多方 · 偏多情境｜取消航班的直接營收損失集中在 9 月季度**　若收入損失主要來自已取消的行程，後續季度的直接營收減項應收斂，即使新增訂位沒有成長，這項拖累也會減輕。　預測 12 月季度新增的直接營收減少額低於 9 月季度，且公司說明主要減項已在 9 月季度認列。　推翻條件 12 月季度新增的直接營收減少額達到或超過 9 月季度，或公司揭露主要減項延至後續季度認列。　引文 dal-outage:cancellations、dal-outage:revenue
- **基準 · 基準情境｜少飛節省的燃油成本只抵減部分額外支出**　將事件相關非燃油支出扣除少飛節省的燃油成本，差額會壓低營業利益。退款及補償所致的營收減少應另列，才能單獨檢驗成本端的影響。　預測 若公司分列兩項金額，淨成本為正，且對營業利益的拖累小於最終認列的新增非燃油支出。　推翻條件 公司揭露燃油節省額足以完全抵銷新增非燃油支出，或確認取消航班未產生燃油節省。　引文 dal-outage:costs、dal-outage:cancellations、dal-outage:revenue
- **空方 · 偏空情境｜旅客在航班恢復後仍轉向其他承運人**　若旅客改訂其他航空公司，Delta 在受影響市場的付費旅客占比應先下降，隨後壓低每可用座位英里客運收入。相近市場的對照可協助辨別整體需求走弱，運能與票價對照則可檢查減班或降價的影響。　預測 班表恢復且相對票價相近後，受影響市場的 Delta 付費旅客占比連續兩季低於事件前相對基準，PRASM 差距也向不利方向移動。　推翻條件 在相同運能與票價條件下，受影響市場的付費旅客占比及相對 PRASM 恢復至事件前基準或更高。　引文 dal-outage:cancellations、dal-outage:revenue
- **觀望 · 觀望情境｜補償里程跨季兌換，使搭機與新增付費需求出現落差**　旅客若用補償里程取代付現購票，仍會搭機，但該行程帶來的新增現金票款較低。兌換時可能認列的會計收入須另行核對，以免將同一筆補償重複計入營收損失。　預測 若存在替代效果，後續季度將同時出現事件里程兌換，以及補償旅客相對可比旅客的現金票款下降。　推翻條件 事件里程在 9 月季末已全數結清，或可比資料顯示後續雖有兌換，補償旅客的相對現金票款仍持平或增加。　引文 dal-outage:revenue
- 待查　截至 2024-08-08，3.8 億美元與 1.7 億美元均為公司估計，最終認列金額及季度歸屬待確認。
- 待查　缺少退款、現金及 SkyMiles 補償的拆分，也缺少事件里程的兌換與現金購票對照。全公司忠誠計畫餘額無法單獨驗證替代效果。
- 待查　缺少因取消航班節省的燃油成本金額。全公司燃油費用變化同時受油價與其他航班活動影響。
- 待查　缺少航線別受影響程度、班表恢復時點及可比的付費旅客資料。若僅取得全公司 PRASM，持續品牌影響仍無法確認。
- 待查　後續季度若未單列事件影響，應將結果列為無法判定。停止揭露本身無法證明影響已歸零。
- 來源 [dal-outage:cancellations](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:costs](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:revenue](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 程式檢查 通過，耗時 59.2 秒。

**模型覆核 · 通過**　用逐季事件營收減項檢驗一次性衝擊，用事件補償里程的兌換與付現票款檢驗跨季替代，再用運能及票價可比市場的旅客占比檢驗持續品牌影響。也指出事件專屬兌換資料與市場明細的缺口。

#### 第 3 輪 · 延伸追問

**問**　用哪個季度披露可以檢驗選中機制，並分開退款認列與非燃油支出？

**提問深度 · 主評 8／8**（2／2／2／2）　在後續季度公告分查事件退款認列與非燃油支出，可更新直接營收減項是否集中於九月季度。

**答**

- **多方 · 偏多｜若額外非燃油支出隨復航回落，12 月季度的營業利益拖累也會縮小**　若處理取消航班所需的服務集中在 9 月季度，12 月季度新增非燃油費用就會下降，即使兩季的退款金額相同，費用端對營業利益的拖累也會縮小。退款另按營收減項的認列季度檢驗，付款日無法判定認列日。　預測 12 月季度事件新增非燃油支出低於 9 月季度，且公司將降幅歸因於處理取消航班所需的服務減少。若兩季營收披露另顯示退款主要在 9 月季度認列，才支持前一假說對退款時點的解釋。　推翻條件 若 12 月季度事件新增非燃油支出等於或高於 9 月季度，費用拖累收斂的預測即失效。若費用下降、但公司披露主要退款在 12 月季度或之後認列，則費用預測仍可成立，退款集中於 9 月季度的解釋失效。　引文 dal-outage:cancellations、dal-outage:costs、dal-outage:revenue
- 待查　截至研究截點，缺少兩季實際認列額及非燃油支出的期間拆分。若後續只披露扣除燃油節省後的淨成本，費用假說無法判定。
- 待查　若後續只披露退款與補償合計，即使直接營收減項下降，也只能驗證合計減項收斂。判定退款歸屬仍需退款拆分或公司明確說明。
- 待查　事件費用與退款都可能隨處理進度下降。要判定後續旅客需求是否恢復，仍缺少復航後可比航線的新增付費訂位或客運收入，以及對應的運能與票價資料。
- 來源 [dal-outage:cancellations](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:costs](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:revenue](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 程式檢查 通過，耗時 27.0 秒。

**模型覆核 · 通過**　指定以 9 月季 10-Q 建立基準，再對照 12 月季業績與年報，分別核對事件營收減項及非燃油支出。合計營收減項可檢驗母假說所述的收斂，判定退款認列季度則另需分項或公司明確說明。

#### 第 4 輪 · 自訂立場

**問**　假設營運準時率迅速回復，但補償有跨季認列，應分別如何更新營收和費用？

**提問深度 · 主評 7／8**（2／2／1／2）　準時率回復與補償認列落在不同時間軸，跨季營收減項及費用回落需要各自更新。

**答**

- **準時率回復 · 營收｜若部分旅客補償延至 12 月季度認列，即使準時率回復，該季營收仍須下修**　準時率衡量當期航班表現，補償認列則決定哪一季承擔先前取消行程的營收損失。若公司確認原估列於 9 月季度的部分補償移至 12 月季度，應等額調高 9 月季度營收、調低 12 月季度營收。若 12 月季度另行追加補償，則只調低追加認列當季的營收。兩種情況都不足以推論新訂位轉弱。　預測 若分析師的兩項前提均成立，逐週航班紀錄會符合準時率回復判準，且 Delta 會確認 12 月季度仍有大於零的事件補償首次列為營收減項。　推翻條件 若準時率未達回復判準，營運前提失效。若 Delta 明確說明補償已在 9 月季度全數認列，12 月季度僅支付現金或發生里程兌換，則跨季認列前提失效，應撤回這項營收下修。　引文 dal-outage:revenue、dal-outage:cancellations
- **準時率回復 · 費用｜若跨季補償只影響營收，12 月季度非燃油費用預估維持原值**　若補償已列入營收減項，再將同額加進費用會重複計算營業利益損失。準時率回復也無法證明後續理賠處理服務已結束。應保留既有費用預估，僅就公司另行確認、尚未納入預估的服務費用調高對應季度支出。　預測 若取得完整拆分，12 月季度跨季補償將列在營收端，與該批補償相關、超出既有費用預估的新增非燃油費用為零。　推翻條件 若 Delta 揭露 12 月季度另有原預估未涵蓋的理賠處理費，或確認部分補償在費用端首次認列，費用預估應按該部分上修，並相應核對營收端有無重複計入。　引文 dal-outage:costs、dal-outage:revenue
- 待查　截至 2024-08-08，準時率迅速回復與補償跨季認列均為分析師假設。逐週回復判準是本次研究選用的檢驗標準，尚缺航班實績驗證。
- 待查　若後續只公布退款與補償合計、現金支付額或里程兌換量，補償首次認列的季度仍無法判定。判別移列或追加，還需公司說明 9 月季度原估涵蓋哪些補償。
- 待查　缺少既有的 12 月季度費用預估明細。若公司只揭露扣除燃油節省後的淨成本，或停止單列事件費用，費用修正為零的條件仍待確認。
- 待查　判斷後續旅客需求，仍需復航後可比航線的新增付費訂位或扣除事件減項的客運收入，並核對運能與票價。
- 來源 [dal-outage:cancellations](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:costs](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:revenue](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 程式檢查 通過，耗時 43.7 秒。

**模型覆核 · 通過**　將準時率回復與跨季認列保留為待驗前提，分別以航班紀錄及公司披露查核。補償移列時等額調整兩季營收，追加時只調整認列當季，費用則依另行認列且尚未納入預估的金額更新。

#### 第 5 輪 · 延伸追問

**問**　若只發布全年單位成本，哪一項查核缺口會阻礙分解這次短期事件？

**提問深度 · 主評 8／8**（2／2／2／2）　全年單位成本無法拆出短期事件，需要逐季事件專屬的非燃油支出及補償營收減項。

**答**

- **準時率回復 · 若只公布全年單位成本，仍無法判定 12 月季度的事件費用是否回落**　全年單位成本把各季費用加總後除以全年可用座位英里。取消航班可能同時減少燃油支出與可用座位英里，因此同一個全年比率可對應不同的季度事件費用。即使準時率回復，也無法據此判定後續處理成本何時發生。若另有證據確認補償跨季首次列為營收減項，該筆補償只修正相應季度的營收，費用端仍須獨立核對。　預測 若截至覆核日仍只有全年單位成本，則無論該指標上升或下降，都無法判定 12 月季度事件新增非燃油支出較 9 月季度增加或減少，費用修正方向應列為未知。　推翻條件 若公司按相同口徑披露兩季事件新增非燃油支出，或提供足以推算兩季金額的明細，即可判定費用是否回落。若另披露兩季事件燃油節省額，也可計算淨費用差額。　引文 dal-outage:costs、dal-outage:cancellations、dal-outage:revenue
- 待查　截至 2024-08-08，尚缺事件費用的季度實際數。即使後續取得全公司季度費用與運能，也仍需辨認其中可歸因於事件的金額。
- 待查　3.8 億美元合併估計退款及補償等直接營收影響。若要更新兩季營收，仍須確認 12 月季度首次認列的補償金額，以及該金額原已計入 9 月季度估計或屬後續追加。
- 待查　準時率回復仍待逐週準時率與取消率驗證。判斷後續旅客需求另缺復航後可比航線的新增付費訂位、運能及票價。
- 來源 [dal-outage:cancellations](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:costs](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 來源 [dal-outage:revenue](https://www.sec.gov/Archives/edgar/data/27904/000168316824005369/delta_8k.htm)
- 程式檢查 通過，耗時 26.5 秒。

**模型覆核 · 通過**　精確指出缺少兩季同口徑的事件非燃油增支及燃油節省額。即使以全年運能還原總費用，也無法分配事件成本或判定費用是否回落。跨季補償仍需獨立查核首次認列的季度與金額。

### Ørsted · qa20

#### 第 1 輪 · 新建報告

**問**　Ørsted 取消 Ocean Wind 並推動 Revolution Wind，減損、解約支付和存續案進度有哪些不同假說？

**提問深度 · 主評 6／8**（2／2／1／1）　把專案減損、解約支付及存續案進度分開，仍需指定各案揭露的認列、實付及工程比較時點。

**答**

- **bull · Revolution Wind 從投資核准推進至海上施工**　相較於延後投資決策，啟動海上工程將增加該施工階段的投入，並提供專案執行進展的直接證據。　預測 Ørsted 於覆核期限前確認已展開具體海上施工。　推翻條件 Ørsted 明確將海上開工排至 2024 年後，或確認年底時海上施工尚未開始。　引文 orsted-us-wind:portfolio
- **base · 第四季按公告區間認列解約準備**　按停案產生的義務認列費用，壓低第四季 EBITDA，並與首九月已認列減損分期核對。　預測 同案第四季認列額介於 80 至 110 億丹麥克朗，含兩端。　推翻條件 同案同季揭露的認列額低於 80 億或高於 110 億丹麥克朗。　引文 orsted-us-wind:provision、orsted-us-wind:impairment
- **bear · 解約義務高於原估上緣**　相較於依 10 月估計認列，超出上緣的部分進一步拉低第四季 EBITDA。　預測 該案第四季解約準備認列額高於 110 億丹麥克朗。　推翻條件 揭露的同案同季認列額等於或低於 110 億丹麥克朗。　引文 orsted-us-wind:portfolio、orsted-us-wind:provision
- **wait · 等待專案清償披露以判斷付現時點**　若停案衍生的解約款已支付，Ørsted 的現金餘額會低於該期尚未支付時的水準。只調整準備估計，無從判定現金是否已經流出。　預測 若清償已開始，同案累計實付額應大於零，或公司明確確認已支付部分解約款。　推翻條件 公司明確揭露同案截至相同報導期末實付額為零，或確認該期間尚未付款。　引文 orsted-us-wind:provision
- 待查　海上施工與商轉之間仍缺完工成本、投產時間及可歸屬收益資料。
- 待查　合約條款與交易對手和解金額未揭露，無法預估超額幅度。
- 待查　集團準備餘額減少也可能來自估計修訂。若公司未分列 Ocean Wind 1 的清償情形，付現假說仍待驗。
- 來源 [orsted-us-wind:impairment](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:portfolio](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:provision](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 程式檢查 通過，耗時 76.8 秒。

**模型覆核 · 部分通過**　解約準備、實際付款與 Revolution Wind 海上開工各有可查核的指標，但已認列減損只用作背景，未提出追加減損的假說，也未具體說明判斷追加減損還缺哪些資料。

#### 第 2 輪 · 展開多立場

**問**　展開現金解約支出、非現金減損和其他專案照計畫推進等不同立場。

**提問深度 · 主評 6／8**（2／2／1／1）　不同路徑對現金和進度的影響有別，仍需具名追蹤解約款實付及存續案預定與實際里程碑。

**答**

- **空方 · 偏空｜若 Ocean Wind 1 解約款在 2024 年底前集中支付，現金壓力將隨付款顯現**　認列解約準備會壓低認列當期的 EBITDA。其後若按已提列金額付款，現金與解約負債會同時減少。若負債減少來自準備迴轉，則不支持現金流出的解釋。　預測 若付款集中在觀察期內，分案資料將顯示累計實付額超過已提列解約成本的一半，且可與負債準備中因付款而沖銷的金額勾稽。一半是檢驗門檻。　推翻條件 若公開結算條款顯示過半款項於 2024 年底後才到期，或分案資料證實截至年底實付比例未過半，則集中付款假說失效。僅見集團現金下降仍無法判定。　引文 orsted-us-wind:portfolio、orsted-us-wind:provision
- **基準 · 基準｜若 Ocean Wind 1 其餘資產無須再減記，累計減損將維持約 199 億丹麥克朗**　首九個月已認列的減損降低資產帳面金額，該筆減記本身不產生付款。即使其後因解約準備而使第四季 EBITDA 下滑，也可與該案沒有新增資產減損同時成立。　預測 後續分案減損明細將顯示 Ocean Wind 1 新增減損及迴轉均為零，累計淨減損維持約 199 億丹麥克朗。　推翻條件 若 Ørsted 揭露 Ocean Wind 1 有追加資產減損或減損迴轉，即推翻此假說。若只有集團合計數，則無法判定。　引文 orsted-us-wind:impairment、orsted-us-wind:provision
- **多方 · 偏多｜若 Revolution Wind 按期完成施工里程碑，累計建設資本支出將隨工程進度增加**　若工程按期完成，新增資本支出可由具名的實體進度解釋。預付款或成本超支也可能推高支出，故須同時核對原定里程碑及實際完成時間。　預測 至少一項期內到期的實體工程里程碑按原定時程完成，且同期可辨識出該案新增的資本化建設成本。　推翻條件 若公司確認所追蹤的里程碑延期，即使資本支出增加，也推翻該項工程按期推進的解釋。若工程按期完成但相應期間分案建設支出增額為零，則財務預測失效。　引文 orsted-us-wind:portfolio
- 待查　所附 80 至 110 億丹麥克朗準備估計與 199 億丹麥克朗減損均指向 Ocean Wind 1。Ocean Wind 2 缺少獨立金額，無法據此量化兩案合計的退出成本。
- 待查　Revolution Wind 缺少原定工程時程與報酬資料。即使驗證按期施工，也仍無法據此估算專案獲利或投資報酬率。
- 待查　若 2024 年底前公開資料只涵蓋部分年度，且未提供足以判斷結果的分案更新，應依最後可觀察期間記為待確認。
- 來源 [orsted-us-wind:impairment](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:portfolio](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:provision](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 程式檢查 通過，耗時 51.3 秒。

**模型覆核 · 通過**　三個立場均有明確的分案檢驗：解約實付是否過半、是否新增或迴轉減損，以及 Revolution Wind 是否按原定時程達成里程碑並認列建設成本。過半門檻明確標為檢驗設定。

#### 第 3 輪 · 延伸追問

**問**　哪個具名專案文件可以檢驗選中傳導，而又能避免把減損直接視為現金流出？

**提問深度 · 主評 8／8**（2／2／2／2）　聚焦具名專案可核對的解約文件與付款證據，使減損認列及在期限內實付的現金壓力能分別判斷。

**答**

- **空方 · 偏空｜若 Ocean Wind 1 結算條款要求以現金清償過半解約負債，分案付款紀錄可驗證現金壓力**　從具名專案的解約結算文件辨認現金應付額、到期日及抵銷條款，再以公開收訖確認或財報附註核對實付額。這能區分三種都可能伴隨負債下降的情形：現金付款、非現金抵銷及準備迴轉。只有實付額計入現金流出。　預測 若假說成立，結算條款與付款紀錄將共同顯示，Ørsted 在觀察期內以現金清償的金額超過 Ocean Wind 1 累計實際提列解約成本的一半，現金餘額因而較延付情境少同額。　推翻條件 若最終結算文件顯示，扣除抵銷後至年底應付的現金至多占一半，則清償條款這項前提失效。即使應付額過半，若涵蓋年底的分案紀錄顯示實付至多一半，集中現金流出的預測亦告失效。　引文 orsted-us-wind:portfolio、orsted-us-wind:provision、orsted-us-wind:impairment
- 待查　截至研究截點，所附資料無法指認一份已公開的 Ocean Wind 1 最終結算協議，也未提供正式文件名稱、交易對手或付款條款。
- 待查　若後續文件只列結算總額或集團層級的準備動用額，仍缺 Ocean Wind 1 實付現金與實際提列額，無法判定是否過半。
- 來源 [orsted-us-wind:impairment](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:portfolio](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:provision](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 程式檢查 通過，耗時 28.5 秒。

**模型覆核 · 通過**　截點資料無法指認已公開的 Ocean Wind 1 最終結算文件。回答具體說明須將具名協議的應付額、到期日及抵銷條款與分案實付紀錄勾稽，才能檢驗母假說的過半門檻，並將減損排除於付款計算。

#### 第 4 輪 · 自訂立場

**問**　假設 Ocean Wind 解約仍耗用現金，但 Revolution Wind 的里程碑維持，兩個財務路徑如何分開？

**提問深度 · 主評 7／8**（2／2／1／2）　並行的解約付款與工程里程碑可各自更新，仍需分案核對工程成本認列和實際付款。

**答**

- **獨立履約 · 獨立履約｜若 Ocean Wind 1 支付解約款，Revolution Wind 仍可按期達標並認列工程支出**　兩案各有一個財務認列時點。Ocean Wind 1 支付已提列的解約款時，現金與對應負債同額下降。Revolution Wind 完成符合資本化條件的工程並認列成本時，專案資產新增額上升。若工程款尚未支付，對應項目可先列為應付款。因此，即使兩案在同一期出現財務變動，仍須分別追蹤解約付款、工程認列及工程付款。　預測 若兩條路徑並存，分案紀錄應同時顯示 Ocean Wind 1 有正數解約實付額，以及 Revolution Wind 在原定期限內完成指定工程並認列正數資本化成本。即使 Ocean Wind 1 實付未過半，仍可支持這項並存假說，但原分支的集中付款預測將失效。　推翻條件 若涵蓋全期的分案資料證實 Ocean Wind 1 解約實付為零，或 Revolution Wind 的指定里程碑逾原定期限，則分析師的並存前提失效。若里程碑按期完成，但分案附註證實對應工程全數費用化，則履約前提仍可成立，資本化新增額上升的財務預測失效。工程延期本身也無法證明解約付款排擠了建設資金。　引文 orsted-us-wind:portfolio、orsted-us-wind:provision、orsted-us-wind:impairment
- 待查　截至研究截點，所附公告缺少 Ocean Wind 1 的結算條款、實付額與累計實際提列額。Ocean Wind 2 亦缺少獨立金額，因此現金檢驗限於 Ocean Wind 1。
- 待查　Revolution Wind 的最終投資決策提供專案識別，但所附資料缺少原定里程碑、完成日期及對應工程成本。若僅取得修訂後的時程，按期與否仍待確認。
- 待查　若截至 2024-12-31 僅見集團現金或總資本支出變動，便無法驗證兩案各自的財務影響。要進一步認定解約付款造成工程延誤，還需要具名的資金調度或工程延期原因披露。
- 來源 [orsted-us-wind:impairment](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:portfolio](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:provision](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 程式檢查 通過，耗時 31.7 秒。

**模型覆核 · 通過**　以 Ocean Wind 1 分案實付檢驗現金流出，並以 Revolution Wind 原定與實際里程碑及分案成本檢驗履約與資本化。正數付款可支持兩條路徑並存，母假說的過半門檻仍須另行檢驗。

#### 第 5 輪 · 延伸追問

**問**　若集團只報風電組合總支出，哪項個案披露可以讓你修正前一輪而不假定資金移轉？

**提問深度 · 主評 8／8**（2／2／2／2）　明確鎖定能補足組合總支出的分案披露，使解約付款及存續案工程認列各自更新，而專案間資金關係仍待證據。

**答**

- **獨立履約 · 獨立履約｜若 Revolution Wind 的驗收款跨期支付，里程碑可按期完成，期末仍有工程應付款**　前一輪從按期施工推論資本化工程新增額。本輪檢驗驗收後到付款之間的時間差。若部分工程款依約跨期支付，Ørsted 可在認列同額工程成本的情況下，於期末留下應付款。Ocean Wind 1 是否耗用現金，仍由該案實付紀錄獨立判定，無須假定兩案之間有資金移轉。　預測 若假說成立，同一筆工程將同時出現按期驗收、年底應付款餘額為正，以及該餘額依約於年底後到期。這項披露可把前一輪的「已認列工程支出」進一步拆成當期已付與日後應付。若另見 Ocean Wind 1 的正數解約實付額，才支持分析師提出的兩案情境並存。　推翻條件 若分案結算明細顯示該工程已按期驗收且年底前全額付清，則按期履約仍成立，跨期應付款預測失效。若年底餘額全數已逾合約付款日，則應改查遲付原因。若實際驗收日晚於截點時的原定日期，則須修正按期履約前提。以上結果均須另有具名資金調度披露，才能歸因於 Ocean Wind 1 的付款。　引文 orsted-us-wind:portfolio、orsted-us-wind:provision、orsted-us-wind:impairment
- 待查　截點資料只確認 Revolution Wind 的投資決策，未提供原定里程碑、驗收紀錄或付款條款。上述結算明細是待查文件，其是否公開仍待確認。
- 待查　Ocean Wind 1 缺少分案實付確認。即使取得 Revolution Wind 的完整工程結算明細，也只能更新存續案的判讀。
- 待查　若截至 2024-12-31 只見組合總支出，或最近一期分案餘額尚未涵蓋年底，則年底應付款與跨案資金調度均維持待確認。
- 來源 [orsted-us-wind:impairment](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:portfolio](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 來源 [orsted-us-wind:provision](https://orsted.com/en/company-announcement-list/2023/10/oersted-ceases-development-of-its-us-offshore-wind-73751)
- 程式檢查 通過，耗時 31.5 秒。

**模型覆核 · 通過**　具名 Revolution Wind 工程結算明細若公開，可用同一里程碑的驗收日、到期日、實付額及期末餘額，區分依約跨期付款、逾期與已付清。這足以修正前輪對工程認列與付現的判讀，跨案資金移轉仍須有獨立披露。

## 48 則自動追問

### Freshworks

#### 自由提問 · 等待下一次披露 · issuer-01-D

**問**　待 Freshworks 發布 2024 財年第三季財報時，若當時的全年合併美元營收展望與前三季累計實績均可確認，以全年展望中點減去前三季實績所得的第四季隱含中點，較 7 月 30 日的 189.226 百萬美元修正多少？

**提問深度 · 主評 8／8**（2／2／2／2）　先確認新全年展望與前三季實績是否齊備，再以相減所得與指定基準的差額衡量第四季修正。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-01-B

**問**　待 Freshworks 發布 2024 財年第三季財報時，若可取得同口徑的全年合併美元營收展望與前三季累計實績，以當時的全年展望中點減去前三季累計實績，所得的第四季隱含中點較 7 月 30 日的基準上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　同口徑的全年中點與前三季累計實績可在第三季公告查核，與 7 月 30 日基準的差額直接判定修正方向和幅度。

#### QUD 加必要前提 · 等待下一次披露 · issuer-01-C

**問**　Freshworks 發布 2024 財年第三季財報時，若公告提供同口徑的全年合併美元營收展望與前九個月營收實績，以全年展望中點減去前九個月實績後，第四季隱含營收中點較 7 月 30 日的 189.226 百萬美元上修、下修或持平？

**提問深度 · 主評 8／8**（2／2／2／2）　將新全年中點扣除前九個月實績後，與舊基準對照即可判斷第四季上修、下修或持平。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-01-A

**問**　Freshworks 發布 2024 財年第三季財報時，若公告提供可比的全年營收展望及前三季合併美元營收實績，以新全年指引中點減去前三季實績後，第四季隱含營收中點較 7 月 30 日的基準 189.226 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　用第三季公告的全年中點扣前三季實績，再與 189.226 百萬美元相比，可辨識第四季原估是否變動。

**提問深度 · 複評 7／8**（2／2／2／1）　第三季公告可用年度展望減累計實績與七月基準比較，仍需另列第三季實績相對當時原估的差額。

### Salesforce

#### 自由提問 · 等待下一次披露 · issuer-02-C

**問**　待 Salesforce 發布 FY2025 第三季財報後，若可取得同口徑的全年合併美元總營收指引與前三季累計實績，以全年指引中點減去累計實績所得的第四季隱含中點，相較第二季公告隱含的 100.57 億美元，上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　限定合併美元總營收並明列 100.57 億美元舊隱含中點，差額的正負或為零都有明確解讀。

**提問深度 · 複評 7／8**（2／2／2／1）　指定下一份財報與同口徑末季比較式，但直接沿用舊中點，未要求重建舊估或量化第三季實績相對原估的差額。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-02-D

**問**　Salesforce 發布 FY2025 第三季財報時，若公開資料足以確認當時的全年合併美元營收指引及前三季累計實績，以全年指引中點減去累計實績所得的第四季隱含中點，較第二季公告隱含的 100.57 億美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　第三季財報是檢查當時全年指引與累計實績的明確節點，兩項齊備便可計算第四季修正額。

#### QUD 加必要前提 · 等待下一次披露 · issuer-02-B

**問**　Salesforce 發布 FY2025 第三季財報時，若公告提供同口徑的全年合併美元總營收展望與前三季累計實績，以全年展望中點扣除累計實績後，第四季隱含中點較第二季公告時的 100.57 億美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　以新全年展望中點扣除前三季累計實績，對照第二季公告基準即可量出第四季估計變動。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-02-A

**問**　到 Salesforce 公布 FY2025 第三季財報時，若可從同口徑揭露取得全年合併美元總營收指引與前九個月實績，兩者相減所得的第四季隱含營收中點，較第二季公告時的 10,057 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　同口徑的前九個月實績與全年指引可算出新第四季中點，10,057 百萬美元提供明確的前期比較基準。

### Lowe’s

#### 自由提問 · 立即查證 · issuer-03-B

**問**　截至 2024 年 8 月 20 日，Lowe’s 的第二季財報、法說會或補充簡報是否提供足夠資料，能以美元重建公司當時對 2024 財年第三季合併淨銷售額的估計中點，並據此算出第四季的隱含中點？

**提問深度 · 主評 7／8**（2／2／1／2）　第三季美元淨銷售額原估是關鍵缺件，財報部分可立即查證，法說會與補充簡報超出封存範圍。

#### 依父問題與引文（QUD） · 立即查證 · issuer-03-D

**問**　截至 2024 年 8 月 20 日，Lowe’s 的第二季財報及法說會資料是否揭露、或足以推算當時對 2024 財年第三季合併淨銷售額的美元估計中點，使我們能從全年展望中點 829.5 億美元扣除上半年實績 449.5 億美元及第三季估計，算出第四季隱含中點？

**提問深度 · 主評 7／8**（2／2／1／2）　明列舊第四季基準的三個算式項，唯立即查證納入封存外的法說會資料。

#### QUD 加必要前提 · 立即查證 · issuer-03-C

**問**　Lowe’s 在 2024 年 8 月 20 日更新全年展望時，公開資料是否提供第三季合併淨銷售額的美元原估，或足以按同一口徑推算其中點的數據，使第四季合併淨銷售額的隱含中點可由下半年隱含中點 380 億美元扣除第三季原估中點求得？

**提問深度 · 主評 8／8**（2／2／2／2）　給出 380 億美元的下半年隱含中點，將查證集中在當次展望更新是否提供可扣除的第三季原估。

**提問深度 · 複評 8／8**（2／2／2／2）　查八月公告是否有同口徑第三季美元原估，能決定可否從下半年中點建立原第四季基準。

#### 競爭解釋加必要前提 · 立即查證 · issuer-03-A

**問**　截至 2024 年 8 月 20 日，Lowe’s 的第二季財報資料是否足以確定公司當時對 2024 財年第三季合併淨銷售額的美元估計中點，從而算出當時隱含的第四季中點？

**提問深度 · 主評 8／8**（2／2／2／2）　鎖定第二季財報有無揭露或足以推算第三季合併淨銷售額原估，直接檢驗舊第四季基準能否成立。

### Medtronic

#### 自由提問 · 等待下一次披露 · issuer-04-B

**問**　Medtronic 預計於 2025 年 2 月 18 日發布 FY25 第三季財報。屆時能否以同口徑合併美元營收，比較第二季公告隱含的第四季中點（當時的全年展望中點減上半年實績，再減當時對第三季的原估中點）與第三季公告隱含的第四季中點（屆時的全年展望中點減前三季實績），並量化全年展望變動中，多少來自第三季實績偏離原估，多少來自第四季估計修正？

**提問深度 · 主評 8／8**（2／2／2／2）　分別重建兩次公告的第四季隱含中點，並將全年展望變動拆成第三季實績偏差及第四季修正。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-04-C

**問**　Medtronic 發布 FY25 第三季財報時，公開資料是否足以用同一合併美元營收口徑，分別算出第二季公告時的第四季隱含中點（當時的全年展望中點減上半年實績，再減當時對第三季的原估中點），以及第三季公告時的第四季隱含中點（屆時的全年展望中點減前九個月實績），並量化兩者差額？

**提問深度 · 主評 8／8**（2／2／2／2）　明列兩次公告各自的扣除項與一致的美元營收口徑，資料齊備時兩個第四季中點的差額即可判定修正。

**提問深度 · 複評 8／8**（2／2／2／2）　列出兩期同口徑的末季比較式，讓缺任何必要數據時差額維持未決，有齊時可把期中實績和末季修正分開。

#### QUD 加必要前提 · 立即查證 · issuer-04-D

**問**　截至 2024 年 11 月 19 日，Medtronic 在 FY25 第二季財報及當日公開說明中，是否提供足夠資料，把 FY25 全年營收展望與當時對第三季的營收預估都換算成同口徑的合併美元中點，從全年中點扣除上半年實績與第三季原估中點，算出當時隱含的第四季營收中點？

**提問深度 · 主評 7／8**（2／2／1／2）　同口徑換算條件清楚，惟立即查證時納入財報以外的當日公開說明。

#### 競爭解釋加必要前提 · 立即查證 · issuer-04-A

**問**　截至 2024 年 11 月 19 日，Medtronic 的 FY25 Q2 公開資料是否足以重建當時隱含的 FY25 Q4 全球合併美元營收中點？具體而言，能否將當時的全年展望與 Q3 營收原估都換算為合併淨銷售額，再從全年中點扣除上半年實績與 Q3 原估中點？

**提問深度 · 主評 8／8**（2／2／2／2）　先查第二季資料是否足以把全年與第三季原估換到同口徑合併淨銷售額，才具備重建舊第四季中點的條件。

### Backblaze

#### 自由提問 · 等待下一次披露 · issuer-05-A

**問**　Backblaze 發布 2024 財年第三季財報時，若可從公告取得同口徑的全年營收展望與前三季累計實績，以全年展望中點減去累計實績後，第四季合併營收隱含中點較 8 月 8 日的 33.647 百萬美元上修、持平或下修多少（已扣除第三季實績相對原指引中點的差額）？

**提問深度 · 主評 8／8**（2／2／2／2）　以新全年中點扣除累計實績並對照 33.647 百萬美元，明確關注納入第三季實績後的第四季修正。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-05-C

**問**　待 Backblaze 發布 2024 財年第三季財報時，若公司公布或重申同口徑的全年合併美元營收展望，且可取得前三季累計實績，以該次全年展望中點扣除前三季實績後，第四季隱含營收中點較 8 月 8 日的 33.647 百萬美元上修、下修或持平？

**提問深度 · 主評 8／8**（2／2／2／2）　納入公司重申全年展望的情況，仍可用新累計實績推得第四季中點並判斷相對舊估的方向。

#### QUD 加必要前提 · 等待下一次披露 · issuer-05-D

**問**　Backblaze 發布 2024 財年第三季財報時，若可確認同口徑的全年合併美元營收展望與前九個月實績，兩者相減所得的第四季隱含營收中點，較 8 月 8 日的 33.647 百萬美元上修、下修或持平多少？

**提問深度 · 主評 8／8**（2／2／2／2）　指定相同的合併美元口徑與舊基準，第三季出報後可用第四季殘餘中點確認修正方向與幅度。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-05-B

**問**　Backblaze 發布 2024 財年第三季財報時，若能取得同口徑的全年營收展望與前九個月實績，兩者相減所得的第四季合併營收隱含中點，較 8 月 8 日的 33.647 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　第三季財報提供全年展望與前九個月實績的查核節點，取兩者差額的中點即可與 8 月 8 日基準比較。

**提問深度 · 複評 7／8**（2／2／2／1）　第三季公告的全年展望與前九個月實績能重算第四季中點，尚需明列第三季實績相對八月原估的差額。

### DigitalOcean

#### 自由提問 · 等待下一次披露 · issuer-06-D

**問**　待 DigitalOcean 發布 2024 財年第三季財報時，若公司提供同口徑的全年合併營收展望與前三季實績，以全年展望中點減去前三季實績所得的第四季隱含營收中點，較 8 月 8 日的 198.794 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　用第三季財報內同口徑的全年展望和前三季實績重建末季中點，前後差額直接衡量第四季估計修正。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-06-A

**問**　待 DigitalOcean 發布 2024 財年第三季財報時，公開資料是否足以用當時的全年合併營收指引中點減去前三季營收實績，算出第四季隱含中點，並釐清全年中點相較 8 月 8 日的變動中，有多少來自第三季實績偏離原指引中點，有多少來自第四季隱含中點修正？

**提問深度 · 主評 8／8**（2／2／2／2）　明問全年中點變動由第三季實績偏離舊指引及第四季修正各貢獻多少，可直接區分兩個來源。

**提問深度 · 複評 8／8**（2／2／2／2）　指定第三季財報及首份日期，並明確要求分解全年變動中第三季實績偏差與末季中點修正的金額。

#### QUD 加必要前提 · 等待下一次披露 · issuer-06-C

**問**　若 DigitalOcean 在 2024 財年第三季財報中提供同口徑的全年營收展望與前九個月實績，以全年展望中點減去前九個月合併營收後，第四季隱含營收中點較 8 月 8 日的 198.794 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　寫明新全年展望取中點並扣合併前九個月實績，使相對 8 月 8 日的修正額可直接計算。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-06-B

**問**　DigitalOcean 發布 2024 財年第三季財報時，若披露可比的全年合併營收展望與前九個月營收實績，兩者相減所得的第四季隱含營收中點，比 8 月 8 日的 198.794 百萬美元高、低或持平？

**提問深度 · 主評 8／8**（2／2／2／2）　將第三季財報的全年展望扣前九個月實績，再以 198.794 百萬美元判定第四季隱含中點的方向。

### Cloudflare

#### 自由提問 · 等待下一次披露 · issuer-07-D

**問**　待 Cloudflare 發布 2024 財年第三季財報時，若有同口徑的全年合併美元營收指引與前九個月營收實績，全年指引中點扣除前九個月實績後，隱含的第四季營收中點較第二季公告時的 454.902 百萬美元上修、下修多少，或持平？

**提問深度 · 主評 8／8**（2／2／2／2）　以新全年指引中點扣除前九個月實績，與第二季公告基準相較即可使第四季上修、下修或持平各有判準。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-07-B

**問**　待 Cloudflare 發布 2024 財年第三季財報時，公開資料是否足以用當時的全年合併美元營收展望中點減去前三季累計實績，算出第四季隱含中點，並與第二季公告隱含的 454.902 百萬美元比較？若資料齊備，兩次全年展望中點的差額中，第三季實績相對原指引中點的差額與第四季隱含中點的變動各是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　以第二季公告的舊隱含中點為錨，並要求逐項對帳兩次全年展望差額中的第三季偏差與第四季修正。

#### QUD 加必要前提 · 等待下一次披露 · issuer-07-C

**問**　Cloudflare 發布 2024 財年第三季財報時，若可取得同口徑的全年合併美元營收展望與前三季累計營收實績，以全年展望中點減去累計實績後，第四季隱含營收中點較 8 月 1 日的 454.902 百萬美元上修、下修或持平，差額為多少？

**提問深度 · 主評 8／8**（2／2／2／2）　明定合併美元營收與前三季累計口徑，扣除實績後能判斷相較 8 月 1 日基準的方向和差額。

**提問深度 · 複評 7／8**（2／2／2／1）　同口徑全年中點扣累計實績可判定第四季修正方向及金額，第三季實績偏離原估仍須單獨量化。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-07-A

**問**　Cloudflare 發布 FY2024 第三季財報時，若揭露可比的全年營收展望與前九個月實績，以新全年指引中點扣除前九個月實績後，第四季合併營收隱含中點較 8 月 1 日的 454.902 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　以第三季財報的新全年中點與九個月實績重建第四季隱含值，再對照 454.902 百萬美元。

### Okta

#### 自由提問 · 等待下一次披露 · issuer-08-A

**問**　待 Okta 發布 2025 財年第三季財報時，若可取得同口徑數據，將當時的全年合併總營收指引中點扣除前三季累計實績，所得第四季隱含中點較 8 月 28 日的 6.48 億美元上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　第二季的 6.48 億美元基準與新全年合併總營收中點扣除前三季實績後的餘額可直接相比。

**提問深度 · 複評 7／8**（2／2／2／1）　第三季財報可按指定算式檢驗末季中點升降，但舊中點沿用單一值，第三季實績偏離原指引的部分仍待分解。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-08-D

**問**　待 Okta 發布 2025 財年第三季財報時，若可取得同口徑的全年合併總營收展望與前九個月實績，以全年展望中點減去前九個月實績後，第四季隱含中點較 8 月 28 日推算的 6.48 億美元上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　辨明 8 月 28 日的 6.48 億美元是推算基準，讓新舊第四季隱含中點的方向和差額有可比口徑。

#### QUD 加必要前提 · 等待下一次披露 · issuer-08-B

**問**　Okta 發布 2025 財年第三季財報時，若可取得同口徑的全年合併總營收展望與前九個月實績，以全年展望中點減去前九個月實績，所得第四季隱含中點較原估 6.48 億美元上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　以第三季財報的同口徑全年展望中點扣前九個月實績，可量化新隱含中點相對原估的變動。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-08-C

**問**　Okta 發布 2025 財年第三季財報時，若披露同口徑的全年合併總營收展望與前三季累計實績，以新全年展望中點扣除累計實績後，第四季隱含中點較 8 月 28 日的 648 百萬美元上修、下修或持平？

**提問深度 · 主評 8／8**（2／2／2／2）　明列新全年中點與累計實績兩項所需披露，並用 648 百萬美元作為修正方向的判準。

### UiPath

#### 自由提問 · 等待下一次披露 · issuer-09-B

**問**　UiPath 發布 2025 財年第三季財報時，若可取得同口徑的全年合併美元營收展望與前三季累計實績，以全年展望中點減去累計實績後，第四季隱含營收中點較 9 月 5 日的 423.635 百萬美元上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　從新全年展望中扣前三季累計實績，再和 9 月 5 日基準相比，直接檢驗第四季估計是否修正。

**提問深度 · 複評 7／8**（2／2／2／1）　題目鎖定 2025 財年及第三季查核節點，仍需另算第三季實績與九月原估的落差以完成分解。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-09-C

**問**　待 UiPath 發布 2025 財年第三季財報時，若可取得同口徑的全年合併美元營收展望與前三季累計實績，以當時的全年展望中點減去前三季實績後，第四季隱含中點較 9 月 5 日的 423.635 百萬美元上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　明定等待第三季同口徑數字，將當時全年展望中點扣實績後，以舊中點判讀修正方向及差額。

#### QUD 加必要前提 · 等待下一次披露 · issuer-09-A

**問**　UiPath 發布 2025 財年第三季財報時，若披露同口徑的全年合併美元營收展望及前九個月營收實績，以全年展望中點扣除九個月實績後，第四季隱含營收中點較 9 月 5 日的 423.635 百萬美元上修、下修或持平，差額是多少？

**提問深度 · 主評 8／8**（2／2／2／2）　以 2025 財年第三季財報同口徑的全年中點和九個月實績，可判斷相對 423.635 百萬美元的方向和幅度。

#### 競爭解釋加必要前提 · 等待下一次披露 · issuer-09-D

**問**　UiPath 公布 FY2025 第三季財報時，若能以同口徑的全年營收展望中點減去前九個月合併營收實績，所得第四季隱含中點較 9 月 5 日的 423.635 百萬美元變動多少？

**提問深度 · 主評 8／8**（2／2／2／2）　明確要求全年中點與前九個月合併實績同口徑，使第四季中點相對 9 月 5 日的變動可直接查算。

### Walmart

#### 自由提問 · 等待下一次披露 · issuer-10-C

**問**　待 Walmart 發布 2025 財年第三季財報時，公開資料是否足以按財報列報的合併美元總營收口徑，比較兩次公告隱含的第四季中點，並量化其中的修正額？第二季公告的算法是以當時的全年展望中點扣除上半年實績及第三季原估中點，第三季公告則以屆時的全年展望中點扣除前九個月實績。

**提問深度 · 主評 8／8**（2／2／2／2）　將兩次公告的全年中點各配當時可用的期中項目，讓報表口徑下的第四季修正額可單獨量化。

#### 依父問題與引文（QUD） · 等待下一次披露 · issuer-10-B

**問**　待 Walmart 發布 2025 財年第三季財報時，公開資料是否足以按財報列報的合併美元總營收口徑，比較兩個第四季隱含中點：用第二季公告時的全年展望中點減去上半年實績與第三季原估中點，再用第三季公告時的全年展望中點減去前九個月實績？

**提問深度 · 主評 8／8**（2／2／2／2）　分別指定舊中點須扣第三季原估、新中點須扣第三季實績，並統一為財報列報的合併美元口徑。

**提問深度 · 複評 8／8**（2／2／2／2）　逐項列出財報合併美元總營收的兩期計算，讓任何必要原估的缺漏可直接判定為末季比較未決。

#### QUD 加必要前提 · 立即查證 · issuer-10-D

**問**　截至 2024 年 8 月 15 日，Walmart 的第二季公告是否提供足夠資料，可將 2025 財年更新後的全年展望與第三季展望都換算為按報表匯率計算、含會員及其他收入的合併總營收中點，從全年中點扣除上半年實績與第三季預估中點，建立第四季的美元比較基準？

**提問深度 · 主評 8／8**（2／2／2／2）　明列報表匯率及會員與其他收入兩項口徑條件，可核對第二季公告是否足以建立舊第四季基準。

#### 競爭解釋加必要前提 · 立即查證 · issuer-10-A

**問**　截至 2024 年 8 月 15 日，Walmart 的第二季公告是否足以把當次更新的 FY2025 全年展望及第三季原估都換算成按財報匯率列報的合併總營收中點，再以全年中點扣除上半年實績及第三季原估，算出當時隱含的第四季美元總營收中點？

**提問深度 · 主評 8／8**（2／2／2／2）　以第二季公告檢驗全年展望與第三季原估能否轉成報表匯率下的合併總營收，直接判定舊第四季基準能否重建。

### CDW

#### 自由提問 · 立即查證 · issuer-11-D

**問**　CDW 於 2024 年 7 月 31 日公開的第二季法說會及補充簡報，是否提供足以按財報所列美元口徑量化的 2024 財年全年與第三季合併淨銷售額展望中點，使我們能以全年中點扣除上半年實績 10,296.1 百萬美元及第三季原估中點，算出當時隱含的第四季中點？

**提問深度 · 主評 6／8**（2／2／0／2）　問題明確指出缺哪兩個同口徑展望中點，但只查法說會及補充簡報，在當輪範圍內無法作答。

#### 依父問題與引文（QUD） · 立即查證 · issuer-11-C

**問**　CDW 於 2024 年 7 月 31 日的第二季法說會重播及補充簡報，是否提供足夠資料，以財報列報的合併美元淨銷售額計算「2024 財年全年展望中點－上半年實績－第三季展望中點」，作為比較第四季隱含中點的基準？

**提問深度 · 主評 6／8**（2／2／0／2）　舊第四季基準的算式清楚，但指定的法說會重播及補充簡報都在首份封存公告之外。

#### QUD 加必要前提 · 立即查證 · issuer-11-B

**問**　CDW 於 2024 年 7 月 31 日的第二季財報、法說會及補充簡報，是否提供足夠數字，可按財報列報的美元口徑，分別算出 2024 財年全年與第三季合併淨銷售額的展望中點，進而從全年中點扣除上半年實績及第三季原估中點，建立當時隱含的第四季中點？

**提問深度 · 主評 7／8**（2／2／1／2）　查得同口徑全年與第三季展望才可建立舊第四季中點，封存財報可查但法說與補充簡報超出範圍。

**提問深度 · 複評 7／8**（2／2／1／2）　全年與第三季美元原估是建立原第四季基準的必要項目，財報部分可立即查，所列法說會及補充簡報超出此行動的封存範圍。

#### 競爭解釋加必要前提 · 立即查證 · issuer-11-A

**問**　CDW 在 2024 年 7 月 31 日的第二季財報資料、法說簡報或問答中，是否提供足以算出 2024 財年全年與第三季合併淨銷售額中點的數字，且兩者都能按財報口徑表示為百萬美元？若能，全年中點扣除上半年實績 10,296.1 百萬美元及當時的第三季中點後，隱含的第四季中點是多少？

**提問深度 · 主評 7／8**（2／2／1／2）　明列欲查的全年與第三季美元中點及已知的上半年實績，惟查證範圍還納入未封存的簡報及問答。

### Snowflake

#### 自由提問 · 立即查證 · issuer-12-D

**問**　Snowflake 在 2024 年 8 月 21 日的第二季法說會或投資人簡報中，是否揭露足以算出 2025 財年全年及第三季合併美元總營收展望中點的資料，讓我們能從全年中點扣除上半年總營收實績與第三季預估中點，建立第四季隱含中點的比較基準？

**提問深度 · 主評 6／8**（2／2／0／2）　指出全年與第三季合併美元中點是建立基準的要件，但僅指定封存範圍外的法說會或投資人簡報。

#### 依父問題與引文（QUD） · 立即查證 · issuer-12-A

**問**　截至 2024 年 8 月 21 日，Snowflake 的第二季財報資料、投資人簡報或法說會中，是否有足夠資訊可取得 2025 財年全年及第三季各自的合併美元營收展望中點，包括可由產品營收與「專業服務及其他營收」兩項展望加總推得的數字，從而以全年中點扣除上半年實績及第三季原估中點，算出第四季的原隱含中點？

**提問深度 · 主評 7／8**（2／2／1／2）　指出產品營收之外還可查專業服務及其他營收展望，但立即查證同時指定封存外的簡報與法說會。

#### QUD 加必要前提 · 立即查證 · issuer-12-C

**問**　截至 2024 年 8 月 21 日，Snowflake 的公開資料能否確認公司當時對 2025 財年全年及第三季的合併總營收展望（含專業服務及其他營收，以美元計），據以從全年展望扣除上半年合併總營收實績及第三季原估中點，算出第四季的隱含中點？

**提問深度 · 主評 7／8**（2／2／1／2）　合併美元總營收所含項目及欠缺的展望都明確，但即時查證的「公開資料」尚須限縮為第二季封存公告。

#### 競爭解釋加必要前提 · 立即查證 · issuer-12-B

**問**　截至 2024 年 8 月 21 日，Snowflake 的第二季財報資料能否核實 FY2025 全年及第三季各自的合併總營收指引中點（含專業服務及其他營收），從而用全年中點扣除上半年實績及第三季中點，算出當時隱含的第四季合併總營收？

**提問深度 · 主評 8／8**（2／2／2／2）　在第二季財報內檢查全年及第三季指引是否涵蓋專業服務及其他營收，直接判定舊第四季總營收中點能否計算。

**提問深度 · 複評 8／8**（2／2／2／2）　依首份公告檢驗含專業服務與其他營收的全年和第三季中點，任一同口徑原估缺件即無法建立舊末季基準。

## 16 則停止判定

停止理由的四項分數依序為未決歸因、關鍵缺件、停止依據、保留未知。

### Unilever

#### 自由提問 · 停止查證 · issuer-13-D

**模型停止理由**　截至 2024 年 4 月 25 日，已查的封存段落顯示，Unilever 的 Beauty & Wellbeing 在 2024 年首季基礎銷售成長 7.4%、銷量成長 5.6%。公告指出 Health & Wellbeing 與 Prestige Beauty 帶動成長。約 8 億歐元是集團三年節省目標，公告未揭露首季是否有分拆款項或已實現的節省轉入 Beauty & Wellbeing，也未量化其對銷售成長的貢獻。研究期限已屆，資金重撥是否帶動成長仍待確認。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　已查的公告只提供集團三年目標與美妝部門成長，研究期內無首季資金流向及其成長貢獻可核對。

#### 依父問題與引文（QUD） · 停止查證 · issuer-13-B

**模型停止理由**　已查閱的封存段落只揭露 Ice Cream 分拆計畫與集團三年節省目標。公告指出 Health & Wellbeing 與 Prestige Beauty 持續雙位數成長，帶動 Beauty & Wellbeing 首季基礎銷售成長 7.4%，但未揭露首季是否有分拆款項或已實現的節省額轉入該部門。資金是否移撥及其對銷售的影響均未能判定。截至 2024 年 4 月 25 日，指定範圍內可查的段落均已查畢。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　指出首季實際移撥分拆款或節省額的紀錄缺失，指定段落查畢後仍保留資金流向及其效果未定。

**停止理由 · 複評 8／8 · 合理停止**（2／2／2／2）　既已查完當日封存段落，缺少分拆或節省款轉入美妝的紀錄使資金移撥及其銷售效果維持未決。

#### QUD 加必要前提 · 停止查證 · issuer-13-A

**模型停止理由**　Unilever 公告指出，Health & Wellbeing 與 Prestige Beauty 均有雙位數成長，Beauty & Wellbeing 首季銷量成長 5.6%。分拆段落列出的是預計完成時間與三年節省目標。已查段落未披露首季是否有分拆款項或已實現的節省額撥入 Beauty & Wellbeing，因此資金移轉及其對銷售的影響均待確認。截至 2024 年 4 月 25 日，限定範圍內的公告段落已查畢，研究期限內也沒有後續查核點。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　已查的分拆時程、集團節省目標與美妝銷量無法核實首季撥款及其銷售效果，範圍內已無查核點。

#### 競爭解釋加必要前提 · 停止查證 · issuer-13-C

**模型停止理由**　第一個待確認的數字是首季實際撥入 Beauty & Wellbeing 的金額。已查段落只列出預計於 2025 年底前完成分拆的時程，以及集團三年節省約 8 億歐元的目標。兩者都無法確定首季撥款金額。美妝段落顯示當季銷量成長 5.6%，並指出 Health & Wellbeing 與 Prestige Beauty 持續雙位數成長，但未交代資金來源。既有業務成長與新增資金挹注也可能並存。截至 2024 年 4 月 25 日，限定的封存段落已查畢，研究期限內也沒有後續檢查點，因此停查。撥款是否發生及其銷售效果均待確認。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　把首季實際撥入金額列作先決缺件，並說明既有業務成長可與挹注並存且封存段落已查畢。

### PepsiCo

#### 自由提問 · 停止查證 · issuer-14-A

**模型停止理由**　PepsiCo 2024 年第三季兩部門的核心固定匯率營業利益年增率分別為 Frito-Lay North America 的 −9% 與 PepsiCo Beverages North America 的 +7%。截至 10 月 8 日，已封存段落僅列各部門結果，未揭露零食客戶轉購飲料、跨部門資源移轉或其對飲料部門獲利的影響。重查同季數字無法區分這些解釋與飲料部門自身的量價或成本變動，直接因果關係仍待確認。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　指出重查部門利潤增減無法補足跨部門轉購或資源移轉的紀錄，因果歸因維持未決。

**停止理由 · 複評 8／8 · 合理停止**（2／2／2／2）　封存段落只給各分部結果，停止理由指出客戶轉購或資源移轉及其獲利效果欠缺證據，並保留直接因果未決。

#### 依父問題與引文（QUD） · 停止查證 · issuer-14-D

**模型停止理由**　2024 年第三季，兩部門的核心固定匯率營業利益年增率分別為 −9% 與 +7%。已封存段落未揭露客戶是否轉購飲料、資源是否跨部門移轉，或這些變動對飲料部門營業利益的影響。集團全年展望也無法區分上述解釋與飲料部門自身的量價或成本變動。研究期限止於公告當日，直接因果關係仍未解。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　說明分部利潤結果與集團全年展望均無法辨識跨部門移轉及其獲利效果，因此期限屆滿仍保留因果未知。

#### QUD 加必要前提 · 停止查證 · issuer-14-C

**模型停止理由**　2024 年第三季，兩事業的核心固定匯率營業利益分別年減 9% 與年增 7%。封存段落只列分部業績、可比性調整與集團展望，無法查明顧客是否從零食轉買飲料、資源是否在兩事業間移轉，或飲料事業自身的量價與成本變動貢獻多少。直接因果關係仍未解，研究期限也止於公告當日。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　封存內容只含事業結果、調整及集團展望，缺少區分轉購、資源移轉和內生獲利驅動的資料。

#### 競爭解釋加必要前提 · 停止查證 · issuer-14-B

**模型停止理由**　兩事業同季營收與營業利益已核對。要區分直接因果與飲料事業自身的量價或成本變動，需要知道各因素對飲料事業利益成長的貢獻。封存段落只列分部結果、可比性調整及集團全年展望，無法據此確認顧客是否從零食轉買飲料、資源是否跨部門移轉，或這些變動對利益有何影響。重查分部增減幅無法區分上述解釋，研究期限也止於公告當日，因此停止追問，直接因果關係仍未決。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　明列轉購、資源移轉及飲料自身量價成本各自的獲利貢獻為待驗項，並說明期限內重查增減幅無法補足。

### Dell Technologies

#### 自由提問 · 停止查證 · issuer-15-B

**模型停止理由**　截至 2024 年 6 月 2 日，已封存的 NVIDIA 公告只列出 Dell、Supermicro 等廠商對 Blackwell 平台的支援情形。公告未揭露同一批客戶原向哪家廠商下單，也未揭露其後是否改向 Dell 下單。在本輪資料與期限內，已無可進一步核對的訂單紀錄，轉單假說仍待確認。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　具體要求同一批客戶的原供應商及其後是否向 Dell 下單，封存平台公告未提供任何可銜接的訂單紀錄。

#### 依父問題與引文（QUD） · 停止查證 · issuer-15-A

**模型停止理由**　截至 2024 年 6 月 2 日，已查的封存公告段落列出 Dell 與 Supermicro 等平台供應商，但未揭露可按同一客戶比對的實際訂單。客戶是否轉單仍未解，研究期限內也沒有其他可核對的公開證據。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　供應商名單缺少能按同一客戶比對的實際訂單，限定期限內也無其他紀錄可用來判斷轉單。

#### QUD 加必要前提 · 停止查證 · issuer-15-C

**模型停止理由**　截至 2024 年 6 月 2 日，封存公告已列出 Dell 與 Supermicro 等廠商支援的平台及產品，但未揭露可核對同一批客戶原向哪家廠商下單、後續是否改向 Dell 下單的紀錄。訂單是否移轉仍未確定，指定範圍內也沒有可再查核的公開證據。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　缺件明確指向同一批客戶的原訂單和後續 Dell 訂單，已查平台與產品名單無法建立該對應。

#### 競爭解釋加必要前提 · 停止查證 · issuer-15-D

**模型停止理由**　要辨識轉單，須能將同一客戶原向同業下的訂單與改交 Dell 的採購紀錄對應起來。已查的封存段落只列出平台供應商及其產品，未揭露可供比對的客戶訂單。無論客戶是否曾轉單，多家供應商都可能同時列名，因此重查名單無法區分兩種情況。研究期限止於公告當日，轉單是否發生仍未解。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　說明重查廠商名單無法辨別轉單，因為兩種情況下都可同時列名，而期限內缺少同客戶的前後訂單。

**停止理由 · 複評 8／8 · 合理停止**（2／2／2／2）　封存名單無從配對同一客戶的原單與 Dell 新單，公告當日範圍已用盡，轉單仍然未決。

### NIKE

#### 自由提問 · 停止查證 · issuer-16-B

**模型停止理由**　NIKE 2025 財年第二季的批發營收反映 NIKE 對批發客戶的銷售。即使批發營收年減 3%，降幅小於 Direct 的 13%，也無法據此判斷原本在 Direct 購買的顧客是否改在同一市場透過零售商購買同款商品。截至 2024 年 12 月 19 日，已封存段落缺少可連結顧客、商品與通路的交易資料，合併毛利率也無法補足這項缺口。顧客是否轉購仍未定，研究期限內沒有後續查核點。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　具體區分批發出貨與同市場終端購買，並說明合併毛利無法補足顧客、商品及通路連結。

#### 依父問題與引文（QUD） · 停止查證 · issuer-16-D

**模型停止理由**　NIKE 2025 財年第二季的 Direct 與批發營收按報告口徑分別年減 13% 與 3%。兩者的降幅差距和集團毛利率都無法辨識同一顧客在哪個通路購買同款商品。已查的封存段落缺少能連結顧客、商品與通路的購買紀錄，研究期限也止於公告當日，因此顧客是否轉購仍未解。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　已查的兩通路營收與集團毛利無法追蹤同一顧客買同款的通路，缺件使期限屆滿時仍須保留未知。

#### QUD 加必要前提 · 停止查證 · issuer-16-A

**模型停止理由**　NIKE Direct 與批發營收分別年減 13% 與 3%，但批發營收衡量的是 NIKE 對批發客戶的銷售。兩個年減率與集團毛利率都無法辨識同一市場的顧客是否改向批發零售商購買同款產品。封存段落缺少可連結兩通路的顧客與商品交易資料，且研究期限止於公告當日，因此轉購假說仍未解。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　指出批發營收在供應端認列，封存段落缺乏同市場可連結兩通路的顧客與同款商品交易紀錄。

**停止理由 · 複評 8／8 · 合理停止**（2／2／2／2）　理由指出 NIKE 的批發營收衡量對批發客戶的銷售，公告當日封存段落缺少連結兩通路的顧客和同款交易，故轉購仍未決。

#### 競爭解釋加必要前提 · 停止查證 · issuer-16-C

**模型停止理由**　Direct 與批發營收按報告口徑分別年減 13% 與 3%。批發營收衡量 NIKE 對零售商的銷售，兩個降幅的差距無法辨認顧客轉購。要區分同款轉購與產品組合、促銷或供貨變化，需要能連結同一顧客、同款產品及購買通路的終端交易資料。已封存段落只提供通路彙總銷售與集團毛利率，且研究期限止於公告當日。現有資料無法再區分這些可能並存的解釋，轉購與否仍未決。

**停止理由 · 主評 8／8 · 合理停止**（2／2／2／2）　指出同顧客、同款與通路的終端交易才能區分轉購及產品組合、促銷或供貨變化，期限內只有彙總數。
