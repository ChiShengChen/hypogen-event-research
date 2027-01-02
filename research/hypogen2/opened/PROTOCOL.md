# Does a question count as answered only when a document was read?

Written 2026-12-22. Frozen with code hashes and events before the first call.

## Question

The second search of a long brief looks up three questions from each side. Until now a question was "found" as soon as any page from an allowed site came back. In `../undated` that was wrong in about a quarter of the cases: 11 of 47 found questions had not one figure in what came back. The pages were download lists, notices that only point to a PDF, and files known by their title. They then went to the writer as evidence. In one brief 25 lines cite such pages, and "a report exists" is listed among the disclosed facts.

What changes, for live long briefs only:

- The searcher says for each source whether its text was read. A file that would not open, or a page that only links to one, is no longer evidence. The reader gets it as a place to look, and the writer is told that it exists, that it was not read, and that this is not the same as "not disclosed".
- The searcher states the answer itself and whether it is complete. The log then says found, partly found or not found. An answer counts only if at least one document was read and passed the program's gates.
- The searcher is told to open the file behind a listing page and to look for the same figures in another official document when a file will not open. It gets three page opens for each question where it had two, because the listing takes one.
- The program looks at the record of the search tool: a page that only ever returned an error is no longer accepted as seen.

| Arm | Code |
|---|---|
| **current** | `main` at `8ea5995` |
| **opened** | this branch |

- Both arms run as live events with the clock fixed at 2026-12-22 23:59:59 UTC.
- The first collection, the draft and the questions are shared, because the calls are identical. So **each question is searched once by each version**, and the two results can be compared. The rewrites are separate.
- The last check of the figures is the same code in both arms and is left out.
- Every model call is answered by a Claude agent and replayed through the product code. One answer per call, no redraws. Writing, planning, searching and opening pages again use `sonnet`; judges, readers and verifiers use `opus`.
- One agent answers up to four question lists, or the searches of one event. Each brief has an agent of its own.
- Web tasks in both arms may only open addresses that a search or an opened page gave. If a page is refused, the agent goes on without it.
- An agent that hangs on a permission prompt has given no answer. It is stopped and its task is started once more. If that hangs too, the searches of that file count as failed, as a timeout would in the product. Every such case is reported.

## Rehearsal

The instruction was tried on six events of `../undated`, and two of their briefs were rewritten with the result. They are not used here. Two things came out of it:

- A second search for questions that stayed open, by another route, was built and dropped again. It settled one of the ten it was used on, and the first instruction now covers that case.
- Early wordings let through answers that gave nothing the question asked for, or only repeated a figure from it. The wording now excludes both.

## Events

Twelve company announcements dated 2026-12-11 to 2026-12-21: four from Taiwan and two each from Japan, South Korea, Europe and the United States. Chosen by agents that do not see this protocol (`choose_TW.txt`, `choose_JK.txt`, `choose_EU.txt`). No issuer used in an earlier test here. The announcement states a figure for its size, about 2% of yearly revenue or more as far as the agent can tell.

Where the title gives no figure, the disclosed one is appended (R02, R03, R07, R08, R11). The filing site of the issuer's exchange or regulator is added to the allowed domains, as a user of the product would do. Doubts noted by the choosing agents, kept as they are:

- R03 皇普: the contract is between related builders, so it may be a cost commitment and not an order won.
- R04 惠特: an addition to a budget approved in November.
- R10 Lleida.net: contracts signed during 2026, partly renewals.
- Revenue figures behind the size estimates come partly from the agents' memory.

## Outcomes, fixed in advance

1. **Empty answers (primary).** Two readers per question get the question and what each version brought, without names and with the sides reversed for the second reader. They split the question into the figures and facts it asks for and mark which of them each side gives. An answer is empty if the log shows the question as found or partly found and neither reader finds anything it asks for.
2. **What the search delivers.** The share of the asked items that each version brings, as the mean of both readers, over all 72 questions. A question that brought no document counts as zero.
3. **Preference.** Each pair of briefs judged twice with the order reversed; a preference needs both to agree. Same question as in the earlier tests of the long brief.
4. **Errors.** From each brief up to ten passages that cite the second search or say that something is not known, drawn by the seed. Each is read against the evidence by a reader who sees one version of the event. Another agent marks every listed error `material`, `minor` or `rejected`. Counted are passages with a confirmed material error.
5. **Is it really on the page?** The new instruction asks for an answer, which could tempt the searcher to make one up. For each event and version up to two documents with figures, drawn by the seed, are opened again by another agent and compared.

The program also reports: questions shown as not found although both readers find something, documents, unread places, length, model calls.

## Decision rule

The change is recommended for merging only if all five hold:

1. `opened` has at most half as many empty answers as `current`.
2. The share delivered is at most 5 points lower.
3. `current` is preferred in at most three more events than `opened`.
4. `opened` has at most five more passages with a confirmed material error.
5. `opened` has at most two more pages with a wrong figure.

The first is what the change is for. The others allow for chance, because every search is a separate draw: in the rehearsal the same question was answered in one run and not in the next. If a condition fails, the change stays out of `main` and the result is recorded.

## Known weaknesses

- Twelve events and one search per question and version. Differences in what is delivered are partly luck; the interval is reported, resampled by event.
- The new version may open one more page per question. Part of any gain comes from that.
- The readers see that some documents were not read. That shows a difference between the sides, not which one is new.
- Condition 1 compares what the program says with what readers find, so it favours a version that claims less. Condition 2 and the count of answers that were not claimed are there to show whether it claims too little.
- The program's look at failed pages cannot be tested here, because the agents' web tool leaves no such record. Unit tests cover it, built from the event format in Codex's public source.
- Claude's page reader is refused by several exchange sites. Codex's own web search may reach other pages, in both arms.
- The first collection still counts unread pages as evidence, in both arms. That is left for a later change.
- All agents are Claude models. No estimate is scored against what happens later.

## Size

About 120 agent calls: 3 for the events, 6 for collecting, 12 drafts, 6 for the questions, 24 for searches, 24 rewrites, 8 for judging, 12 for reading the questions, 8 for the passages, 12 for opening pages again, 3 for verifying.
