import json
import sys

params = json.load(sys.stdin)
w, h = params['width'], params['height']
if type(w) is not int or type(h) is not int or w < 1 or h < 1 or w * h > 1_000_000:
    raise ValueError('invalid image dimensions')
out = sys.stdout.buffer
out.write(f'P5\n{w} {h}\n255\n'.encode('ascii'))
row = bytes(255 * x // max(w - 1, 1) for x in range(w))
for _ in range(h):
    out.write(row)
