"""Contract: binary P5, canonical header, 8-bit left-to-right linear gradient."""
import json
from pathlib import Path
import sys

params = json.load(sys.stdin)
w, h = params['width'], params['height']
if type(w) is not int or type(h) is not int or min(w,h) < 1 or w*h > 1_000_000:
    raise SystemExit('invalid dimensions')
magic, size, maxval, pixels = Path('/candidate/artifact.bin').read_bytes().split(b'\n',3)
if (magic,size,maxval) != (b'P5',f'{w} {h}'.encode(),b'255') or len(pixels) != w*h:
    raise SystemExit('invalid raster header or length')
if any(byte != 255*(i % w)//max(1,w-1) for i,byte in enumerate(pixels)):
    raise SystemExit('incorrect gradient')
print('PASS')
