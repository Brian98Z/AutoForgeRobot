"""Exercise the generator CLI against a pinned local Docker image; keep only verified examples."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/'fixtures/generators'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image', required=True)
    p.add_argument('--output', type=Path, help='new evidence directory')
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        dest = args.output or work/'evidence'; dest.mkdir()
        checks = []
        def invoke(source, inp, out, *extra, ok=True):
            result = subprocess.run([sys.executable,str(ROOT/'autoforge/artifact_generate.py'),str(source),str(inp),
                                    str(out),'--image',args.image,*extra],capture_output=True,timeout=50)
            assert result.returncode == (0 if ok else 2), (result.stdout,result.stderr)
            return json.loads(result.stdout if ok else result.stderr)
        expected = 'name,value\n红色,255\n"green,blue",128\n'.encode()
        csv = dest/'table.csv'; digest = hashlib.sha256(expected).hexdigest()
        table = invoke(FIX/'table.py', FIX/'table.json', csv, '--expect-sha256',digest,'--validator',FIX/'table_validator.py')
        assert table['validation']['validator_sha256']==hashlib.sha256((FIX/'table_validator.py').read_bytes()).hexdigest()
        assert table['expected_digest_checked'] and table['sha256']==digest and csv.read_bytes()==expected
        checks.append('CSV exact UTF-8, escaping and trusted digest')
        pgm = dest/'gradient.pgm'; image = invoke(FIX/'gradient.py',FIX/'gradient.json',pgm,'--validator',FIX/'gradient_validator.py')
        assert image['validation']['status']=='PASS'
        magic, size, limit, pixels = pgm.read_bytes().split(b'\n',3)
        assert (magic,size,limit)==(b'P5',b'64 32',b'255') and len(pixels)==64*32
        assert all(v==int(255*(i%64)/63) for i,v in enumerate(pixels))
        checks.append('PGM header and all 2048 pixel values')
        invoke(FIX/'gradient.py',FIX/'gradient.json',csv,ok=False); assert csv.read_bytes()==expected
        checks.append('existing artifact unchanged')
        refused = work/'absent'; invoke(FIX/'table.py', FIX/'table.json', refused,'--expect-sha256','0'*64,ok=False)
        assert not refused.exists(); checks.append('wrong digest does not publish')
        for label, code in [('nonzero exit','import sys; print("partial",flush=True); sys.exit(7)'),
                            ('timeout','import time; print("partial",flush=True); time.sleep(30)'),
                            ('output overflow','import sys; sys.stdout.buffer.write(bytes(1048577))')]:
            source = work/'generator.py'; source.write_text(code,encoding='utf-8')
            invoke(source,FIX/'table.json',refused,'--timeout','1' if label=='timeout' else '10',ok=False)
            assert not refused.exists(); checks.append(label+' does not publish')
        for label, code, stem in [('wrong CSV data', 'print("name,value\\nwrong,255\\nother,128")', 'table'),
                                  ('truncated PGM', 'import sys; sys.stdout.buffer.write(b"P5\\n64 32\\n255\\n\\x00")', 'gradient')]:
            source = work/'bad.py'; source.write_text(code,encoding='utf-8')
            result = invoke(source,FIX/(stem+'.json'),refused,'--validator',FIX/(stem+'_validator.py'),ok=False)
            assert 'validator did not accept' in result['reason'] and not refused.exists()
            checks.append(label+' rejected before publication')
        for label, code in [('silent', 'pass'),('nonzero', 'print("PASS"); raise SystemExit(1)'),
                            ('timeout', 'import time; time.sleep(30)')]:
            checker = work/'check.py'; checker.write_text(code,encoding='utf-8')
            result = invoke(FIX/'table.py',FIX/'table.json',refused,'--validator',checker,'--timeout','1' if label=='timeout' else '10',ok=False)
            assert 'validator did not accept' in result['reason'] and not refused.exists()
            checks.append(label+' validator does not publish')
        unvalidated = invoke(FIX/'table.py',FIX/'table.json',work/'unchecked.csv')
        assert unvalidated['validation']=={'status':'NOT_RUN','validator_sha256':None}
        checks.append('optional validation explicitly NOT_RUN')
        report = {'status':'PASS','checks':checks,'artifacts':[table,image]}
        (dest/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=True))


if __name__ == '__main__':
    main()
