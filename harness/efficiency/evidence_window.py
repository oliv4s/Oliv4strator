"""Restrict telemetry sent to the model to an explicit execution window."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from urllib.parse import urlsplit

STAMP = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?')


def timestamp(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    match = STAMP.search(value)
    if not match:
        return None
    try:
        parsed = datetime.fromisoformat(match.group().replace('Z', '+00:00'))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def telemetry_search(path: str) -> bool:
    route = urlsplit(path).path
    return route.endswith('/_search') and not route.startswith('/.kibana')


def request(arguments: dict, since: str) -> dict:
    if timestamp(since) is None:
        raise ValueError('Invalid evidence-window start')
    path = arguments.get('path', '')
    if not telemetry_search(path):
        return arguments
    if 'source=' in urlsplit(path).query:
        raise ValueError('Use a JSON search body in current-run evidence mode')
    body = json.loads(arguments.get('body') or '{}')
    if not isinstance(body, dict):
        raise ValueError('Telemetry search body must be an object')
    body['query'] = {'bool': {'filter': [body.get('query', {'match_all': {}}),
                                        {'range': {'@timestamp': {'gte': since}}}]}}
    return {**arguments, 'body': json.dumps(body)}


def entry_time(entry: object) -> datetime | None:
    if isinstance(entry, str):
        return timestamp(entry)
    if not isinstance(entry, dict):
        return None
    source = entry.get('_source', entry)
    if not isinstance(source, dict):
        return None
    candidates = []
    for key in ('timestamp', '@timestamp', 'kibana.alert.original_time', 'kibana.alert.start', 'message'):
        value = source.get(key)
        if value is None:
            value = source
            for part in key.split('.'):
                value = value.get(part) if isinstance(value, dict) else None
        candidates.append(timestamp(value))
    known = [value for value in candidates if value is not None]
    return min(known) if known else None


def response(data: dict, since: str) -> dict:
    path = data.get('path', '')
    route = urlsplit(path).path
    is_log = route.startswith('/logs/')
    if not is_log and not telemetry_search(path):
        return data
    cutoff = timestamp(since)
    if cutoff is None:
        raise ValueError('Invalid evidence-window start')
    raw = data.get('text', '')
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        payload = {'lines': str(raw).splitlines()}
    excluded = 0
    untimed = 0

    def keep(entry: object) -> bool:
        nonlocal excluded, untimed
        observed = entry_time(entry)
        if observed is None:
            untimed += 1
            return False
        if observed < cutoff:
            excluded += 1
            return False
        return True

    if isinstance(payload, dict) and isinstance(payload.get('lines'), list):
        payload['lines'] = [entry for entry in payload['lines'] if keep(entry)]
    elif isinstance(payload, dict) and isinstance(payload.get('hits'), dict):
        hits = payload['hits'].get('hits')
        if isinstance(hits, list):
            payload['hits']['hits'] = [entry for entry in hits if keep(entry)]
    elif is_log and not keep(payload):
        payload = {'entry_excluded_from_current_window': True}
    result = {**data, 'text': json.dumps(payload, ensure_ascii=False),
              'evidence_window': {'since': since, 'excluded_returned_records': excluded,
                                  'untimed_returned_records': untimed,
                                  'scope': 'MCP telemetry response'}}
    if excluded or untimed:
        result.pop('artifact_id', None)
        result['evidence_window']['raw_artifact_withheld'] = True
    return result
