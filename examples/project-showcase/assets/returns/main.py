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
    role = req.get('role')
    if op == 'submit':
        if role != 'support':
            return {'error': 'forbidden'}
        if record['status'] != 'registered':
            return {'error': 'invalid_state'}
        record['status'] = 'pending'
        return record.copy()
    if op == 'approve':
        if role != 'supervisor':
            return {'error': 'forbidden'}
        if record['status'] != 'pending':
            return {'error': 'invalid_state'}
        record['status'] = 'approved'
        return record.copy()
    if op == 'reject':
        if role != 'supervisor':
            return {'error': 'forbidden'}
        if record['status'] != 'pending':
            return {'error': 'invalid_state'}
        record['status'] = 'rejected'
        return record.copy()
    if op == 'receive':
        if role != 'warehouse':
            return {'error': 'forbidden'}
        if record['status'] != 'approved':
            return {'error': 'invalid_state'}
        record['status'] = 'received'
        return record.copy()
    return {'error': 'unsupported'}


for line in sys.stdin:
    print(json.dumps(handle(json.loads(line))))
