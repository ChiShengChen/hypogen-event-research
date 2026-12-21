"""Summarize all generated pairs, including qualification failure; no model calls."""
import collections
import json
from pathlib import Path
P=Path(__file__).resolve().parent
def read(n):return json.loads((P/n).read_text())
events=read('events.json');summary=read('summary.json');freeze=read('freeze.json');ledger=read('budget_ledger.json')
a=json.loads((P/'judge_prompt_0.txt').read_text().split('\n',1)[1]);b=json.loads((P/'judge_prompt_1.txt').read_text().split('\n',1)[1]); assert len(a)==len(b)==len(summary['paired'])
for x,y in zip(a,b):assert (x['id'],x['event_packet'],x['A'],x['B'])==(y['id'],y['event_packet'],y['B'],y['A'])
records={};totals={};budget={r['id']:r['arms'] for r in ledger['rows']}
assert set(budget)=={e['id'] for e in events}
for arm in ('native','hypogen'):
 xs=[read(f"{e['id']}_{arm}.json") for e in events]
 for e,x in zip(events,xs):
  assert x['id']==e['id'] and x['arm']==arm
  records[(e['id'],arm)]=x
 totals[arm]={'available':sum('card' in x for x in xs),'turns':sum(x['model_turn_count'] for x in xs),'input':sum(u.get('input_tokens') or 0 for x in xs for u in x['usage']),'cached':sum(u.get('cached_input_tokens') or 0 for x in xs for u in x['usage']),'output':sum(u.get('output_tokens') or 0 for x in xs for u in x['usage']),'seconds':sum(x['elapsed_seconds'] for x in xs),'unknown_usage':sum(any(u.get('input_tokens') is None or u.get('output_tokens') is None for u in x['usage']) or not x['usage'] for x in xs)}
for e in events:assert records[(e['id'],'native')]['packet']==records[(e['id'],'hypogen')]['packet']
paired={x['id']:x for x in summary['paired']};missing={x['id']:x for x in summary['missing']};assert len(paired)+len(missing)==len(events)
counts=collections.Counter(x['outcome'] for x in paired.values());groups=collections.Counter()
for e in events:
 d=budget[e['id']];groups[('both' if d['native']['eligible'] and d['hypogen']['eligible'] else 'native_only' if d['native']['eligible'] else 'hypogen_only' if d['hypogen']['eligible'] else 'neither')]+=1
qual=collections.Counter(paired[e['id']]['outcome'] for e in events if e['id'] in paired and budget[e['id']]['native']['eligible'] and budget[e['id']]['hypogen']['eligible'])
print('all_quality',dict(counts),'missing',len(missing),'budget_groups',dict(groups),'both_qualified_quality',dict(qual),'usage',totals)
lines=['# Original-release Hypogen versus native pilot','',f"Event corpus SHA-256 `{freeze['hashes']['events_sha256']}`; model, CLI, source hashes and protocol frozen before generation in `freeze.json`. Both methods received the same original announcement title and short verbatim source fragment, URL and date; collection and `as_of` were 2026-12-22. Archived paraphrases and later outcomes were not supplied. This is retrospective, not a real-time forecast; models may have seen later information during training. A source excerpt supports only its literal text, not the existence of proposed public metrics. See `SOURCE_AUDIT.md` and `dedup.json` for limited source and novelty checks.",'','## Raw quality: all available cards, including over-budget outputs','',f"Native cards: {totals['native']['available']}/{len(events)}; Hypogen cards: {totals['hypogen']['available']}/{len(events)}. On {len(paired)} comparable pairs: native {counts['native']}, Hypogen {counts['hypogen']}, undecided {counts['undecided']}; {len(missing)} cases have a missing card. These are same-model preferences on a convenience sample, not evidence of human preference, verified public availability, realized prediction quality or statistically established superiority.",'','## Precommitted common qualification — not an execution or spending cap','',f"A qualifying output requires one completed call, input ≤{ledger['input_limit']:,} tokens and output ≤{ledger['output_limit']:,} tokens per arm plus a usable card. These thresholds were fixed before generation and are checked after each call. Cached input is already included in input. Both arms may actually consume more: no hard provider token cap or equal-dollar budget was available. Over-limit cards remain in raw quality evaluation, with all usage recorded.",'',f"Across {len(events)} events: both arms qualified {groups['both']}; native only {groups['native_only']}; Hypogen only {groups['hypogen_only']}; neither {groups['neither']}. Within the both-qualified subset: native {qual['native']}, Hypogen {qual['hypogen']}, undecided {qual['undecided']}. Missing cards and any input/output overages remain explicit below; absence is not a model-judge win.",'','| ID | Issuer | Native eligibility / input / output | Hypogen eligibility / input / output | Full-sample reversed votes |','| --- | --- | --- | --- | --- |']
for e in events:
 i=e['id'];d=budget[i]
 def fmt(arm):
  v=d[arm];return ('eligible' if v['eligible'] else ', '.join(v['issues']))+f" / {v['input']} / {v['output']}"
 if i in paired:
  z=paired[i];v=f"{z['vote0']['winner']}, {z['vote1']['winner']} → {z['outcome']}"
 else:v='not scored: a card missing'
 lines.append(f"| {i} | {e['target']} | {fmt('native')} | {fmt('hypogen')} | {v} |")
