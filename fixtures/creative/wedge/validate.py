import collections,json,sys,math
from pathlib import Path
s=json.load(sys.stdin);w,d,h=[s[k] for k in ('w','d','h')];verts=[];faces=[]
for line in Path('/candidate/artifact.bin').read_text('ascii').splitlines():
    a=line.split();
    if not a or a[0].startswith('#'):continue
    assert len(a)==4
    if a[0]=='v':verts.append(tuple(map(float,a[1:])))
    else:
        assert a[0]=='f';faces.append(tuple(int(k)-1 for k in a[1:]))
assert len(verts)==6 and set(verts)=={(x,y,z) for y in [0,d] for x,z in [(0,0),(w,0),(0,h)]};assert len(faces)==8 and len({tuple(sorted(f)) for f in faces})==8
edges=collections.Counter();vol=0
for a,b,c in faces:
    assert all(0<=i<6 for i in (a,b,c)) and len({a,b,c})==3
    edges.update([(a,b),(b,c),(c,a)]);u,v,t=[verts[i] for i in (a,b,c)]
    ab=[v[i]-u[i] for i in range(3)];ac=[t[i]-u[i] for i in range(3)]
    normal=[ab[(i+1)%3]*ac[(i+2)%3]-ab[(i+2)%3]*ac[(i+1)%3] for i in range(3)]
    if sum(n*(a-b) for n,a,b in zip(normal,u,(w/3,d/2,h/3)))<=0:sys.exit(23)
    vol+=sum(u[i]*(v[(i+1)%3]*t[(i+2)%3]-v[(i+2)%3]*t[(i+1)%3]) for i in range(3))/6
if not all(n==1 and edges[b,a]==1 for (a,b),n in edges.items()):sys.exit(24)
if not math.isclose(vol,w*d*h/2,rel_tol=1e-8):sys.exit(25)
print('PASS')
