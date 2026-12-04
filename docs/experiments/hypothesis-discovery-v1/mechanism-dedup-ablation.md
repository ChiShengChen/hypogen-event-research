# Mechanism selection on the six Discovery v1 development cases

The candidate adds a final selection instruction to identify the cause and intervening process, remove repeated explanations, and replace them with independently testable alternatives supported by the evidence. The four original answer sets were frozen. The same three Astra Work sessions that generated the original Hypogen answers and graded the pilot completed one candidate generation and two independent, masked five-way reviews. Reviewers had previously seen the four original answer sets. The candidate generator had previously answered the same cases. Familiarity and generation variance limit causal attribution. No external paid API calls. The candidate used 8,193 of the common 8,500 UTF-8 bytes. Provider snapshot and internal compute are unavailable.

| Method | Q /12 | D /8 | Alignment /2 | Mechanisms /3 |
|---|---:|---:|---:|---:|
| direct | 11.83 | 7.75 | 2.00 | 3.00 |
| reflection | 12.00 | 7.08 | 2.00 | 3.00 |
| diverse | 11.92 | 7.67 | 2.00 | 3.00 |
| hypogen | 11.33 | 7.75 | 2.00 | 2.67 |
| candidate | 12.00 | 7.83 | 2.00 | 3.00 |

Relative to original Hypogen under the same ballots, the candidate increased Q by 0.67 and D by 0.08. Both reviewers counted three distinct mechanisms for Ingenuity and Webb, up from two per case. Q rose from 10 to 12 in each. DART question depth increased by 0.5 on average. Other case means were unchanged.

| Control | Review | Paired Q gain | Paired D gain | Guards pass | Gate passes |
|---|---:|---:|---:|---|---|
| direct | 1 | 1/6 | 1/6 | True | False |
| direct | 2 | 1/6 | 0 | True | False |
| reflection | 1 | 0 | 2/3 | True | False |
| reflection | 2 | 0 | 5/6 | True | False |
| diverse | 1 | 1/6 | 1/6 | True | False |
| diverse | 2 | 0 | 1/6 | True | False |

The native gate requires both gains to reach 0.5 against every control in both rounds. None of the six comparisons passed. Reflection reached the Q ceiling in both rounds. Direct Astra left only 1/6 point of Q headroom in each round. Keep this rule experimental. The six cases serve as development regressions. They cannot establish stable superiority.

Dataset SHA-256 `ca685a7a3cbbf71cecc18c10fa89eb7d549a9579097598d44e64baa1bbca33c2`. New ballots cover all 30 answer sets each. The private replay contains the five answer sets, original and current reviews, reason text, mappings and scoring script. From the matching checkout, set PYTHONPATH to its root and run python dv-dedup/evaluate.py pack then python dv-dedup/evaluate.py score from the extracted archive.

Replay SHA-256 `732a61417d789e50ae336b08ef9f78dca45383f39abd05244720976107b3b3f5`.
