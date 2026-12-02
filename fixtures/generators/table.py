import csv
import json
import sys

rows = json.load(sys.stdin)
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['name', 'value'])
for row in rows:
    writer.writerow([row['name'], row['value']])
