import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
p=json.load(sys.stdin);raw=Path('/candidate/artifact.bin').read_bytes();assert len(raw)<8192 and b'<!' not in raw and b'<?' not in raw.lstrip().removeprefix(b'<?xml').split(b'?>',1)[-1]
r=ET.fromstring(raw);ns='{http://www.w3.org/2000/svg}';assert r.tag==ns+'svg' and set(r.attrib)<={'viewBox','width','height'} and list(map(float,r.attrib['viewBox'].split()))==[0,0,64,64]
assert all(float(r.get(k,64))==64 for k in ('width','height'));title,c,t=r;assert [v.tag for v in r]==[ns+k for k in ('title','circle','polygon')] and not any(len(v) for v in r)
assert not title.attrib and title.text=='Beacon';assert set(c.attrib)=={'fill','cx','cy','r'} and c.get('fill').lower()==p['ink'].lower() and [float(c.get(k)) for k in ('cx','cy','r')]==[32,32,28]
assert set(t.attrib)=={'fill','points'} and t.get('fill').lower()==p['accent'].lower();vals=list(map(float,re.split(r'[,\s]+',t.get('points').strip())));assert len(vals)==6 and set(zip(vals[::2],vals[1::2]))=={(25,18),(46,32),(25,46)}
print('PASS')
