"""Isolated structured inference, no tools. Only final structured text and resource metadata are retained."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def infer(model,prompt,schema,effort='low',timeout=240):
    start=time.monotonic()
    env=os.environ.copy()
    with tempfile.TemporaryDirectory(prefix='hypogen-') as d:
        root=Path(d)
        home=Path(os.getenv('CODEX_HOME',Path.home()/'.codex'))
        if (home/'auth.json').is_file():
            # Reuse the local subscription without copying its credentials into artifacts.
            cli=root/'home'
            cli.mkdir(mode=0o700)
            (cli/'auth.json').symlink_to((home/'auth.json').resolve())
            env['CODEX_HOME']=str(cli)
        (root/'schema.json').write_text(json.dumps(schema))
        argv=['codex','-a','never','exec','--ephemeral','--ignore-user-config','--skip-git-repo-check',
              '-s','read-only','--disable','multi_agent','--disable','shell_tool',
              '-c','project_doc_max_bytes=0','-c','web_search="disabled"',
              '-c',f'model_reasoning_effort="{effort}"','--output-schema','schema.json',
              '--output-last-message','answer.json','--json']
        if model!='default':
            argv+=['-m',model]
        try:
            proc=subprocess.run([*argv,'-'],cwd=root,env=env,input=prompt,text=True,capture_output=True,timeout=timeout)
        except subprocess.TimeoutExpired:
            return {'error':'timeout','seconds':round(time.monotonic()-start,3)}
        result={'seconds':round(time.monotonic()-start,3),'exit':proc.returncode}
        events=[]
        for line in proc.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        result['usage']=next((e['usage'] for e in events if e.get('type')=='turn.completed'),{})
        if any(e.get('item',{}).get('type') not in (None,'agent_message','reasoning') for e in events):
            result['error']='unexpected_tool_event'
        elif proc.returncode:
            text=(proc.stderr+proc.stdout).lower()
            result['error']=next((x for x in ('rate limit','usage limit','quota','unauthorized','unsupported','stream disconnected','read-only file system','timeout') if x in text),'cli_error')
        else:
            try:
                result['answer']=json.loads((root/'answer.json').read_text())
            except (ValueError,OSError):
                result['error']='invalid_json'
        return result
