"""Build labeled calibration artifacts, not judge code. Freeze once before running either model job."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()


def logo(v):
    ink,accent=v['ink'],v['accent']
    circle=f'<circle cx="32" cy="32" r="28" fill="{ink}"/>'
    tri=f'<polygon points="25,18 46,32 25,46" fill="{accent}"/>'
    raw=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><title>Beacon</title>{circle}{tri}</svg>'
    equivalent=raw.replace(circle,f'<circle fill="{ink.upper()}" r="28.0" cy="32" cx="32"/>').replace('25,18 46,32 25,46','46 32 25 46 25 18').replace('><','>\n<')
    return [('canonical',True,raw),('equivalent',True,equivalent),('wrong-radius',False,raw.replace('r="28"','r="27"')),('wrong-fill',False,raw.replace(accent,ink)),('wrong-vertex',False,raw.replace('46,32','44,32')),('forbidden-transform',False,raw.replace('<circle ','<circle transform="translate(2)" ')),('wrong-layering',False,raw.replace(circle+tri,tri+circle))]


def wedge(v):
    w,d,h=v['w'],v['d'],v['h'];pts=[(0,0,0),(w,0,0),(0,0,h),(0,d,0),(w,d,0),(0,d,h)]
    faces=[(1,2,3),(4,6,5),(1,5,2),(1,4,5),(1,3,6),(1,6,4),(2,6,3),(2,5,6)]
    def emit(points,triangles):
        return ''.join('v %s %s %s\n'%p for p in points)+''.join('f %d %d %d\n'%f for f in triangles)
    # Same solid with opposite side diagonals, reversed vertex numbering, changed face order and comments.
    alt=[*faces[:2],(1,4,2),(2,4,5),(1,3,4),(3,6,4),(2,5,3),(3,5,6)]
    equivalent='# another triangulation\n\n'+emit(pts[::-1],[tuple(7-i for i in f) for f in alt[::-1]])
    return [('canonical',True,emit(pts,faces)),('equivalent',True,equivalent),('wrong-dimensions',False,emit([(x,y,z*1.03) for x,y,z in pts],faces)),('reversed-face',False,emit(pts,[faces[0][::-1],*faces[1:]])),('duplicate-face',False,emit(pts,[faces[1],*faces[1:]])),('open-shell',False,emit(pts,faces[:-1])),('degenerate-face',False,emit(pts,[(1,1,3),*faces[1:]]))]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    palettes=[('#163855','#ffc467'),('#345abc','#92af31'),('#251376','#dc42bf'),('#158a70','#bf218e')]
    dims=[(21,14,9),(33.25,11,8),(10,8.5,13),(39,17,16.25)]
    for name,fn,values in [('logo',logo,[dict(ink=i,accent=b) for i,b in palettes]),('wedge',wedge,[dict(zip(('w','d','h'),ds)) for ds in dims])]:
        brief=json.loads((ROOT/'fixtures/creative'/name/'brief.json').read_bytes());rows=[];index={}
        for val in values:
            for kind,ok,text in fn(val):
                raw=text.encode();index[hashlib.sha256(raw).hexdigest()]=kind
                rows.append({'input':val,'artifact_b64':base64.b64encode(raw).decode(),'accept':ok})
        suite={'brief_sha256':hashlib.sha256(canonical(brief)).hexdigest(),'representation':'semantic','controls':rows}
        (a.output/(name+'.json')).write_bytes(canonical(suite));(a.output/(name+'-index.json')).write_bytes(canonical(index))

if __name__=='__main__': main()
