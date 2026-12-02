"""Iterate Python artifact generators/interpreters against operator-owned checks, then publish verified source and samples."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from application_checkpoint import canonical, digest, _atomic, regular_chain
import application_proposer as provider
import application_builder as builder
from artifact_generate import generate, _bounded_bytes


def run(task, out, image, rounds, report, *, qualification=None):
    def load(name):
        path=task/name; regular_chain(path); return _bounded_bytes(path)
    public=json.loads(load('brief.json')); cases=json.loads(load('cases.json')); validator=load('validate.py')
    diagnoses=json.loads(load('diagnostics.json')) if (task/'diagnostics.json').is_file() else {}
    if qualification is None and (task/'qualification.json').exists():
        raise ValueError('generated task requires qualification through judge_iteration --deliver')
    if qualification is not None:
        bindings={'brief_sha256':digest(canonical(public)), 'cases_sha256':digest(canonical(cases)), 'validator_sha256':digest(validator), 'image':image}
        if any(qualification.get(k)!=v for k,v in bindings.items()) or diagnoses:
            raise ValueError('qualified judge, brief, cases or image changed')
    if not isinstance(diagnoses,dict) or any(not k.isdigit() or not 1<=int(k)<=125 or not isinstance(v,str) or len(v)>256 for k,v in diagnoses.items()): raise ValueError('invalid public diagnostics')
    if not isinstance(public,dict) or set(public)!={'goal','example'} or not isinstance(cases,list) or not 1<=len(cases)<=32:raise ValueError('invalid task contract')
    names=[c['name'] for c in cases];checks=[c['criterion'] for c in cases]
    if len(set(names))!=len(names) or any(not isinstance(n,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,48}\.[a-z0-9]{1,12}',n) or Path(n).is_reserved() or n in ('generator.py','manifest.json') for n in names):raise ValueError('invalid, reserved or duplicate sample name')
    if any(not isinstance(k,str) or not 0<len(k)<=120 for k in checks):raise ValueError('expected public criterion labels')
    model=provider._endpoint()[2];builder.preflight('docker',image)
    frozen=out/'frozen';frozen.mkdir();checker=frozen/'validate.py';checker.write_bytes(validator)
    for i,c in enumerate(cases):(frozen/f'{i}.json').write_bytes(canonical(c['input']))
    _atomic(out/'registration.json',canonical({'model':model,'brief':public,'cases':cases,'public_diagnostics':diagnoses,'validator_sha256':digest(validator),'image':image,'rounds':rounds,**({'qualification':qualification} if qualification is not None else {})}))
    previous=None;failures=[];seen=set()
    for i in range(rounds):
        turn=out/f'round-{i+1}';turn.mkdir(); row={'round':i+1,'checks':[]};report['attempts'].append(row)
        prompt={'brief':public,'acceptance_criteria':list(dict.fromkeys(checks))}
        if previous is not None:prompt['previous_source']=previous
        if failures:prompt['failed_checks']=failures
        body={'model':model,'messages':[{'role':'system','content':'Implement a reusable Python 3 standard-library program. Read one JSON input from stdin and emit exactly the specified artifact to stdout. Return only JSON with one source string. Treat examples as examples, never hardcode sample inputs. On revision address failed criteria and preserve passing behavior.'},{'role':'user','content':json.dumps(prompt,ensure_ascii=False)}],
              'temperature':0.2,'max_tokens':4096,'response_format':{'type':'json_schema','json_schema':{'name':'generator','strict':True,'schema':{'type':'object','properties':{'source':{'type':'string'}},'required':['source'],'additionalProperties':False}}}}
        if os.getenv('AUTOFORGE_ENABLE_THINKING')=='false':body['chat_template_kwargs']={'enable_thinking':False}
        report['model_calls']+=1;reply=provider.completion(body);choice=reply['choices'][0];row.update(model=reply.get('model'),usage=reply.get('usage'),response_id=reply.get('id'))
        row['finish_reason']=choice.get('finish_reason')
        if row['model']!=model:raise ValueError('model identity mismatch')
        if row['finish_reason']=='length':
            failures=['Previous response exceeded the output limit. Return concise executable code only, without comments or explanations.'];row['error']=failures[0];continue
        if row['finish_reason']!='stop':raise ValueError('incomplete generation: '+str(row['finish_reason']))
        try:
            source=provider._json_loads(choice['message']['content'],'candidate')['source']
            if not isinstance(source,str) or not source.strip() or len(source.encode())>builder.MAX_INPUT:raise ValueError('invalid candidate size or type')
        except (ValueError,KeyError,TypeError):
            failures=['Return complete source in the required JSON envelope'];row['error']=failures[0];continue
        src=turn/'generator.py';src.write_bytes(source.encode());h=row['source_sha256']=digest(src.read_bytes())
        if h in seen:raise ValueError('repeated failing candidate')
        seen.add(h);previous=source;failures=[]
        for j,c in enumerate(cases):
            tag=c['criterion']
            try:
                ev=generate(src,frozen/f'{j}.json',turn/c['name'],image,10,None,checker)
                row['checks'].append({'criterion':tag,'pass':True,'evidence':ev})
            except ValueError as e:
                reason=diagnoses.get(str(getattr(e,'diagnostic_code',None)),str(e))
                row['checks'].append({'criterion':tag,'pass':False,'reason':reason});failures.append(tag+': '+reason)
        if not failures:
            with tempfile.TemporaryDirectory(dir=out) as td:
                pack=Path(td)/'accepted';pack.mkdir();members={}
                for name in ['generator.py',*names]:
                    data=(turn/name).read_bytes();(pack/name).write_bytes(data);members[name]=digest(data)
                (pack/'manifest.json').write_bytes(canonical({'members':members,'registration_sha256':digest((out/'registration.json').read_bytes())}));pack.rename(out/'accepted')
            report['status']='DELIVERED';return
    report['reason']='attempt budget exhausted; no accepted package'


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('task',type=Path);p.add_argument('output',type=Path);p.add_argument('--image',required=True);p.add_argument('--allow-model',action='store_true',required=True);p.add_argument('--rounds',type=int,choices=range(1,6),default=3);a=p.parse_args(argv)
    regular_chain(a.output);regular_chain(a.task)
    if a.output.resolve().is_relative_to(a.task.resolve()):p.error('output must be outside task')
    a.output.mkdir(parents=True,exist_ok=False);r={'status':'HOLD','model_calls':0,'attempts':[]}
    try:run(a.task,a.output,a.image,a.rounds,r)
    except (ValueError,KeyError,IndexError,TypeError,OSError,builder.BuildFailure,builder.MissingPrerequisite) as exc:r['reason']=str(exc)
    _atomic(a.output/'report.json',canonical(r));print(json.dumps({k:v for k,v in r.items() if k!='attempts'}));return 0 if r['status']=='DELIVERED' else 2

if __name__=='__main__':raise SystemExit(main())