lines+=['','Each pair has identical full event packet and exactly reversed A/B cards. Only identical non-tie votes count as a preference; ties or disagreements are undecided. Blinding does not remove style cues or model bias. The two same-model judge calls are not independent human experts.','', '## Token usage and timing','', '| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum of per-call seconds | Missing usage records |','| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
for arm in ('native','hypogen'):
 t=totals[arm];lines.append(f"| {arm} | {t['available']}/{len(events)} | {t['turns']} | {t['input']:,} | {t['cached']:,} | {t['output']:,} | {t['seconds']:.1f} | {t['unknown_usage']} |")
lines+=['','### Judge overhead (additional)','', '| Judge | Input | Cached input (subset) | Output |','| --- | ---: | ---: | ---: |']
for i in (0,1):
 u=read(f'judge_{i}.json').get('usage') or {};lines.append(f"| {i} | {u.get('input_tokens')} | {u.get('cached_input_tokens')} | {u.get('output_tokens')} |")
lines+=['','Same data, model and planned one generation call do not mean equal token usage, provider cost or dollars. Input includes CLI model context; cached counts are a subset. Wall time sums per-call durations under concurrency, not end-to-end elapsed time. No actual price, billing, human labor or server-side budget was measured. Judge usage is additional. Strict CLI tests rejected common max-output configuration fields; app-server protocol exposed no verified spending or output-token cap.','', '## Artifacts and limitations','', '- `P??_native.json` and `P??_hypogen.json` contain full production packet, raw responses, output or failure, token usage and per-call elapsed time. `budget_ledger.json` hashes outputs and records every eligibility reason before judging. `judge_prompt_*.txt`, `judge_*.json`, `judge_freeze.json` and `summary.json` preserve votes and blinded assignments. No successful response was redrawn.', '- The identical six-field output projection excludes extra Hypogen gap notices, which remain available in raw output. Thus model preferences are not a complete assessment of the analyst UI or human usability.', '- A transparent PATH shim adds `-c project_doc_max_bytes=0` equally for both CLI arms in this nested runtime; production retains `--ignore-user-config`, sandbox and disabled tools. Python/CLI version and binary hashes are frozen; dependencies, system prompt, external backend and model weights are not fully pinned.', '- This small convenience sample tests model preference, not CRPS or factual outcomes. No immediately previous Hypogen implementation or actual human reviewer was included.','']
(P/'RESULTS.md').write_text('\n'.join(lines))
