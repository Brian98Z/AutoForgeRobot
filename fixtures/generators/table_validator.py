"""Contract: a name,value header and exactly the input rows in their original order."""
import csv
import json
import sys

rows = json.load(sys.stdin)
with open('/candidate/artifact.bin', encoding='utf-8', newline='') as stream:
    actual = csv.reader(stream, strict=True)
    if next(actual, None) != ['name', 'value']:
        raise SystemExit('wrong header')
    for item in rows:
        if next(actual, None) != [str(item['name']), str(item['value'])]:
            raise SystemExit('row mismatch')
    if next(actual, None) is not None:
        raise SystemExit('extra row')
print('PASS')
