"""Run both semantic judge trials and independently verify delivered samples. Requires the configured provider and pinned Docker image."""
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'autoforge'))
import judge_iteration as j


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('controls',type=Path);parser.add_argument('output',type=Path);parser.add_argument('--image',required=True)
    parser.add_argument('--local-repairs',type=int,choices=range(1,17),default=8);parser.add_argument('--only',choices=['logo','wedge'])
    args=parser.parse_args();success=True
    for name,ext in [('logo','svg'),('wedge','obj')]:
        if args.only and args.only!=name:continue
        f=ROOT/'fixtures/creative'/name;out=args.output/name
        rc=j.main([str(f/'brief.json'),str(out),'--controls',str(args.controls/(name+'.json')),'--diagnostic-index',str(args.controls/(name+'-index.json')),'--artifact-format',ext,'--local-repairs',str(args.local_repairs),'--image',args.image,'--allow-model','--deliver'])
        r=j.load(out/'report.json');print('RESULT',name,r['status'],r.get('reason'),r.get('holdout',{}).get('counts'),flush=True)
        if rc or r['status']!='DELIVERED':success=False;continue
        registration=j.load(out/'delivery/registration.json');accepted=out/'delivery/accepted';manifest=j.load(accepted/'manifest.json')
        receipt=j.load(out/'qualified-task/qualification.json');assert registration['qualification']==receipt and registration['image']==args.image
        assert receipt['validator_sha256']==j.cp.digest((out/'final-validator.py').read_bytes())==registration['validator_sha256']
        assert manifest['registration_sha256']==j.cp.digest((out/'delivery/registration.json').read_bytes())
        oracle=(f/'validate.py').read_bytes();checks=[]
        for case in registration['cases']:
            sample=(accepted/case['name']).read_bytes();key=j.cp.digest(sample);assert key==manifest['members'][case['name']]
            stdout,_,code,limited=j._execute(oracle,j.cp.canonical(case['input']),args.image,8,artifact=sample)
            checks.append({'name':case['name'],'sha256':key,'pass':not limited and code==0 and stdout.strip()==b'PASS'})
        j.cp._atomic(out/'independent-replay.json',j.cp.canonical({'checks':checks,'image':args.image,'oracle_sha256':j.cp.digest(oracle)}))
        success=success and all(x['pass'] for x in checks);print('REPLAY',name,checks,flush=True)
    return 0 if success else 2

if __name__=='__main__':raise SystemExit(main())
