"""Publish a new ZIP only after every generated member passes its trusted validator."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import subprocess
import tempfile
import zipfile

import application_builder as builder
from application_checkpoint import regular_chain, canonical, digest
from applications import _validate_path
from artifact_generate import generate, _bounded_bytes


def bundle(recipe, output, image):
    regular_chain(output)
    if output.exists(): raise ValueError('destination already exists')
    members = json.loads(_bounded_bytes(recipe))
    if not isinstance(members,list) or not 1 <= len(members) <= 32: raise ValueError('expected 1..32 members')
    paths = set()
    for m in members:
        name = _validate_path(m['path']).casefold()
        if any(name==p or name.startswith(p+'/') or p.startswith(name+'/') for p in paths):
            raise ValueError('bundle member path collision')
        paths.add(name)
        if not re.fullmatch(r'[\w.+-]+/[\w.+-]+',m['media_type'],flags=re.ASCII): raise ValueError('invalid media type')
    with tempfile.TemporaryDirectory(dir=output.parent,prefix='.bundle-') as temp:
        stage=Path(temp); archive=stage/'bundle.zip'; manifest=[]
        with zipfile.ZipFile(archive,'x') as z:
            for i,m in enumerate(members):
                item=stage/str(i)
                report=generate(recipe.parent/m['source'],recipe.parent/m['input'],item,image,10,None,recipe.parent/m['validator'])
                z.write(item,m['path']); manifest.append({k:report[k] for k in ('bytes','sha256','source_sha256','input_sha256','validation')} | {'path':m['path'],'media_type':m['media_type']})
            z.writestr('manifest.json',canonical({'schema':1,'image':image,'members':manifest}))
        with archive.open('rb+') as f: os.fsync(f.fileno())
        fingerprint=digest(archive.read_bytes()); os.link(archive,output)
    return {'status':'PUBLISHED','members':len(manifest),'sha256':fingerprint,'path':str(output)}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('recipe',type=Path); p.add_argument('output',type=Path); p.add_argument('--image',required=True); a=p.parse_args()
    try: print(json.dumps(bundle(a.recipe,a.output,a.image))); return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,builder.BuildFailure,builder.MissingPrerequisite) as exc:
        print(json.dumps({'status':'ERROR','reason':str(exc)}),file=sys.stderr); return 2


if __name__=='__main__':sys.exit(main())
