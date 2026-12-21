"""Generate a full-denominator report without additional model requests."""
from collections import Counter
import json
from pathlib import Path
P=Path(__file__).resolve().parent
def read(n):return json.loads((P/n).read_text())
events=read('events.json');cases={x['id']:x for x in events};f=read('freeze.json');l=read('budget_ledger.json');s=read('summary.json');ledger={x['id']:x['arms'] for x in l['rows']}; arms=('old','new','native');pairs=(('new','old'),('new','native'),('old','native'));results={}
for a in arms:
 xs=[read(f"{e['id']}_{a}.json") for e in events]
 for e,x in zip(events,xs):assert x['id']==e['id'] and x['arm']==a
 results[a]={'cards':sum('card' in x for x in xs),'turns':sum(x.get('model_turn_count',0) for x in xs),'input':sum(u.get('input_tokens') or 0 for x in xs for u in x['usage']),'cached':sum(u.get('cached_input_tokens') or 0 for x in xs for u in x['usage']),'output':sum(u.get('output_tokens') or 0 for x in xs for u in x['usage']),'seconds':sum(x.get('elapsed_seconds') or 0 for x in xs),'unknown':sum(not x['usage'] or any(u.get('input_tokens') is None or u.get('output_tokens') is None for u in x['usage']) for x in xs),'eligible':sum(ledger[e['id']][a]['eligible'] for e in events)}
for e in events:
 packets=[read(f"{e['id']}_{a}.json").get('packet') for a in arms]
 visible=[p for p in packets if p is not None]
 assert not visible or all(x==visible[0] for x in visible)
print('generation',results)
lines=['# Frozen three-arm retrospective comparison','',f"Source corpus SHA-256 `{f['hashes']['events']}`. Old = unmerged PR #236 head `{f['old_commit']}`; new = updated source tree hashed at freeze; native = direct single model call. All three use the same frozen model-visible packet per event. The information consists of source title and short issuer quote(s), collected at the real UTC time recorded in `collection.json`, plus source URL and announcement date. For date-only publication timestamps, end-of-day UTC is a conservative approximation. The benchmark is retrospective, not a real-time historical forecast; training contamination is unknown. A quote or numeric lead alone does not establish downstream metric accessibility or financial causality.",'','## Full-sample counterbalanced preference','', '| Pair | Both cards | Left preferred | Right preferred | Undecided | Missing pairs |','| --- | ---: | ---: | ---: | ---: | ---: |']
for left,right in pairs:
 key=left+'_'+right;d=s[key];counts=Counter(x['outcome'] for x in d['paired']); assert len(d['paired'])+len(d['missing'])==len(events)
 if d['paired']:
  x=json.loads((P/f'judge_prompt_{key}_0.txt').read_text().split('\n',1)[1]);y=json.loads((P/f'judge_prompt_{key}_1.txt').read_text().split('\n',1)[1]);assert len(x)==len(y)==len(d['paired'])
  for a,b in zip(x,y):assert (a['id'],a['event_packet'],a['A'],a['B'])==(b['id'],b['event_packet'],b['B'],b['A'])
 print(key,'full',dict(counts),'missing',len(d['missing']))
 lines.append(f"| {left} vs {right} | {len(d['paired'])} | {counts[left]} | {counts[right]} | {counts['undecided']} | {len(d['missing'])} |")
