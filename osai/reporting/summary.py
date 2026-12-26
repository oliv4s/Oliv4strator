"""Consolidate reviewed observations without contacting any target."""
import re


def summarize(data):
    name = data['case']
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', name):
        raise ValueError('Invalid report case name')
    rows = []
    seen = set()
    for item in data['objectives']:
        key = item['id']
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError('Missing or duplicate objective ID')
        seen.add(key)
        status = item['status']
        if status not in ('verified', 'answered', 'partial', 'pending', 'blocked'):
            raise ValueError('Invalid objective status')
        refs = item.get('evidence', [])
        if not isinstance(refs, list):
            raise ValueError('Evidence must be a list')
        for ref in refs:
            if not all(isinstance(ref.get(k), str) and ref[k].strip() for k in ('target', 'session', 'id')):
                raise ValueError('Evidence needs target, session and ID')
        if status == 'verified' and (not refs or not item.get('answer')):
            raise ValueError('Verified objective needs answer and evidence references')
        if status == 'partial' and not refs:
            raise ValueError('Partial objective needs evidence references')
        if status == 'answered' and (item.get('goal_type') != 'analysis' or
                                     not isinstance(item.get('answer'), str) or
                                     not item['answer'].strip()):
            raise ValueError('Answered objective requires analysis type and an answer')
        rows.append({'id': key, 'question': item['question'], 'status': status,
                     'answer': item.get('answer'), 'goal_type': item.get('goal_type', 'practical'),
                     'evidence': refs})
    return {'case': name, 'total': len(rows), 'verified': sum(r['status']=='verified' for r in rows),
            'partial': sum(r['status']=='partial' for r in rows),
            'answered': sum(r['status']=='answered' for r in rows),
            'objectives': rows, 'verification': 'operator-supplied references; not independently validated'}
