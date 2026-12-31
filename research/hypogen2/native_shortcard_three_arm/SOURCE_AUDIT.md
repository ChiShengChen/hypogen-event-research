# Source and overlap audit

Twelve primary company announcements or issuer-filed SEC press-release exhibits were opened. `source_quote` values are brief verbatim fragments, not complete articles; title fragments and independently composed `event_text` paraphrases are explicitly labeled. The inputs do not include post-announcement outcomes. A proposed acquisition is not described as completed; the two announced completions are described as completed. Purchase price, enterprise value, revenue, and contract amount are distinct quantities. For U04, EUR 95 million is Cemosa's trailing-twelve-month net sales, not Huhtamaki's revenue or the acquisition price.

The `as_of` dates are the release dates, not a claim of a particular market time or that all release information was available before the market close. U04 is very recent, announced on 2026-12-30, and has no mature post-announcement outcome; it is suitable for hypothesis-generation quality scoring, not a completed financial-outcome backtest. These public announcements could have appeared in model training. Source availability or presence of an exact quote does not establish that the proposed metrics will later be separately disclosed or causally identify the impact.

The set is a convenience sample of releases returned by source searches, with a large majority concerning acquisitions or disposals; it is not representative of the full event population. Any result should be interpreted as a small-sample, event-mix-specific comparison.

Company-target overlap was checked by case-insensitive string matching against the `target` fields of the 23 `research/hypogen2/**/events.json` files in `/tmp/hypogen-263-audit`, including `goal_three_arm`, `claude_three_arm` (#238) and `head_to_head` (#260). There were zero direct target matches. This check does not cover event datasets using other filenames, ticker aliases, target subsidiaries, semantic equivalents, or model training data; therefore we cannot establish universal novelty. No model generation or outcome-based selection was performed in this data preparation.

U04's issuer-hosted page is used instead of its issuer-issued press-wire copy. U11 and U12 are issuer-filed SEC Exhibit 99.1 press releases. For U09 the title is explicitly a title fragment. Company-release statements about future timing, synergies or performance are expectations, never observed outcomes.

U02 has an additional independently published and separately identified source: AutoNation's October 23, 2025 SEC earnings release, before the December 11 event, states 2025 third-quarter company revenue of $7.0 billion. This is consolidated company revenue, not the acquired dealership's revenue; it is an earlier period and must not be described as a result of the acquisition. Its URL, date and quotation must remain separate from the acquisition announcement.

SHA-256 of `events.json`: `56b219d65807d76791e432e47cc53c2642f331576e45b6369d0f151bfe1e7093`.
