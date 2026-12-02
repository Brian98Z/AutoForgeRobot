"""Explicit live experiment: one baseline and one refinement call per fresh artifact task."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'autoforge'))
from artifact_author import author
from artifact_generate import generate
from application_checkpoint import canonical,digest,_atomic
import application_builder as builder
import omp_astra


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--image',required=True);a=p.parse_args();a.output.mkdir()
    tasks={
      'totals':({'goal':'Read a JSON list of [name, signed integer] entries. Sum by name. Emit UTF-8 lines name:sum sorted by name (Unicode code point order). End each line with LF; empty list emits zero bytes.', 'examples':[{'input':[['x',2]],'output':'x:2\n'}]},
                [([['葡',4],['a',-7],['葡',-9]],'a:-7\n葡:-5\n'.encode()),([],b'')]),
      'raster':({'goal':'Read JSON array of integers in 0..255. Emit raw binary differences modulo 256: first byte equals first value; later bytes are (current minus previous) modulo 256. Empty array emits zero bytes.', 'examples':[{'input':[3,5],'output_hex':'0302'}]},
                [([250,0,255,7],bytes([250,6,255,8])),([0,0,128],bytes([0,0,128]))])}
    builder.preflight('docker',a.image)
    schedule={name:{'public':pub,'hidden':[{'input':i,'expected_hex':v.hex()} for i,v in hidden]} for name,(pub,hidden) in tasks.items()}
    _atomic(a.output/'registration.json',canonical({'tasks':schedule,'image':a.image,'model':omp_astra.MODEL,'calls_per_version_per_task':1,'rule':'success iff all hidden bytes match; promotion requires more passed tasks with no lost task; ties do not promote','author_sha256':digest((ROOT/'autoforge/artifact_author.py').read_bytes()),'scorer_sha256':digest(Path(__file__).read_bytes())}))
    rows=[]
    # Freeze both generator sources for every pair before either sees any private score.
    for name,(public,_) in tasks.items():
        previous=None
        for version in ['parent','successor']:
            dest=a.output/(name+'-'+version);dest.mkdir(); row={'task':name,'version':version,'calls':0};rows.append(row)
            if version=='successor' and previous is None:
                row['error']='no baseline to refine';continue
            try:
                row['calls']=1;src,meta=author(public,previous);(dest/'generator.py').write_bytes(src.encode());row.update(model=meta,sha256=digest(src.encode()))
                previous=src
            except Exception as exc:row['error']=str(exc)
    for row in rows:
        dest=a.output/(row['task']+'-'+row['version']);row['cases']=[]
        for idx,(inp,expected) in enumerate(tasks[row['task']][1]):
            ip=dest/f'{idx}.json';ip.write_bytes(canonical(inp))
            try:
                generation=generate(dest/'generator.py',ip,dest/f'{idx}.bin',a.image,10,digest(expected));row['cases'].append({'pass':True,'report':generation})
            except Exception as exc:row['cases'].append({'pass':False,'reason':str(exc)})
        row['passed']=all(c['pass'] for c in row['cases'])
    scores={v:sum(r['passed'] for r in rows if r['version']==v) for v in ['parent','successor']}
    lost=any(rows[i]['passed'] and not rows[i+1]['passed'] for i in range(0,len(rows),2));positive=scores['successor']>scores['parent'] and not lost
    complete=all('model' in r for r in rows);report={'status':'COMPLETE' if complete else 'INCOMPLETE','scores':scores,'eligible_for_promotion':positive and complete,'rows':rows};_atomic(a.output/'report.json',canonical(report));print(json.dumps({k:v for k,v in report.items() if k!='rows'}));return 0 if complete else 2


if __name__=='__main__':sys.exit(main())
