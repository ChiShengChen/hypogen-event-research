"""Execute a locked run or verify its public receipts without making any model calls."""
import argparse
import concurrent.futures as cf
import json
import subprocess
import time
from pathlib import Path
from design import ARMS, SHARE, bank, schedule, prompt, schema, decode, dump, sha
from infer import infer

HERE=Path(__file__).resolve().parent
MODELS={'astra':'gpt-6.2-astra','terra':'gpt-6.1-terra'}


def lock():
    return dict(files={f:sha((HERE/f).read_bytes()) for f in ['design.py','infer.py','runner.py','PLAN.md']},
                instances=sha(bank()),schedule=sha(schedule()),schema=schema(),
                models=MODELS,effort='low',max_attempts=3)


def check():
    if lock()!=json.loads((HERE/'lock.json').read_text()):
        raise RuntimeError('Design changed. Do not mix results.')


def request(batch,arm,r,packets,answers):
    prev=answers[batch,arm,r-1] if r else None
    target=answers[batch,'A6',r-1] if r and arm in ('A6','R') else None
    return prompt(batch,arm,r,packets[batch],prev,target)


def add(answers,b,a,r,resp):
    decoded=decode(resp)
    for key in (SHARE if a=='A4' and r==0 else [a]):
        answers[b,key,r]=decoded


def live(model,folder,workers):
    check()
    version=subprocess.check_output(['codex','--version'],text=True).strip()
    packets=bank()
    answers={}
    folder.mkdir(parents=True,exist_ok=True)
    for r,stage in enumerate(schedule()):
        def do(job):
            b,a=job
            payload=request(b,a,r,packets,answers)
            path=folder/f'{r}-{b:02}-{a}.json'
            rec=dict(batch=b,arm=a,stage=r,model=MODELS[model],cli=version,
                     effort='low',prompt_sha256=sha(payload.encode()),attempts=[])
            if path.exists():
                saved=json.loads(path.read_text())
                if {**saved,'attempts':[]}!=rec:
                    raise ValueError('cache mismatch')
                rec=saved
            trials=rec['attempts']
            while len(trials)<3 and not (trials and 'answer' in trials[-1]):
                if trials:
                    time.sleep(4*len(trials))
                result=infer(rec['model'],payload,schema())
                if 'answer' in result:
                    decode(result['answer'])  # invalid predictions never trigger resampling
                trials.append(result)
                tmp=path.with_suffix('.tmp')
                tmp.write_text(dump(rec)+'\n')
                tmp.replace(path)
                print(path,result.get('error','ok'),result['seconds'],flush=True)
            if 'answer' not in trials[-1]:
                raise RuntimeError(f'Incomplete request {path}')
            return rec

        # The first request is a real scheduled job. Stop on persistent service failure.
        records=[do(stage[0])]
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            for i in range(1,len(stage),workers*2):
                records.extend(pool.map(do,stage[i:i+workers*2]))
        for rec in records:
            add(answers,rec['batch'],rec['arm'],r,rec['attempts'][-1]['answer'])
        (folder/f'stage{r}.jsonl').write_text(''.join(dump(obj)+'\n' for obj in records))
    return answers


def replay(model,folder=None,export=None):
    check()
    packets=bank()
    answers={}
    records=[]
    folder=folder or HERE/'results'/model
    if export:
        export.mkdir(parents=True,exist_ok=True)
    for r,stage in enumerate(schedule()):
        lines=(folder/f'stage{r}.jsonl').read_text().splitlines()
        for (b,a),line in zip(stage,lines,strict=True):
            rec=json.loads(line)
            msg=request(b,a,r,packets,answers)
            if (rec['batch'],rec['arm'],rec['stage'],rec['model'],rec['effort'],rec['prompt_sha256'])!=(
                    b,a,r,MODELS[model],'low',sha(msg.encode())):
                raise ValueError('invalid request identity or prompt digest')
            trials=rec['attempts']
            if not 1<=len(trials)<=3 or any('error' not in x for x in trials[:-1]) or trials[-1]['exit']!=0:
                raise ValueError('invalid retry history')
            add(answers,b,a,r,trials[-1]['answer'])
            records.append(rec)
            if export:
                (export/f'{r}-{b:02}-{a}.txt').write_text(msg)
    if len(answers)!=12*len(ARMS)*3:
        raise ValueError('incomplete')
    return answers,records


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('model',choices=MODELS)
    cli.add_argument('--live',action='store_true',help='uses local Codex credentials and inference quota')
    cli.add_argument('--folder',type=Path)
    cli.add_argument('--export',type=Path)
    cli.add_argument('--workers',type=int,default=2)
    opts=cli.parse_args()
    if opts.live:
        if not opts.folder:
            cli.error('choose a new --folder outside published results')
        live(opts.model,opts.folder,opts.workers)
    answers,records=replay(opts.model,opts.folder,opts.export)
    print(len(records),'requests verified,',len(answers)*4,'logical proposals')
