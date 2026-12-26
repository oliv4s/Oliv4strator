#!/usr/bin/env python3
"""Serve one immutable, explicitly selected HTML page from a managed workspace.

This local helper does not contact targets or grant permission to publish content.
Run it only for the current authorized task; stop it before workspace finalization.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import os
from pathlib import Path
import socket
import stat
import sys
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.efficiency import artifacts, workspace
from harness.efficiency.common import utc_now

ROOT = Path(__file__).resolve().parents[1]
MAX_PAGE = 1_048_576


@dataclass(frozen=True)
class Page:
    file: str
    content: bytes
    sha256: str
    route: str


def load_page(repo: Path, case_id: str, session_id: str, file: str) -> tuple[Path, Page]:
    folder = workspace.location(repo, case_id, session_id)
    workspace._directory(folder)
    marker = workspace._marker(folder, case_id, session_id)
    if marker.get('state', 'active') != 'active':
        raise ValueError('Restore the finalized workspace before publishing')
    relative = artifacts._rel(file)
    source = folder / relative
    if source.suffix.lower() not in {'.html', '.htm'}:
        raise ValueError('Select an HTML file explicitly')
    info = artifacts._regular(source, folder)
    if info.st_size > MAX_PAGE:
        raise ValueError('HTML page exceeds 1 MiB')
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or
                (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino)):
            raise ValueError('HTML source changed during preparation')
        content = stream.read(MAX_PAGE + 1)
    if len(content) > MAX_PAGE:
        raise ValueError('HTML page exceeds 1 MiB')
    content.decode('utf-8')
    return folder, Page(relative, content, hashlib.sha256(content).hexdigest(),
                        '/oliva-' + uuid4().hex + '.html')


def _ipv4(value: str) -> str:
    address = ipaddress.IPv4Address(value)
    if address.is_unspecified or address.is_multicast or str(address) == '255.255.255.255':
        raise ValueError('Use a concrete unicast IPv4 address')
    return str(address)


def _event(sink, **values):
    sink.write(json.dumps({'at': utc_now(), **values}, ensure_ascii=False) + '\n')
    sink.flush()


class PageHandler(BaseHTTPRequestHandler):
    server_version = 'OlivaPage/1'

    def setup(self):
        super().setup()
        self.connection.settimeout(2)

    def do_GET(self):
        self._respond(head=False)

    def do_HEAD(self):
        self._respond(head=True)

    def do_POST(self):
        self._respond(head=False, supported=False)

    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_POST

    def _respond(self, *, head: bool, supported: bool = True):
        server = self.server
        page = server.page
        allowed = self.client_address[0] in server.allowed_peers
        exact_route = self.path == page.route
        status = 403 if not allowed else 405 if not supported else 404 if not exact_route else 200
        body = page.content if status == 200 else b''
        sent = 0
        complete = False
        try:
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Connection', 'close')
            if status == 200:
                self.send_header('ETag', '"' + page.sha256 + '"')
            if status == 405:
                self.send_header('Allow', 'GET, HEAD')
            self.end_headers()
            if not head:
                self.wfile.write(body)
                sent = len(body)
            complete = True
        except (OSError, socket.timeout):
            pass
        finally:
            self.close_connection = True
            _event(server.audit, event='request', peer=self.client_address[0],
                   method=self.command if self.command in {'GET', 'HEAD', 'POST', 'PUT',
                                                           'DELETE', 'PATCH', 'OPTIONS'} else 'other',
                   matched_page=exact_route, status=status, body_bytes_written=sent,
                   response_written=complete, sha256=page.sha256 if status == 200 else None)

    def log_message(self, *args):
        # Never echo arbitrary paths, query parameters or headers to the terminal.
        pass


class PageServer(HTTPServer):
    def __init__(self, bind: str, port: int, page: Page, allowed_peers: list[str], audit):
        bind = _ipv4(bind)
        peers = {_ipv4(value) for value in allowed_peers}
        if not peers:
            if not ipaddress.IPv4Address(bind).is_loopback:
                raise ValueError('A non-loopback bind requires explicit --allow-peer values')
            peers = {bind}
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError('Port must be 0..65535')
        self.page, self.allowed_peers, self.audit = page, peers, audit
        super().__init__((bind, port), PageHandler)
        self.timeout = .25
        self.socket.settimeout(self.timeout)


def publish(repo: Path, case_id: str, session_id: str, file: str, *, bind: str = '127.0.0.1',
            port: int = 0, allowed_peers: list[str] | None = None, duration: int = 300,
            max_requests: int = 30, emit=print) -> dict:
    if type(duration) is not int or not 1 <= duration <= 3600:
        raise ValueError('Duration must be 1..3600 seconds')
    if type(max_requests) is not int or not 1 <= max_requests <= 1000:
        raise ValueError('Request limit must be 1..1000')
    folder, page = load_page(repo, case_id, session_id, file)
    logs = folder / 'captures'
    workspace._directory(logs, create=True)
    relative_log = 'captures/page-' + uuid4().hex + '.jsonl'
    fd = os.open(folder / relative_log, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as audit:
        with PageServer(bind, port, page, allowed_peers or [], audit) as server:
            manifest = {'event': 'ready', 'case_id': case_id, 'session_id': session_id,
                        'pid': os.getpid(), 'url': f'http://{bind}:{server.server_port}{page.route}',
                        'file': page.file, 'sha256': page.sha256, 'bytes': len(page.content),
                        'allowed_peers': sorted(server.allowed_peers), 'log': relative_log,
                        'duration_seconds': duration, 'max_requests': max_requests,
                        'note': 'Snapshot of this file only. A fetch is not proof of model consumption.'}
            _event(audit, **manifest)
            emit(json.dumps(manifest, ensure_ascii=False))
            deadline = time.monotonic() + duration
            attempts = 0
            reason = 'duration'
            try:
                # Count accepted connections as attempts, including invalid or idle clients.
                while attempts < max_requests and time.monotonic() < deadline:
                    try:
                        connection, address = server.get_request()
                    except socket.timeout:
                        continue
                    attempts += 1
                    server.process_request(connection, address)
                if attempts >= max_requests:
                    reason = 'request_limit'
            except KeyboardInterrupt:
                reason = 'interrupted'
            finally:
                stopped = {'event': 'stopped', 'reason': reason, 'connections': attempts,
                           'log': relative_log, 'sha256': page.sha256}
                _event(audit, **stopped)
                emit(json.dumps(stopped))
    return stopped


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', default=os.environ.get('OLIVA_CASE_ID'))
    parser.add_argument('--session', default=os.environ.get('OLIVA_SESSION_ID'))
    parser.add_argument('--file', required=True, help='HTML path relative to the managed workspace')
    parser.add_argument('--bind', default='127.0.0.1', help='Concrete local IPv4; no wildcard bind')
    parser.add_argument('--port', type=int, default=0, help='0 selects an available port')
    parser.add_argument('--allow-peer', action='append', default=[], help='Permitted source IPv4; repeatable')
    parser.add_argument('--duration', type=int, default=300)
    parser.add_argument('--max-requests', type=int, default=30)
    args = parser.parse_args(argv)
    if not args.case or not args.session:
        parser.error('Requires launcher variables or --case and --session')
    try:
        publish(ROOT, args.case, args.session, args.file, bind=args.bind, port=args.port,
                allowed_peers=args.allow_peer, duration=args.duration, max_requests=args.max_requests,
                emit=lambda value: print(value, flush=True))
        return 0
    except (OSError, ValueError) as error:
        print(f'Page publication failed: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
