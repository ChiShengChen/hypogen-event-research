# Native-first: does Hypogen's check improve a finished card?

Written 2026-12-22 before any model output existed for these events. Results are in `RESULTS.md`.

## Question

Six pilots found no event in which a Hypogen card was preferred to a direct one. This run keeps the direct card and uses Hypogen only as a checker (`research_app/native_check.py`): the model writes the whole card, the checker lists figures, citations and quotations that the packet does not support, and the model revises once.

## Why the events are different

The checker was run on the 60 native cards saved in earlier pilots. After the reader was fixed for filing-form names it flagged two figures, both calculations that the card itself labels as such, and no invented figure. Those packets hold a headline and at most two sentences, so there was nothing to get wrong. This run uses twelve results or deal announcements with 9 to 12 reported figures each, most with the prior-year value, dated 2026-11-02 to 2026-12-21, after the models' stated knowledge cutoff of October 2026. Those 60 cards were the development set; the checker is frozen before generation here.

The figures are given as structured facts (metric, basis, period, value, prior-year value), one per evidence id, transcribed by an agent from the release. They are not quotations; the source link is recorded. A second agent re-reads each source and compares every value before the freeze. An undetected transcription error would affect all arms alike, because cards are judged against the packet and not against the release.

## Arms

All three share one draft per event, so drafting luck cannot separate them.

- **native**: the draft (same instruction as in earlier pilots).
- **self**: the draft revised once by the same model, told to re-check it against the data.
- **check**: the same revision instruction plus the checker's findings. If there are no findings, the draft stands and no call is made.

`self` is the control that matters: it spends the same extra call without Hypogen. Generator: agent alias `sonnet`; auditors and judges: alias `opus`; one fresh agent per call, 3,200-character cap, no redraws, same wrapper as `../claude_three_arm/PROTOCOL.md`.

## Outcomes, fixed in advance

1. **Primary: factual errors against the packet.** Two auditors independently read every distinct card with its packet, in shuffled order, without arm names. They list each statement that contradicts the packet or presents as fact something the packet does not contain (wrong value, metric, period, direction or arithmetic; invented fact). Conditions, the card's own thresholds labelled as such, hypotheses and named data gaps are not errors. An error counts when both auditors list it; those that only one lists are reported separately.
2. **Checker accuracy on the drafts**: how many audited errors it flagged, and how many flags point at no error.
3. **Secondary: preference**, check vs native and check vs self, judged twice with A and B reversed; a preference needs both orders to agree. Identical cards are reported as unchanged and not judged.

## Decision rule

The check earns its place only if `check` has fewer confirmed errors than `self`. If the drafts have at most two confirmed errors in total, the run cannot show a benefit, and the result is reported as "nothing to correct", not as success.

## Limits

Twelve events, one draft each, auditors from the generator's model family, no human rating. The checker cannot see a correct figure attached to the wrong metric, period or direction.
