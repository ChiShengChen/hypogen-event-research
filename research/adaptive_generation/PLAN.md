# V16 paired development check

Freeze before generation on the merged snapshot 1ef0224. Four purposively selected public, single-disclosure packets from Hypogen_dev12_sealed_replay.zip. D04 and D06 test subscription economics. D10 and D12 test channel and cost mechanisms. Reuse makes this development data. Read only packets/Dxx.json. No outcomes, earlier generations, reviewer preferences or hindsight in the prompt.

## Generation

Eight fresh, context-isolated hosted Codex sessions on the same default model, one per event and arm, no retries. Instruct each session to use no tools. The local nested CLI could not initialize on its read-only filesystem. Use the compact projection below for the two main hypotheses only. Pass the same fields in each pair, then append the extra instruction only to arm 16. Archive the four strings per stance. The application supplies the shared issuer, horizon and claim reference on replay. The full application has a longer prompt, additional sections and validation. No inference about the quality of those sections. The budget matches calls and requested output length. Record overruns. The host does not report exact input, reasoning or output tokens.

Common instruction

> 你是獨立研究員。只用下列公告，不使用任何工具、外部資訊或事後知識。未來180天，哪組假說最值得花一小時查核？繁中，僅回傳 JSON 二維陣列，第一列多、第二列空。每列依序四個字串 [營運機制與損益及量級缺口,催化事件,公開來源與期限內可觀察的指標和比較基準及方向,同口徑反證]。兩條因果路徑要相異，避免同一指標正反翻寫。標記代理限制，未揭露不算反證。不得捏造數字。兩列字串合計上限320字元。

Extra instruction for 16, shared verbatim with the application

> 先比較競爭解釋，找出能讓兩者判斷分歧的公開觀察。寫明無事件基準與變動的損益項，適用時以價格、數量、單位成本或固定成本推導損益翻轉條件。缺數字時用符號或方向，列明缺項。優先選能以一次查核排除一種解釋的預測。

## Review and scoring

Two fresh isolated hosted reviewers, same family, no tools, blinded to version. Show complete pairs, same event facts. First reviewer sees 16 as B,A,A,B on D04,D06,D10,D12. Second sees reversed sides and reversed case order. Choose A, B or tie for the one-hour decision, weighing first-principles operating economics, disclosure feasibility, scope-matched falsifiability and discrimination equally. Ask for a short reason. Score a case as a win or loss only with unanimous directional preference, otherwise unresolved. Report individual votes, agreement and all cases. No replacements for failures. Four cases cannot establish superiority. Equivalent visible budgets do not imply equal tokens.

## Separate engineering controls

Hold the archived ASML draft fixed. Compare fixed-order selection with joint selection, replay hypothetical support, opposition and unknown observations, and check cost stopping. Check V12 cache equivalence and V16 isolation. Test regeneration with explicit negative records only. These simulations do not supply evidence of real-world correctness.
