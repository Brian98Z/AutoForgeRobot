"""Exercise published ZIP content and failure paths through the actual CLI."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/'fixtures/generators'


def main():
    p=argparse.ArgumentParser();p.add_argument('--image',required=True);p.add_argument('--output',type=Path);args=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        work=Path(td);dest=args.output or work/'evidence';dest.mkdir(); output=dest/'sample.zip'
        def invoke(recipe,target):
            return subprocess.run([sys.executable,str(ROOT/'autoforge/artifact_bundle.py'),str(recipe),str(target),'--image',args.image],capture_output=True,timeout=100)
        good=invoke(FIX/'bundle.json',output); assert good.returncode==0,good.stderr
        before=hashlib.sha256(output.read_bytes()).hexdigest();assert before==json.loads(good.stdout)['sha256']
        with zipfile.ZipFile(output) as z:
            manifest=json.loads(z.read('manifest.json'));assert set(z.namelist())=={'manifest.json','data/table.csv','images/gradient.pgm'}
            for m in manifest['members']:
                content=z.read(m['path']);assert len(content)==m['bytes'] and hashlib.sha256(content).hexdigest()==m['sha256'] and m['validation']['status']=='PASS'
        assert invoke(FIX/'bundle.json',output).returncode==2 and hashlib.sha256(output.read_bytes()).hexdigest()==before
        checks=['manifest and member hashes','existing ZIP unchanged']; recipe=work/'recipe.json';target=dest/'refused.zip'
        for mode in ['case collision','prefix collision','reserved manifest','bad second member']:
            items=json.loads((FIX/'bundle.json').read_bytes())
            for m in items:
                for k in ['source','input','validator']:m[k]=str(FIX/m[k])
            if mode=='bad second member':items[1]['validator']=items[0]['validator']
            else:items[1]['path']={'case collision':'Data/TABLE.csv','prefix collision':'data','reserved manifest':'MANIFEST.json'}[mode]
            recipe.write_text(json.dumps(items)); result=invoke(recipe,target); assert result.returncode==2 and not target.exists(),result.stdout
            checks.append(mode+' refused')
        report={'status':'PASS','archive_sha256':before,'checks':checks};(dest/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))


if __name__=='__main__':main()
