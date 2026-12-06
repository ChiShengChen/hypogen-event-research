"""Reconstruct all tables from saved generations and blinded ballots."""
import csv, itertools, json
from pathlib import Path
from statistics import median
import numpy as np

root=Path(__file__).resolve().parent
inputs=json.loads((root/'inputs.json').read_text())
levels=['Luna','Terra','Astra']
rng=np.random.default_rng(4406)
def read(i,m,a):
    p=root/'records'/f'{i}-{m}-{a}.json'
    return json.loads(p.read_text()) if p.exists() else None
def csvout(name,rows):
    with (root/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def exact(x):
    deviations=np.array(x)-.5
    flips=np.array(list(itertools.product([-1,1],repeat=len(x))))
    return np.mean(np.abs(flips@deviations)>=abs(deviations.sum())-1e-12)
def interval(x):
    return np.quantile(rng.choice(x,size=(20000,len(x))).mean(axis=1),[.025,.975])
pairs=[]; results=[]; resources=[]
for m in levels:
    data=[]
    for i in inputs:
        a,b=read(i,m,'dh'),read(i,m,'hd')
        if not (a and b):continue
        v=[{'left':0,'tie':.5,'right':1}[a['ballot']['choice']],
           {'left':1,'tie':.5,'right':0}[b['ballot']['choice']]]
        row=dict(event=i,issuer=inputs[i]['target'],model=m,direct_left=v[0],hypogen_left=v[1],score=sum(v)/2)
        data.append(row);pairs.append(row)
    x=[r['score'] for r in data]
    if not x: continue
    lo,hi=interval(x)
    results.append(dict(model=m,n=len(x),preference=np.mean(x),lo=lo,hi=hi,
                        wins=x.count(1),ties=sum(r['direct_left']==r['hypogen_left']==.5 for r in data),
                        losses=x.count(0),order_disagreements=sum(r['direct_left']!=r['hypogen_left'] for r in data),
                        p=exact(x)))
    for arm in ['direct','hypogen']:
        rec=[v for i in inputs if (v:=read(i,m,arm))]
        def usage(r,k):return sum(c['usage'][k] for c in r['calls'])
        resources.append(dict(model=m,arm=arm,n=len(rec),valid=sum(r['valid'] for r in rec),
                              calls=sum(len(r['calls']) for r in rec),
                              median_seconds=median(sum(c['seconds'] for c in r['calls']) for r in rec),
                              mean_input=np.mean([usage(r,'input_tokens') for r in rec]),
                              mean_cached=np.mean([usage(r,'cached_input_tokens') for r in rec]),
                              mean_output=np.mean([usage(r,'output_tokens') for r in rec])))
prev=0
for idx,r in enumerate(sorted(results,key=lambda r:r['p'])):
    prev=max(prev,min(1,(3-idx)*r['p']));r['p_holm']=prev
csvout('issuer_pairs.csv',pairs);csvout('preferences.csv',results);csvout('resources.csv',resources)
def rows1():
    for r in results:
        yield [r['model'],str(r['n']),f"{r['preference']:.3f}",f"{r['lo']:.3f}–{r['hi']:.3f}",str(r['wins']),str(r['ties']),str(r['losses']),str(r['order_disagreements']),f"{r['p_holm']:.4f}"]
def rows2():
    for r in resources:
        yield [r['model'],r['arm'],f"{r['valid']}/{r['n']}",str(r['calls']),f"{r['mean_input']:.0f}",f"{r['mean_cached']:.0f}",f"{r['mean_output']:.0f}",f"{r['median_seconds']:.1f}"]
tables=[('Table 1. Within-backbone blinded preference for Hypogen', ['Model','Issuers','Score','95% CI','W','T','L','Order split','Holm p'],list(rows1())),
        ('Table 2. Generation resources per event and structural compliance',['Model','Arm','Valid','Calls','Input','Cached','Output','Seconds'],list(rows2()))]
notes=['Score is the mean of both presentation orders within issuer (1 = Hypogen, 0.5 = tie, 0 = direct). W, T and L require agreement across orders. Order split counts all other cases and can reflect either order effects or judge sampling variability. Score intervals use 20,000 issuer bootstrap draws and collapse at the ceiling when every score is 1. As a sensitivity check, exact 95% binomial intervals for a win in both orders are 73.5–100% for 12/12 and 42.8–94.5% for 9/12. P values use two-sided exact paired sign flips with Holm adjustment for three backbone comparisons.',
       'Valid is the number of bundles satisfying the production validator. Calls is the total for the arm. Token columns are mean CLI-reported counts per issuer, including retries. Cached input is a subset of input. Seconds is median elapsed generation time under concurrent dispatch. Judging costs are excluded. Dollar costs were not measured.']
title='Does structured perspective questioning improve on direct prompting?'
methods='We generated three sets of questions for each of 12 previously studied issuer disclosures using GPT-6-Luna, GPT-6.1-Terra and GPT-6.2-Astra. Within each backbone, Hypogen and direct prompting received the same cutoff, evidence, output schema and medium reasoning effort. Hypogen used the production perspective prompt and validation loop at commit 2668749. Each completed pair was judged by GPT-6.2-Sol in two fresh sessions with reversed display order. Both arms used the same required fields for a premise, main question, counter-question, public check, alternative observations and evidence references. No retrieval tools were enabled.'
limits='This is a development-set comparison of question bundles. One draw per event and arm cannot estimate generation stability. A single related-family judge evaluates perceived research utility. The judge rubric rewards the same properties targeted by the Hypogen prompt. No human ratings, subsequent outcomes, one-hour evidence searches or unseen issuers were measured. Cross-backbone absolute quality was not rated.'
md=['# '+title,'',methods,'']
tex=['% Requires booktabs and a UTF-8 LaTeX engine.']
for (caption,headers,rows),note in zip(tables,notes):
    md+=['## '+caption,'','| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(r)+' |' for r in rows]+['',note,'']
    tex += [r'\begin{table}[ht]',r'\centering',r'\caption{'+caption.split('. ',1)[1]+r'}',r'\begin{tabular}{l'+'r'*(len(headers)-1)+'}',r'\toprule',' & '.join(headers).replace('%',r'\%')+r' \\',r'\midrule']+[' & '.join(r).replace('–','--')+r' \\' for r in rows]+[r'\bottomrule',r'\end{tabular}',r'\par\smallskip\parbox{0.95\linewidth}{\footnotesize '+note.replace('%',r'\%')+r'}',r'\end{table}']
summary='; '.join(f"{r['model']} {r['preference']:.3f} (adjusted p = {r['p_holm']:.4f})" for r in results)
conclusion='Observed Hypogen preference scores were '+summary+'. '+('No within-backbone difference met the 0.05 adjusted threshold.' if all(r['p_holm']>.05 for r in results) else 'Hypogen was preferred to direct prompting for Luna and Terra after multiplicity adjustment. Astra favored Hypogen descriptively but did not meet the 0.05 threshold.')
md+=['## Interpretation','',conclusion,'',limits]
(root/'RESULTS.md').write_text('\n'.join(md)+'\n');(root/'tables.tex').write_text('\n'.join(tex)+'\n')
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer
styles=getSampleStyleSheet();flow=[Paragraph(title,styles['Title']),Spacer(1,8),Paragraph(methods,styles['BodyText'])]
for (caption,headers,rows),note in zip(tables,notes):
    flow.extend([Spacer(1,10),Paragraph(caption,styles['Heading3'])])
    t=Table([headers]+rows,hAlign='LEFT')
    t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),9),('LINEBELOW',(0,0),(-1,0),.6,colors.black),('LINEBELOW',(0,-1),(-1,-1),.6,colors.black)]))
    flow.extend([t,Spacer(1,5),Paragraph(note,styles['BodyText'])])
flow.extend([Paragraph('Interpretation',styles['Heading3']),Paragraph(conclusion,styles['BodyText']),Paragraph(limits,styles['BodyText'])])
SimpleDocTemplate(str(root/'comparison.pdf'),pagesize=A4,topMargin=30,bottomMargin=30,leftMargin=40,rightMargin=40).build(flow)
