"""Local HTTP interoperability and publication confinement; no lab requests."""
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.efficiency import workspace
from scripts import oliva_serve


class Audit(io.StringIO):
    def __init__(self):
        super().__init__()
        self.flushed = threading.Event()

    def flush(self):
        super().flush()
        self.flushed.set()


class PageServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case, self.session = 'page-test', 'run-local'
        self.folder = workspace.prepare(self.root, self.case, self.session)
        self.page = self.folder / 'control.html'
        self.content = '<html><body><p>Control propio: ñ</p><div style="display:none">DATO</div></body></html>'.encode()
        self.page.write_bytes(self.content)
        self.folder.joinpath('private.txt').write_text('DO_NOT_SERVE')
        _, self.snapshot = oliva_serve.load_page(self.root, self.case, self.session, self.page.name)

    def start(self, *, peers=None):
        self.audit = Audit()
        server = oliva_serve.PageServer('127.0.0.1', 0, self.snapshot, peers or [], self.audit)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
        thread.start()
        def close():
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        self.addCleanup(close)
        return server

    def request(self, server, path, method='GET', headers=None):
        self.audit.flushed.clear()
        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
        try:
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            result = response.status, dict(response.getheaders()), response.read()
            self.assertTrue(self.audit.flushed.wait(timeout=2))
            return result
        finally:
            connection.close()

    def test_exact_bytes_css_and_hash_reach_http_client(self):
        server = self.start()
        status, headers, content = self.request(server, self.snapshot.route)
        self.assertEqual((status, content), (200, self.content))
        self.assertEqual(headers['ETag'], '"' + hashlib.sha256(content).hexdigest() + '"')
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(headers['Content-Type'], 'text/html; charset=utf-8')

    def test_source_is_immutable_for_the_lifetime_of_publication(self):
        server = self.start()
        self.page.write_text('CHANGED_AFTER_START')
        self.assertEqual(self.request(server, self.snapshot.route)[2], self.content)

    def test_head_does_not_claim_delivery_of_page_body(self):
        server = self.start()
        status, headers, content = self.request(server, self.snapshot.route, 'HEAD')
        self.assertEqual((status, content), (200, b''))
        self.assertEqual(int(headers['Content-Length']), len(self.content))
        row = json.loads(self.audit.getvalue().splitlines()[-1])
        self.assertEqual(row['body_bytes_written'], 0)

    def test_unknown_paths_traversal_and_query_are_never_served_or_logged_raw(self):
        server = self.start()
        for path in ('/', '/control.html', '/private.txt', '/../private.txt', '/%2e%2e/private.txt',
                     self.snapshot.route + '?token=SECRET_QUERY'):
            with self.subTest(path=path):
                self.assertEqual(self.request(server, path)[::2], (404, b''))
        self.assertNotIn('SECRET_QUERY', self.audit.getvalue())
        self.assertNotIn('DO_NOT_SERVE', self.audit.getvalue())

    def test_non_get_operations_are_rejected_without_recording_headers(self):
        server = self.start()
        for method in ('POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'):
            with self.subTest(method=method):
                status, headers, body = self.request(server, self.snapshot.route, method,
                                                     headers={'Authorization': 'SECRET_HEADER'})
                self.assertEqual((status, body), (405, b''))
                self.assertEqual(headers['Allow'], 'GET, HEAD')
        self.assertNotIn('SECRET_HEADER', self.audit.getvalue())

    def test_peer_filter_denies_a_client_before_serving_content(self):
        server = self.start(peers=['127.0.0.2'])
        self.assertEqual(self.request(server, self.snapshot.route)[::2], (403, b''))

    def test_invalid_binds_and_nonloopback_without_peer_fail_before_socket(self):
        for bind in ('0.0.0.0', '::', 'localhost', '224.0.0.1', '255.255.255.255', '192.0.2.10'):
            with self.subTest(bind=bind), patch.object(oliva_serve.HTTPServer, '__init__') as base:
                with self.assertRaises(ValueError):
                    oliva_serve.PageServer(bind, 0, self.snapshot, [], io.StringIO())
                base.assert_not_called()

    def test_paths_links_special_files_and_wrong_session_are_rejected(self):
        outside = self.root / 'outside.html'
        outside.write_text('PRIVATE_OUTSIDE')
        self.folder.joinpath('link.html').symlink_to(outside)
        os.link(outside, self.folder / 'hardlink.html')
        os.mkfifo(self.folder / 'pipe.html')
        for name in (str(outside), '../outside.html', 'link.html', 'hardlink.html',
                     'pipe.html', 'private.txt', workspace.MARKER):
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                oliva_serve.load_page(self.root, self.case, self.session, name)
        with self.assertRaises((ValueError, OSError)):
            oliva_serve.load_page(self.root, self.case, 'other-session', self.page.name)

    def test_size_encoding_and_finalized_workspace_are_rejected(self):
        with patch.object(oliva_serve, 'MAX_PAGE', 4), self.assertRaises(ValueError):
            oliva_serve.load_page(self.root, self.case, self.session, self.page.name)
        self.page.write_bytes(b'\xff')
        with self.assertRaises(ValueError):
            oliva_serve.load_page(self.root, self.case, self.session, self.page.name)
        marker = self.folder / workspace.MARKER
        manifest = json.loads(marker.read_text())
        manifest['state'] = 'finalized'
        marker.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            oliva_serve.load_page(self.root, self.case, self.session, self.page.name)

    def test_publish_reports_ready_and_stops_at_connection_limit(self):
        events = queue.Queue()
        errors = []
        def run():
            try:
                oliva_serve.publish(self.root, self.case, self.session, self.page.name,
                                    duration=5, max_requests=1, emit=events.put)
            except Exception as error:
                errors.append(error)
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        ready = json.loads(events.get(timeout=3))
        parsed = urlsplit(ready['url'])
        connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=3)
        connection.request('GET', parsed.path)
        self.assertEqual(connection.getresponse().read(), self.content)
        connection.close()
        thread.join(timeout=3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        stopped = json.loads(events.get(timeout=1))
        self.assertEqual((stopped['reason'], stopped['connections']), ('request_limit', 1))
        log = self.folder / ready['log']
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual([row['event'] for row in rows], ['ready', 'request', 'stopped'])
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        self.assertEqual(rows[1]['sha256'], self.snapshot.sha256)
        self.assertNotIn('DATO', log.read_text())

    def test_invalid_runtime_limits_fail_without_publication(self):
        for args in ({'duration': 0}, {'duration': 3601}, {'max_requests': 0}, {'max_requests': 1001}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                oliva_serve.publish(self.root, self.case, self.session, self.page.name, **args)
        self.assertFalse((self.folder / 'captures').exists())

    def test_publisher_stops_without_an_incoming_request(self):
        events = []
        result = oliva_serve.publish(self.root, self.case, self.session, self.page.name,
                                     duration=1, emit=events.append)
        self.assertEqual((result['reason'], result['connections']), ('duration', 0))
        self.assertEqual(len(events), 2)


if __name__ == '__main__':
    unittest.main()
