"""Returns register: JSON lines, one session; roles supplied by the caller."""
import json
import sys

records = {}


def handle(req):
    ticket = req['ticket']
    op = req['op']
    if op == 'register':
        if ticket in records:
            return {'error': 'duplicate'}
        records[ticket] = {'ticket': ticket, 'issue': req['issue'], 'status': 'registered'}
        return records[ticket].copy()
    if ticket not in records:
        return {'error': 'not_found'}
    record = records[ticket]
    if op == 'get':
        return record.copy()
    return {'error': 'unsupported'}


for line in sys.stdin:
    print(json.dumps(handle(json.loads(line))))
