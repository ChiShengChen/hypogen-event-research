"""Summarize completed frozen pilot. Does not request models or alter outputs."""
import collections
import json
from pathlib import Path

P=Path(__file__).resolve().parent
def read(n):return json.loads((P/n).read_text())
events=read('events.json');summary=read('summary.json');freeze=read('freeze.json')
a=json.loads((P/'judge_prompt_0.txt').read_text().split('\n',1)[1]);b=json.loads((P/'judge_prompt_1.txt').read_text().split('\n',1)[1])
assert len(a)==len(b)==len(summary['paired'])
for x,y in zip(a,b):assert (x['id'],x['event'],x['A'],x['B'])==(y['id'],y['event'],y['B'],y['A'])
records={}; totals={}
for arm in ('native','hypogen'):
 xs=[read(f"{e['id']}_{arm}.json") for e in events]
 for e,x in zip(events,xs):
  assert x['id']==e['id'] and x['arm']==arm
  records[(e['id'],arm)]=x
 totals[arm]={'available':sum('card' in x for x in xs),'turns':sum(x['model_turn_count'] for x in xs),'input':sum(u.get('input_tokens') or 0 for x in xs for u in x['usage']),'cached':sum(u.get('cached_input_tokens') or 0 for x in xs for u in x['usage']),'output':sum(u.get('output_tokens') or 0 for x in xs for u in x['usage']),'seconds':sum(x['elapsed_seconds'] for x in xs),'unknown_usage':sum(any(u.get('input_tokens') is None or u.get('output_tokens') is None for u in x['usage']) or not x['usage'] for x in xs)}
for e in events:assert records[(e['id'],'native')]['packet']==records[(e['id'],'hypogen')]['packet']
paired={x['id']:x for x in summary['paired']};missing={x['id']:x for x in summary['missing']}
assert len(paired)+len(missing)==len(events)
counts=collections.Counter(x['outcome'] for x in paired.values());print('counts',dict(counts),'missing',len(missing),'totals',totals)
lines=['# Frozen fresh-event V18 versus native pilot','',f"Frozen event data: `{freeze['hashes']['events_sha256']}`; parent main `e2b9b4a` plus source SHA-256 snapshot in `freeze.json`. 12 issuer announcements across sectors, concise paraphrases, no actual outcomes supplied; the provided packet was unverified and identical in both arms. The model may have seen these historical events during training. Company names exclude the twenty in the immediately preceding two studies, but five have appeared elsewhere in repository material; see `dedup.json`. This is a limited search, not proof of newness.",'','## Outcome','',f"Native cards: **{totals['native']['available']}/{len(events)}**. Hypogen cards: **{totals['hypogen']['available']}/{len(events)}**. Quality votes on {len(paired)} comparable pairs: native {counts['native']}, Hypogen {counts['hypogen']}, undecided {counts['undecided']}; {len(missing)} pairs are absent and listed separately. These are two same-model preference votes on a convenience sample, not independent human judgment, verified public availability, causal benefit or realized financial forecast accuracy.",'','| ID | Issuer | Native card | Hypogen card | Two reversed-order judgments |','| --- | --- | --- | --- | --- |']
for e in events:
 i=e['id']; n='yes' if 'card' in records[(i,'native')] else 'no';h='yes' if 'card' in records[(i,'hypogen')] else 'no'
 if i in paired:
  z=paired[i];v=f"{z['vote0']['winner']}, {z['vote1']['winner']} → {z['outcome']}"
 else:v='not scored: a card missing'
 lines.append(f"| {i} | {e['target']} | {n} | {h} | {v} |")
lines+=['','The judge prompts were mechanically checked: each pair uses identical event information, exactly reversed A/B order. Matching preferences are not proof the proposed information can actually be obtained. Disagreements or ties are undecided. Generated cards were not redrawn.','', '## Generation token usage','', '| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum of per-call seconds | Missing usage records |','| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
for arm in ('native','hypogen'):
 t=totals[arm];lines.append(f"| {arm} | {t['available']}/{len(events)} | {t['turns']} | {t['input']:,} | {t['cached']:,} | {t['output']:,} | {t['seconds']:.1f} | {t['unknown_usage']} |")
lines+=['','### Independent model judging overhead','', '| Judge | Input | Cached input (subset) | Output |','| --- | ---: | ---: | ---: |']
for i in (0,1):
 u=read(f'judge_{i}.json').get('usage') or {};lines.append(f"| {i} | {u.get('input_tokens')} | {u.get('cached_input_tokens')} | {u.get('output_tokens')} |")
lines+=['','Both arms used the same data, model and planned single generation call, but different prompts, schemas and actual token usage. **No server-enforced output-token or dollar cap was available in the CLI**, so this was not a strict equal-budget or equal-cost experiment. Cached input is a subset, not extra input; no pricing or actual billing was measured. Wall time includes local CLI overhead and summed concurrent call durations, not end-to-end elapsed time. Judge tokens above are additional.','', 'CLI `--strict-config` rejected proposed `max_output_tokens`, `max_completion_tokens`, `model_max_output_tokens`, `model_max_tokens`, `output_token_limit` and `model_output_token_limit`; experimental app-server JSON schemas exposed no known output-token or spending cap. Context-window and compaction controls are not output caps. No claims of hard budget enforcement are made.','', '## Raw artifacts and limitations','', '- Each N?? JSON has the model-visible packet, raw model messages, selected card or failure, usage and per-call elapsed time; session IDs are hashed. `freeze.json` records source hashes and environment version. `judge_prompt_*.txt`, `judge_*.json`, `judge_freeze.json` and `summary.json` preserve independent votes and assignments.', '- With the current nested environment, a transparent CLI PATH shim adds `-c project_doc_max_bytes=0` equally to both arms; the production command retains `--ignore-user-config`, sandbox and disabled tools. This changes the CLI startup configuration and should be reproduced explicitly. The CLI binary, launcher, and Python version hashes are frozen; model weights, external runtime, and Python dependencies are not fully pinned.', '- The comparison projects each system output to the same six public fields; additional Hypogen gap notices are saved in its raw result but are not shown to blind judges. The quality vote is therefore not a full user-workflow or human usability test.', '- The candidate set is not a prospective study, does not test CRPS, realized outcomes or generalization; absence of significant evidence must not be read as proof of no real difference. No prior Hypogen version was generated in this trial.', '']
(P/'RESULTS.md').write_text('\n'.join(lines))
