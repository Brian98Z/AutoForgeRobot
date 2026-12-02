"""Author a generator from public examples; accept only against a frozen private suite."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import application_builder as builder
from application_checkpoint import canonical, digest, _atomic
from artifact_generate import generate, _bounded_bytes
import omp_astra


def author(public, previous=None):
    if set(public) != {'goal','examples'} or not isinstance(public['goal'],str) or not isinstance(public['examples'],list):
        raise ValueError('public task must contain a goal string and examples list')
    prompt = {'task': public}
    if previous is not None:
        prompt['review_this_previous_generator'] = previous
    response = omp_astra.completion([{'role':'system','content':'Write one reusable Python standard-library generator. Read JSON from stdin and emit ONLY the requested artifact bytes to stdout. Handle unseen inputs according to the goal, do not hardcode examples. Return only a JSON object with one string field source containing the complete Python code. If given previous code, improve it against the same public specification.'},
                                     {'role':'user','content':json.dumps(prompt,ensure_ascii=False)}])
    src = json.loads(response['choices'][0]['message']['content'])['source']
    if not isinstance(src,str) or not src.strip() or len(src.encode()) > builder.MAX_INPUT:
        raise ValueError('invalid source from model')
    return src, {k:response.get(k) for k in ('provider','model','id','usage')}


def freeze_suite(suite, directory):
    cases = json.loads(_bounded_bytes(suite))
    if not isinstance(cases,list) or not 1 <= len(cases) <= 32:
        raise ValueError('expected 1..32 private cases')
    directory.mkdir(); records = []
    for i, case in enumerate(cases):
        root = directory/str(i); root.mkdir(); inp = root/'input.json'; checker = root/'validator.py'
        inp.write_bytes(canonical(case['input'])); checker.write_bytes(_bounded_bytes(suite.parent/case['validator']))
        records.append({'input_sha256':digest(inp.read_bytes()),'validator_sha256':digest(checker.read_bytes())})
    return records


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('public',type=Path); p.add_argument('suite',type=Path); p.add_argument('output',type=Path); p.add_argument('--image',required=True); a=p.parse_args()
    a.output.mkdir(); report={'status':'HOLD','cases':[]}
    try:
        public=json.loads(_bounded_bytes(a.public)); builder.preflight('docker',a.image)
        frozen=a.output/'frozen'; cases=freeze_suite(a.suite,frozen)
        _atomic(a.output/'registration.json',canonical({'model':omp_astra.MODEL,'image':a.image,'public':public,'cases':cases}))
        source,report['model']=author(public); candidate=a.output/'candidate.py'; candidate.write_bytes(source.encode())
        report['source_sha256']=digest(source.encode())
        for i in range(len(cases)):
            root=frozen/str(i)
            report['cases'].append(generate(candidate,root/'input.json',a.output/f'case-{i}.bin',a.image,10,None,root/'validator.py'))
        (a.output/'accepted.py').write_bytes(source.encode()); report['status']='PASS'
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,builder.BuildFailure,builder.MissingPrerequisite) as exc:
        report['reason']=str(exc)
    finally:
        _atomic(a.output/'report.json',canonical(report))
    print(json.dumps({'status':report['status'],'report':str(a.output/'report.json'),'reason':report.get('reason')})); return 0 if report['status']=='PASS' else 2


if __name__=='__main__': sys.exit(main())
