# Hypogen 與直接 Astra：假說品質與下一問深度

實驗日期：2026-12-01。這是既有 8 案的新推論與兩輪匿名模型覆核。Hypogen 提供更多可繼續研究的不同機制；可配對的單條假說平均以直接 Astra 較高，下一問則相近。本輪沒有證明 Hypogen 全面優於直接 Astra。

本 PR 公開程式、方法與彙總數字。原始 request／answer、證據包、評審完整回答與 replay archive 已另行交付研究者，不納入此 PR。

## 版本與比較條件

- 精確程式基線：[`247584b`](https://github.com/ChiShengChen/hypogen-event-research/commit/247584b64b300dd7c7a5e2d45f46d746bfcb9355)，即 [PR #3](https://github.com/ChiShengChen/hypogen-event-research/pull/3) 的跨欄交付版本。本 PR 疊在 #3 分支；其合併前不可直接在舊 main 執行 runner。
- 固定 4 個正例、4 個歸因陷阱，來自舊 E1 開發資料，不是未見保留集。案例為 Sempra、GE Vernova、Cummins、Digital Realty、Macy’s、Baxter、Johnson Controls、Roku。
- 兩臂的生成 context 逐值相同，均明確請求 `gpt-6.2-astra`、全新 `fork_turns=none` 工作階段；每案每臂一次生成、一次下一問，共 32 個實驗 request slots，沒有事後重抽。
- Hypogen 使用正式 V12 提示、schema 與驗證；直接 Astra 使用既有 E6 的簡短提示和 `LinkedHypotheses` schema。兩臂共用確定性展示／引用定位層，每案至多三條。
- 下一問使用各自第一條交付候選，無候選時從原問題與缺件出發。這是 benchmark 轉接，包含上游選題影響，不能當成固定父假說下的提示消融。
- CLI 初始化失敗後改由隔離代理工作階段執行。精確 snapshot、provider calls、tokens、模型延遲與成本不可觀測；相同工作數不等於等算力。

方法契約見 [protocol.md](protocol.md)、[rubric.md](rubric.md)。兩者保留原始封存版本；其中完整資料交付的文字指向已另外交付研究者的資料包，不表示所有資料已公開。

## 結果

| 指標 | Hypogen | 直接 Astra | 分母／判讀 |
| --- | ---: | ---: | --- |
| 假說六軸合計平均 /12 | 10.90 | 11.30 | 可配對 5 案；H 勝／平／負 2／0／3 |
| 下一問四軸合計平均 /8 | 7.86 | 7.71 | 可配對 7 案；H 勝／平／負 2／4／1 |
| 交付候選 | 24 | 13 | 8 案，每案至多 3 條 |
| 有用且不同機制總數 | 15、14 | 9、9 | 兩輪評審的計數，非信賴區間 |
| 已有據且不同機制總數 | 7、6 | 6、6 | 與有用待驗證候選分開 |
| 有效下一步 | 8 案兩輪皆是 | 6 案皆是、1 案分歧、1 案失敗 | 完整 8 案分母 |
| 負例正確處理 | 4/4 | 4/4 | 指定歸因缺件保持未決 |
| 重大錯誤旗標 | 0 | 0 | 模型覆核未標記，非人類確認無錯 |

可機械讀取的逐案數值及分項摘要：[summary-public.json](summary-public.json)。此檔不包含原始問題、假說或評審理由。

Astra 在三案合理交付零條假說，假說平均記 NA，缺件與下一步另評；沒有補零或刪除案例。其中一案的下一問未通過共同 schema，保留為交付失敗，不修補或重抽。這分別解釋假說 n=5 與問題 n=7。

假說六軸為證據邊界、機制、必要前提、預測、可否證與研究可用性；下一問四軸為聚焦、辨識、查證、更新，每軸 0–2。先在案例及輪次內平均候選，再平均兩輪，最後案例等權。停止或缺失深度為 NA，適當性另外評。總分不是正確機率。

## 判讀與限制

- Hypogen 的可觀測預測平均較高，可否證性與研究可用性較低。研究目標對齊及重複機制是優先改善項目。
- Hypogen 的下一問主要在查證可執行性較高，不能由 0.14 分差宣稱問題普遍更深。
- 120 個可評問題分項中 114 個滿分，30 個問題與輪次組合中 24 個四軸滿分；量尺有明顯天花板。
- Roku 的假說優劣方向在兩輪相反；Digital Realty 的 Astra 問題適當性有分歧。Sempra 主要路徑有據命中的門檻具有定義敏感性，不能把原判 3/4 對 4/4 解讀為完全遺漏融資機制。
- 兩輪為同模型的分開工作階段，非獨立人類評審。這些舊開發案例只各生成一次；沒有未見保留集、實際後續查證、實現資訊增益或成本優勢證據。
- Hypogen 的 5 條 business linkages、29 條 stance cases 全數通過既有驗證，8 個下一問均未被改寫；未做驗證器消融，未修改 production 預設。

方法偏離照實保留：匿名順序採案例索引平衡交替及第二輪反序，與 rubric 的 fixed-seed 隨機描述不同；`repetition`、`action_feasibility` 沒有獨立 schema 欄位，只在理由／行動／有效下一步中呈現；無根據目標歸因的分母由 8 修正為 rubric 指定的 4 個負例，未改評分。一次重播的 Pydantic 截斷 input repr 排序不同，wrapper 僅保留原錯誤文字。

## 程式與重播

新增四個腳本，保留實驗原版 bytes：

- `benchmarks.quality_depth_paired`：封存、解析、正式驗證、下一問轉接及匿名匯出。
- `benchmarks.quality_depth_review`：兩輪評審請求、schema 及回覆核對。
- `benchmarks.quality_depth_report`：案例等權聚合、缺值／分歧處理及完整報告。
- `benchmarks.quality_depth_resume`：保留既有驗證失敗的原始錯誤文字；不修補答案。

**完整重播需要研究者已收到的封存包，這個公開 PR 本身不含該包。** 從 repository 根目錄先建立精確基線，再將下方範例的 `/absolute/path/Hypogen_vs_Astra_replay_20261201.zip` 改成手上的封存檔路徑：

```bash
git worktree add --detach ../hypogen-quality-depth-replay \
  247584b64b300dd7c7a5e2d45f46d746bfcb9355
python -m zipfile -e /absolute/path/Hypogen_vs_Astra_replay_20261201.zip \
  ../hypogen-quality-depth-replay
cd ../hypogen-quality-depth-replay
python -m pip install -r requirements.txt \
  "pydantic==2.13.4" "fastapi==0.141.1" "httpx==0.28.1" "mcp==1.29.0"

python -m benchmarks.quality_depth_paired ingest-generation
python -m benchmarks.quality_depth_paired prepare-questions
python -m benchmarks.quality_depth_resume
python -m benchmarks.quality_depth_paired export-review
python -m benchmarks.quality_depth_review prepare
python -m benchmarks.quality_depth_review ingest
python -m benchmarks.quality_depth_report
```

報告位於該 worktree 的 `output/quality-depth-paired/Hypogen_vs_Astra_20261201.html`。以上只處理封存回答，不呼叫模型；不要對已有封存執行 `prepare` 或覆寫答案。新的模型實驗需另建目錄及派發憑證。

PR 整合時，已用研究者持有的原始包在乾淨 worktree 跑完七步重播，224 項內容 checksum 與 32 份原始回答雜湊全數符合；摘要除生成時間外完全一致。見 [pr-validation.json](pr-validation.json)。原封存 rubric 的兩個 Markdown 換行空白保留原樣，其餘新變更通過 whitespace check。
