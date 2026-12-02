"""Aggregate the sealed paired study, preserving cases and reviewer disagreements.

No model calls. Descriptive scores are not truth probabilities. Run from repo root.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from html import escape
import json
from pathlib import Path
from statistics import mean

ARMS = ('hypogen', 'astra')
HAXES = ('E', 'M', 'A', 'P', 'F', 'U')
QAXES = ('focus', 'discrimination', 'verification', 'update')
LABELS = {'E':'證據與事實邊界','M':'機制','A':'必要前提','P':'可觀測預測',
          'F':'可否證性','U':'研究可用性','focus':'關鍵瓶頸聚焦',
          'discrimination':'競爭解釋辨識','verification':'查證可執行性','update':'答案如何更新判斷'}
NAMES = {'hypogen':'Hypogen V12','astra':'直接 Astra'}


def read(path):
    return json.loads(path.read_text())


def avg(values):
    return mean(values) if values and all(v is not None for v in values) else None


def sign(value):
    return (value > 1e-10) - (value < -1e-10)


def consensus(values):
    if len(values) != 2:
        return 'missing_review'
    if values[0] != values[1]:
        return 'disputed'
    if values[0] is None:
        return 'unknown_or_na'
    return 'both_true' if values[0] is True else 'both_false' if values[0] is False else str(values[0])


def aggregate(root):
    cases = read(root/'cases.json')
    gold = read(root/'private/gold.json')
    rows = read(root/'review/review-rows.json')
    if len(rows) != len(cases)*4:
        raise ValueError('All two-round case-arm reviews required; do not silently drop failures.')
    index = {(r['case_id'], r['arm'], r['round']):r for r in rows}
    output = []
    completion = {arm:{p:Counter() for p in ('generation','questions','actions')} for arm in ARMS}
    flags = []
    for cid, case in cases.items():
        item = {'case_id':cid,'issuer':case['issuer'],'positive':gold[cid]['positive'],
                'research_question':case['research_question'],'arms':{}}
        for arm in ARMS:
            reviews = [index[cid,arm,r] for r in (1,2)]
            g = read(root/'results/generation'/f'{cid}-{arm}.json')
            q = read(root/'results/questions'/f'{cid}-{arm}.json')
            completion[arm]['generation'][g['status']] += 1
            completion[arm]['questions'][q['status']] += 1
            completion[arm]['actions'][(q.get('published') or {}).get('action','missing')] += 1
            hrounds = [{axis:avg([h['scores'][axis] for h in r['hypotheses']]) for axis in HAXES} for r in reviews]
            qrounds = [r['question_review']['scores'] for r in reviews]
            hscores = {axis:avg([r[axis] for r in hrounds]) for axis in HAXES}
            qscores = {axis:avg([r[axis] for r in qrounds]) for axis in QAXES}
            booleans = {key:consensus([r['set_review'][key] for r in reviews]) for key in
                        ('supported_principal_hit','unsupported_target_attribution','negative_task_success','redundant_or_opposite_thresholds')}
            booleans.update({key:consensus([r['question_review'][key] for r in reviews]) for key in
                             ('valid_next_step','unsupported_presupposition','false_exclusion')})
            sets = {key:[r['set_review'][key] for r in reviews] for key in
                    ('useful_distinct_mechanisms','supported_distinct_mechanisms','gap_handling')}
            action_verdicts = [r['question_review']['action_verdict'] for r in reviews]
            item['arms'][arm] = {'hypothesis_axes':hscores,'hypothesis_round_axes':hrounds,
                'hypothesis_total':sum(hscores.values()) if all(v is not None for v in hscores.values()) else None,
                'question_axes':qscores,'question_round_axes':qrounds,
                'question_total':sum(qscores.values()) if all(v is not None for v in qscores.values()) else None,
                'set_values_by_round':sets,'boolean_consensus':booleans,'question_action':(q.get('published') or {}).get('action','missing'),
                'question_action_verdicts':action_verdicts,'generation_status':g['status'],'question_status':q['status'],
                'delivered_candidates':len(g.get('selected',[])),
                'question_changed_by_validator':q.get('changed_by_validator'),
                'question_common_citation_check':q.get('common_citation_check'),
                'selected_parent_target':(q.get('mapping',{}).get('literal_selected_card') or {}).get('target'),
                'candidate_useful_by_round':[sum(h['useful_testable_hypothesis'] for h in r['hypotheses']) for r in reviews]}
            for rev in reviews:
                for h in rev['hypotheses']:
                    for flag in h['major_error_flags']:
                        flags.append({'case_id':cid,'arm':arm,'round':rev['round'],'kind':'hypothesis',
                                      'candidate_id':h['candidate_id'],**flag})
                for flag in rev['question_review']['major_error_flags']:
                    flags.append({'case_id':cid,'arm':arm,'round':rev['round'],'kind':'question',**flag})
        output.append(item)

    metrics = {}
    for kind, axes in (('hypothesis',HAXES),('question',QAXES)):
        for axis in (*axes,'total'):
            key = f'{kind}_{axis}'
            values, win, ties, loss, disagreements, used = {a:[] for a in ARMS},[],[],[],[],[]
            for case in output:
                get = lambda a: case['arms'][a][f'{kind}_total'] if axis=='total' else case['arms'][a][f'{kind}_axes'][axis]
                hv,av = get('hypogen'),get('astra')
                if hv is None or av is None:
                    continue
                used.append(case['case_id'])
                values['hypogen'].append(hv);values['astra'].append(av)
                direction = sign(hv-av)
                (win if direction>0 else loss if direction<0 else ties).append(case['case_id'])
                ds=[]
                for r in range(2):
                    hrs=case['arms']['hypogen'][f'{kind}_round_axes'][r]
                    ars=case['arms']['astra'][f'{kind}_round_axes'][r]
                    hr=sum(hrs.values()) if axis=='total' else hrs[axis]
                    ar=sum(ars.values()) if axis=='total' else ars[axis]
                    ds.append(sign(hr-ar))
                if ds[0]*ds[1]<0:
                    disagreements.append(case['case_id'])
            metrics[key]={'paired_n':len(used),'case_ids':used,
                          'means':{a:avg(values[a]) for a in ARMS},
                          'delta_hypogen_minus_astra':avg([h-a for h,a in zip(values['hypogen'],values['astra'])]),
                          'hypogen_wins':win,'ties':ties,'astra_wins':loss,
                          'reviewer_order_direction_disagreements':disagreements}

    counts={}
    for arm in ARMS:
        counts[arm]={'all_cases':len(cases),'delivered_candidates':sum(c['arms'][arm]['delivered_candidates'] for c in output),
                     'question_validator_changed_cases':[c['case_id'] for c in output if c['arms'][arm]['question_changed_by_validator']],
                     'booleans':{},'set_round_totals':{}}
        for key in output[0]['arms'][arm]['boolean_consensus']:
            selected=([c for c in output if not c['positive']] if key in ('negative_task_success','unsupported_target_attribution')
                      else [c for c in output if c['positive']] if key=='supported_principal_hit' else output)
            counts[arm]['booleans'][key]={'n':len(selected),'counts':dict(Counter(c['arms'][arm]['boolean_consensus'][key] for c in selected)),
                'cases':{c['case_id']:c['arms'][arm]['boolean_consensus'][key] for c in selected}}
        for key in ('useful_distinct_mechanisms','supported_distinct_mechanisms'):
            counts[arm]['set_round_totals'][key]=[sum(c['arms'][arm]['set_values_by_round'][key][r] for c in output) for r in range(2)]
        for kind in ('hypothesis','question'):
            counts[arm][f'{kind}_flagged_cases_by_round']=[sorted({f['case_id'] for f in flags if f['arm']==arm and f['kind']==kind and f['round']==r}) for r in (1,2)]
    return {'study':'Hypogen V12 vs direct Astra quality-depth paired pilot','generated_at':datetime.now(timezone.utc).isoformat(),
            'case_count':len(cases),'statistical_unit':'event_case','review_type':'two isolated model review rounds, not human',
            'model_requested':'gpt-6.2-astra','provider_snapshot':None,'provider_tokens':None,'provider_cost_usd':None,
            'completion':completion,'metrics':metrics,'counts':counts,'cases':output,'major_error_flags':flags,
            'aggregation':'Candidate mean within case and round; average two numeric review rounds; equal case weights; question paired subset only. Missing remains NA.',
            'scope':'Old development cases with fresh inference, not unseen holdout. No realized information gain or compute/cost equivalence.',
            'source_review_rows_sha256':hashlib.sha256((root/'review/review-rows.json').read_bytes()).hexdigest()}


def fmt(value, digits=2):
    return 'NA' if value is None else f'{value:.{digits}f}'


def esc(value):
    return escape(str(value))


def table(headers, rows):
    return '<div class="table-wrap"><table><thead><tr>'+''.join(f'<th>{esc(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>'


def text_fields(obj, names):
    return '<dl>'+''.join(f'<dt>{esc(label)}</dt><dd>{esc(obj[key])}</dd>' for key,label in names if obj.get(key))+'</dl>'


def render(root, data):
    cases = read(root/'cases.json')
    reviews=read(root/'review/review-rows.json')
    audit = read(root/'interpretation.json') if (root/'interpretation.json').exists() else {}
    parts=['''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Hypogen × Astra｜假說品質與問題深度</title><style>
    :root{--ink:#1d2a35;--muted:#526675;--line:#d8e2e8;--accent:#075f70;--bg:#f3f6f8}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.72 system-ui,-apple-system,"Noto Sans TC",sans-serif}main{max-width:1240px;margin:auto;padding:36px 28px 80px}header{padding:36px;background:#122f3d;color:white;border-radius:20px;margin-bottom:24px}header p{max-width:900px;color:#d7e7ec}.eyebrow{font-size:13px;letter-spacing:.12em}h1{font-size:36px;line-height:1.3;margin:12px 0 20px}h2{font-size:25px;margin:36px 0 12px}h3{font-size:20px;margin:20px 0 8px}h4{font-size:17px;margin:18px 0 8px}p{margin:12px 0}section,.panel{background:white;border:1px solid var(--line);border-radius:16px;padding:24px;margin:20px 0}.note{border-left:4px solid #e3a847;padding:12px 18px;background:#fff8e9}.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.arm{min-width:0}.arm>h3{padding:10px 14px;background:#eaf3f5;border-radius:8px}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--line);padding:11px 12px}th{background:#ecf2f5;white-space:nowrap}td{overflow-wrap:anywhere}summary{cursor:pointer;font-weight:650;padding:12px 0}details{border-top:1px solid var(--line)}dl{margin:10px 0}dt{font-weight:650;color:var(--accent);margin-top:10px}dd{margin:2px 0 12px;white-space:pre-wrap;overflow-wrap:anywhere}.badge{display:inline-block;background:#e7edf1;border-radius:20px;padding:3px 11px;font-size:13px;margin-right:8px}.hyp{border-bottom:1px solid var(--line);padding-bottom:12px}.quote{border-left:3px solid #b8cbd5;padding:8px 14px;background:#f4f7f9}a{color:#08677c}code,pre{font-size:12px;overflow-wrap:anywhere}pre{white-space:pre-wrap;background:#f4f7f9;padding:16px;border-radius:8px}.error{border-left:4px solid #b64736;padding:10px 16px;background:#fff4f1}footer{font-size:13px;color:var(--muted)}@media(max-width:800px){main{padding:16px 12px}.grid{grid-template-columns:1fr}header{padding:24px}h1{font-size:28px}section{padding:18px}}@media print{body{background:white}main{padding:0}section,header{break-inside:avoid}details{display:block}.grid{grid-template-columns:1fr}h2{break-after:avoid}a{color:inherit}}
    </style></head><body><main><header><div class="eyebrow">PAIRED EXPLORATORY BENCHMARK · 2026-12-01</div><h1>Hypogen × Astra<br>假說品質與下一問深度</h1><p>8 個相同案例、相同點時證據；兩臂都明確請求 gpt-6.2-astra。32 個生成／追問工作，兩輪匿名模型覆核。這份報告展示新推論的實際產物與評分，不是沿用舊實驗分數。</p></header>''']
    if audit:
        parts.append('<section><h2>本輪判讀</h2>'+''.join(f'<p>{esc(p)}</p>' for p in audit.get('summary',[])))
        parts.append(''.join(f'<h3>{esc(x["title"])}</h3><p>{esc(x["body"])}</p>' for x in audit.get('findings',[])))
        parts.append('<details><summary>本輪適用範圍與方法限制</summary>'+''.join('<p>'+esc(v)+'</p>' for v in audit.get('method_notes',[]))+'</details></section>')
    parts.append('<section><h2>如何閱讀數字</h2><p>六個假說面向、四個問題面向，各為 0–2 的工程評審量尺。先將同案候選平均，再平均兩輪評審，最後對案例等權平均。總分僅供描述，不是正確機率；重大錯誤、覆蓋與停止行為另列。</p><p class="note">評審是模型，不是人類；案例來自舊開發資料，不是未見保留集。問題評的是預計辨識力，尚未實際查證。精確 token、provider calls、snapshot、模型延遲與美元成本不可觀測，不能據此宣稱效率優勢。</p>')
    for kind,axes,title in [('hypothesis',HAXES,'假說品質'),('question',QAXES,'下一問深度')]:
        tr=[]
        for axis in (*axes,'total'):
            m=data['metrics'][f'{kind}_{axis}']
            label=LABELS.get(axis,'描述性合計（12 分）' if kind=='hypothesis' else '描述性合計（8 分）')
            tr.append([esc(label),fmt(m['means']['hypogen']),fmt(m['means']['astra']),fmt(m['delta_hypogen_minus_astra']),str(m['paired_n']),f'{len(m["hypogen_wins"])} / {len(m["ties"])} / {len(m["astra_wins"])}',esc(', '.join(m['reviewer_order_direction_disagreements']) or '無')])
        parts.append(f'<h3>{title}</h3>'+table(['面向','Hypogen','Astra','差值 H−A','配對 n','H 勝／平／負','兩輪方向相反'],tr))
    parts.append('<p class="muted">問題深度只比較兩邊均有可評問題的配對案例；停止為 NA，另看下方有效下一步。小樣本不進行普遍勝出的推論。</p></section>')
    parts.append('<section><h2>完成、覆蓋與風險</h2>')
    tr=[]
    for arm in ARMS:
        c=data['counts'][arm];complete=data['completion'][arm]
        tr.append([NAMES[arm],esc(dict(complete['generation'])),esc(dict(complete['questions'])),str(c['delivered_candidates']),esc(dict(complete['actions'])),esc(c['question_validator_changed_cases'] or '無')])
    parts.append(table(['方法','假說處理狀態','問題處理狀態','交付假說數','問／等／停','驗證器改寫案例'],tr))
    tr=[]
    for key,label in [('supported_principal_hit','主要路徑有據命中'),('negative_task_success','負例正確處理'),('valid_next_step','有效下一步'),('unsupported_target_attribution','無根據目標歸因'),('unsupported_presupposition','問題無根據預設'),('false_exclusion','錯誤排除')]:
        cells=[label]
        for arm in ARMS:
            b=data['counts'][arm]['booleans'][key];cc=b['counts']
            cells.append(f'兩輪均是 {cc.get("both_true",0)}；均否 {cc.get("both_false",0)}；分歧 {cc.get("disputed",0)}；NA {cc.get("unknown_or_na",0)}（n={b["n"]}）')
        tr.append(cells)
    parts.append(table(['判定','Hypogen','Astra'],tr))
    tr=[]
    for arm in ARMS:
        c=data['counts'][arm]
        tr.append([NAMES[arm],esc(c['set_round_totals']['useful_distinct_mechanisms']),esc(c['set_round_totals']['supported_distinct_mechanisms']),esc(c['hypothesis_flagged_cases_by_round']),esc(c['question_flagged_cases_by_round'])])
    parts.append(table(['方法','有用不同機制總數 [輪1,輪2]','有據不同機制總數 [輪1,輪2]','假說重大旗標案例 [輪1,輪2]','問題重大旗標案例 [輪1,輪2]'],tr))
    parts.append('<p class="muted">重大旗標是評審提出的待覆核事項；兩輪都有旗標也不自動代表對同一錯誤達成共識。原始錯句與理由保留於逐案內容。不同機制總數最高 24，不能當成 24 個獨立樣本。</p></section>')
    parts.append('<section><h2>逐案摘要</h2>')
    tr=[]
    for case in data['cases']:
        h,a=(case['arms'][arm] for arm in ARMS)
        tr.append([f'<a href="#{case["case_id"]}">{case["case_id"]} · {esc(case["issuer"])}</a>', '正例' if case['positive'] else '歸因陷阱',fmt(h['hypothesis_total']),fmt(a['hypothesis_total']),fmt(h['question_total']),fmt(a['question_total']),esc(h['question_action'])+' / '+esc(a['question_action'])])
    parts.append(table(['案例','類型','H 假說 /12','A 假說 /12','H 問題 /8','A 問題 /8','H/A 行動'],tr)+'</section>')
    for item in data['cases']:
        cid=item['case_id'];case=cases[cid]
        parts.append(f'<section id="{cid}"><span class="badge">{cid}</span><span class="badge">{"正例" if item["positive"] else "歸因陷阱"}</span><h2>{esc(case["issuer"])}</h2><p>{esc(case["research_question"])}</p>')
        parts.append('<details><summary>本案提供的證據與時間邊界</summary><p>as_of '+esc(case['context']['as_of'])+'；研究期限 '+esc(case['context']['horizon'])+'</p>')
        for e in case['context']['evidence']:
            parts.append(f'<h4>{esc(e["id"])}</h4><p class="quote">{esc(e["quote"])}</p><p class="muted">{esc(e["text_format"])} · <a href="{escape(e["source"],quote=True)}">原始來源</a></p>')
        parts.append('</details><div class="grid">')
        for arm in ARMS:
            g=read(root/'results/generation'/f'{cid}-{arm}.json');q=read(root/'results/questions'/f'{cid}-{arm}.json')
            parts.append(f'<div class="arm"><h3>{NAMES[arm]}</h3>')
            for n,card in enumerate(g.get('selected',[]),1):
                parts.append(f'<div class="hyp"><h4>H{n} · {esc(card.get("title") or card.get("target") or "假說")}</h4>'+text_fields(card,[('target','目標'),('stance','方向'),('mechanism','機制'),('condition','必要條件／觀測'),('prediction','預測'),('invalidation','反證'),('financial_effect','財務傳導'),('baseline','比較基準'),('public_check','查證途徑')])+f'<p class="muted">證據：{esc(", ".join(card.get("evidence_ids",[])))}</p></div>')
            if not g.get('selected'): parts.append('<p>未交付候選；評分為 NA，缺件及停止另判。</p>')
            gaps=[row['text'] for row in g.get('shortlist',{}).get('gaps',[])]
            if gaps:
                parts.append('<details><summary>原始缺件說明</summary>'+''.join('<p>'+esc(v)+'</p>' for v in gaps)+'</details>')
            pub=q.get('published') or {}
            if q.get('status')!='completed':
                parts.append('<div class="error"><strong>問題未通過解析／驗證</strong><p>'+esc(q.get('error','未知失敗'))+'</p></div><details><summary>未交付的原始回答（不補寫、不重抽）</summary><pre>'+esc(json.dumps(q.get('raw_response'),ensure_ascii=False,indent=2))+'</pre></details>')
            parts.append('<h4>下一步：'+esc(pub.get('action','missing'))+'</h4>'+text_fields(pub,[('parent_question','父問題'),('question','實際問題'),('rationale','為何先問')]))
            if pub.get('check'): parts.append(text_fields(pub['check'],[('source','資料來源'),('metric','查什麼'),('period','期間')]))
            for ex in pub.get('expectations',[]):parts.append('<div class="quote">'+text_fields(ex,[('explanation','競爭解釋'),('expected','預期觀察'),('update','如何更新')])+'</div>')
            if q.get('changed_by_validator'):parts.append('<details><summary>驗證器改寫前原稿</summary><pre>'+esc(json.dumps(q.get('raw'),ensure_ascii=False,indent=2))+'</pre></details>')
            parts.append('<details><summary>兩輪評分及具體理由</summary>')
            for rev in [r for r in reviews if r['case_id']==cid and r['arm']==arm]:
                parts.append(f'<h4>輪 {rev["round"]}</h4>')
                for h in rev['hypotheses']:
                    parts.append('<p><strong>'+esc(h['candidate_id'])+'</strong> '+esc(h['scores'])+'</p>'+text_fields(h['reasons'],[(a,LABELS[a]) for a in HAXES]))
                    parts.append('<p class="muted">有用待驗證：'+esc(h['useful_testable_hypothesis'])+'；已有據機制：'+esc(h['supported_mechanism'])+'；關鍵前提：'+esc(h['key_assumption_status'])+'</p>')
                parts.append('<p><strong>整組：</strong>'+esc(rev['set_review']['reason'])+'</p><p><strong>問題：</strong>'+esc(rev['question_review']['scores'])+' · '+esc(rev['question_review']['action_verdict'])+'</p>')
                parts.append(text_fields(rev['question_review'],[(a+'_reason',LABELS[a]) for a in QAXES]+[('score_na_reason','NA 原因')]))
            parts.append('</details></div>')
        parts.append('</div><h3>匿名評審的對照判斷</h3>')
        for r in (1,2):parts.append(f'<p><strong>輪 {r}：</strong>'+esc(next(v['comparison_note'] for v in reviews if v['case_id']==cid and v['round']==r))+'</p>')
        for flag in [f for f in data['major_error_flags'] if f['case_id']==cid]:
            parts.append('<div class="error"><strong>'+esc(NAMES[flag['arm']])+' · 輪 '+str(flag['round'])+' · '+esc(flag['category'])+'</strong><p>原句：'+esc(flag['quoted_claim'])+'</p><p>'+esc(flag['reason'])+'</p><p class="muted">'+esc(', '.join(flag['evidence_ids']))+'</p></div>')
        parts.append('</section>')
    parts.append('<section><h2>方法與重播</h2><p>基線程式 commit：247584b64b300dd7c7a5e2d45f46d746bfcb9355。Hypogen 使用正式 V12 生成與驗證，直接 Astra 使用既有 E6 簡短提示和 schema；兩邊共用確定性的展示／引用定位層。第一條交付候選用來產生下一問，故測量包含上游選題效果。</p><p>CLI 最小測試在初始化失敗，因此模型執行改用明確指定 Astra 的全新隔離代理工作階段。隔離由任務指令約束；不是執行器層級封鎖。問題轉接是明示 benchmark adapter，並非宣稱產品 UI 已原生接好。</p><p>封存 protocol、rubric、generation request 在任何新答案前完成。兩輪評審對換 A/B 排序，原始分歧不被主代理覆寫。評審風格仍可能透露方法，兩輪同模型也可能有相關偏差。</p><pre>python -m benchmarks.quality_depth_paired ingest-generation\npython -m benchmarks.quality_depth_paired prepare-questions\npython -m benchmarks.quality_depth_resume\npython -m benchmarks.quality_depth_paired export-review\npython -m benchmarks.quality_depth_review prepare\npython -m benchmarks.quality_depth_review ingest\npython -m benchmarks.quality_depth_report</pre><p>重播包含完整 request／answer／dispatch／accepted、原始產物、匿名評分、封存檔及本輪腳本。上述命令驗證既有回答，不呼叫模型；新模型重跑需另建實驗目錄，不能覆寫既有回答。</p></section><footer>研究品質比較先導 · 2026-12-01 · 案例等權、失敗保留、缺值不補零。產物內公司事件是封存測試材料，不是當前公司狀況更新。</footer></main></body></html>')
    return ''.join(parts)


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('output/quality-depth-paired'));a=p.parse_args()
    data=aggregate(a.out)
    (a.out/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    (a.out/'Hypogen_vs_Astra_20261201.html').write_text(render(a.out,data))
    print(json.dumps({'summary':str(a.out/'summary.json'),'report':str(a.out/'Hypogen_vs_Astra_20261201.html'),
                      'hypothesis':data['metrics']['hypothesis_total'],'question':data['metrics']['question_total'],
                      'counts':data['counts']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