lines+=['','Only concordant non-tie votes count as preferences. Every pair used exactly reversed positions and the same event packet; all available cards were scored even if over the qualification thresholds. Pairwise results reuse the same event and generated cards and are not independent. Two same-family model sessions are not independent human reviewers; position swapping does not eliminate model or style bias. A single stochastic output per method cannot isolate an update effect from random variation. Scores are not CRPS or realized outcomes.','', '## Precommitted common qualification (post hoc, not a hard cap)','',f"Each usable card qualifies only if one completed generation call reports input ≤{l['input_limit']:,} and output ≤{l['output_limit']:,} tokens. This was specified before generation. Cached input is a subset of input. The CLI does not provide verified server-enforced output/token/dollar limits: calls can actually exceed the threshold, and it is not a strict equal-budget experiment. Over-limit cards, no-card and unknown-usage results remain in the ledger and full-sample comparisons.",'','| Pair | Both qualified | Left only qualified | Right only qualified | Neither qualified | Both-qualified left / right / undecided |','| --- | ---: | ---: | ---: | ---: | --- |']
for left,right in pairs:
 key=left+'_'+right;d=s[key];out={x['id']:x['outcome'] for x in d['paired']};g=Counter();q=Counter()
 for e in events:
  v=ledger[e['id']];a=v[left]['eligible'];b=v[right]['eligible'];g['both' if a and b else 'left' if a else 'right' if b else 'neither']+=1
  if a and b:
   assert e['id'] in out;q[out[e['id']]]+=1
 print(key,'groups',dict(g),'qualified_quality',dict(q))
 lines.append(f"| {left} vs {right} | {g['both']} | {g['left']} | {g['right']} | {g['neither']} | {q[left]} / {q[right]} / {q['undecided']} |")
lines+=['','## Case-by-case ledger','', '| ID | Issuer | Old qualifying / in / out | New qualifying / in / out | Native qualifying / in / out | New vs old | New vs native | Old vs native |','| --- | --- | --- | --- | --- | --- | --- | --- |']
for e in events:
 i=e['id'];v=ledger[i]
 def fmt(a):
  r=v[a];return ('yes' if r['eligible'] else ','.join(r['issues']))+f" / {r['input']} / {r['output']}"
 def score(key):
  x=next((r for r in s[key]['paired'] if r['id']==i),None)
  return x['outcome'] if x else 'missing card'
 lines.append(f"| {i} | {e['target']} | {fmt('old')} | {fmt('new')} | {fmt('native')} | {score('new_old')} | {score('new_native')} | {score('old_native')} |")
lines+=['','## Actual generation usage','', '| Arm | Cards | Completed turns | Input | Cached input (subset) | Output | Sum per-call seconds | Missing usage |','| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
for a in arms:
 r=results[a];lines.append(f"| {a} | {r['cards']}/{len(events)} | {r['turns']} | {r['input']:,} | {r['cached']:,} | {r['output']:,} | {r['seconds']:.1f} | {r['unknown']} |")
lines+=['','## Independent judging overhead','', '| Pair | Direction | Input | Cached input (subset) | Output |','| --- | --- | ---: | ---: | ---: |']
for left,right in pairs:
 key=left+'_'+right
 for i in (0,1):
  q=P/f'judge_{key}_{i}.json'
  if not q.exists():continue
  u=read(q.name).get('usage') or {};lines.append(f"| {key} | {i} | {u.get('input_tokens')} | {u.get('cached_input_tokens')} | {u.get('output_tokens')} |")
lines+=['','Input includes common CLI context and cached input is a subset. Sum of per-call seconds under concurrency is not end-to-end latency. There were no actual billed-dollar, human-labor or server-side budget measurements. Judge calls are additional.','', '## Reproducibility and limits','', '- `freeze.json` and `frozen_packets.json` record source hashes and exact common inputs. Q12 contains two separate excerpts: E1 is the unaudited pro forma footnote; E2 attributes the amount to acquired FBM. They are not one contiguous quotation. `visible_metric_candidates` is only a literal input clue, not independent verification, attribution or proof of public access.', '- Raw per-arm JSON retains full model responses, production screening and extra notices, packet, output or failure, token receipt and timing. `budget_ledger.json` hashes every response and registers all eligibility reasons before judges. Exact anonymized prompts, six model-judge messages and mappings are saved separately.', '- Scoring uses a common six-field card; additional product/UI warning fields are retained in raw outputs but omitted from blind scoring. It is not a complete user-interface or human-review study. Three pairs each use their own two fresh judge sessions; no preselection verdict is reused as an outcome.', '- The PATH shim adds `-c project_doc_max_bytes=0` uniformly in the nested environment. CLI and Python versions and binary hashes are recorded; model weights, system prompt, external service and all dependency versions are not completely pinned. A capped qualification rule does not undo tokens actually spent.', '- The sample is a small historical convenience sample, not a prospective study, a CRPS study, or independent expert assessment. Use source audit and dedup notes to assess actual source and novelty limitations.','']
(P/'RESULTS.md').write_text('\n'.join(lines))
