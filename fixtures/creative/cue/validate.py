import json,sys,re
from pathlib import Path
p=json.load(sys.stdin)['program'];time=0;events=[]
for i,line in enumerate(p.splitlines(),1):
    a=line.strip()
    if not a or a.startswith('#'):continue
    wait=re.fullmatch(r'WAIT\s+([0-9]+)',a);cue=re.fullmatch(r'SET\s+([A-Za-z_]\w*)\s+([0-9]+)',a,re.ASCII)
    if wait:time+=int(wait[1]);continue
    if cue and int(cue[2])<=100:events.append([time,cue[1],int(cue[2])]);continue
    expected={'error':i};break
else:expected={'events':events,'end_ms':time}
assert json.dumps(json.loads(Path('/candidate/artifact.bin').read_bytes()),sort_keys=True)==json.dumps(expected,sort_keys=True)
print('PASS')
