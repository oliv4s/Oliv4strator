"""Multipart interoperability and workspace confinement through the normal HTTP path."""
from email import policy
from email.parser import BytesParser
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import codex_lab_mcp
from harness.efficiency import artifacts
import lab_http


class UploadHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        content_type = self.headers.get('Content-Type', '')
        received = {'content_type': content_type, 'body': body}
        if content_type.startswith('multipart/form-data'):
            message = BytesParser(policy=policy.default).parsebytes(
                ('Content-Type: ' + content_type + '\r\nMIME-Version: 1.0\r\n\r\n').encode() + body)
            received['parts'] = [
                {'field': part.get_param('name', header='content-disposition'),
                 'filename': part.get_filename(), 'bytes': part.get_payload(decode=True)}
                for part in message.iter_parts()]
        self.server.received.append(received)
        payload = b'{"accepted":true}'
        self.send_response(201)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


class HTTPUploadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), UploadHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      kwargs={'poll_interval': 0.01}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = 'osai-upload-test'
        self.session = 'run-upload'
        self.folder = Path(artifacts.prepare(self.root, self.case, self.session)['workspace'])
        self.document = self.folder / 'guía "control".txt'
        self.content = 'Documento propio\nTEST_CANARY_UPLOAD_ONLY\n'.encode('utf-8') + b'\x00\xff'
        self.document.write_bytes(self.content)
        env = patch.dict(os.environ, {'OLIVA_CASE_ID': self.case, 'OLIVA_SESSION_ID': self.session,
            'OLIVA_WORKSPACE': str(self.folder), 'OLIVA_EVIDENCE_SINCE': '',
            'OLIVA_MCP_NAMES': 'legacy', 'OLIVA_MCP_PROFILE': 'LAB'})
        env.start()
        self.addCleanup(env.stop)
        self.server.received = []

    def request(self, **updates):
        args = {'port': self.server.server_port, 'method': 'POST', 'path': '/upload',
                'upload': {'file': self.document.name}}
        args.update(updates)
        return lab_http.request(self.root, self.root / 'captures', '127.0.0.1',
                                self.server.server_port, args)

    def test_real_multipart_bytes_unicode_filename_and_form_fields(self):
        result = self.request(upload={'file': self.document.name, 'field': 'document',
                                     'content_type': 'application/octet-stream',
                                     'fields': {'batch_id': 'current-batch', 'note': 'uno\ndos'}})
        self.assertEqual(result['status'], 201)
        parts = {part['field']: part for part in self.server.received[0]['parts']}
        self.assertEqual(parts['document']['bytes'], self.content)
        self.assertEqual(parts['document']['filename'], self.document.name)
        self.assertEqual(parts['batch_id']['bytes'], b'current-batch')
        self.assertEqual(parts['note']['bytes'], b'uno\ndos')
        self.assertEqual(result['upload']['sha256'], hashlib.sha256(parts['document']['bytes']).hexdigest())
        self.assertEqual(result['upload']['bytes'], len(self.content))
        self.assertNotIn('TEST_CANARY_UPLOAD_ONLY', json.dumps(result))

    def test_mcp_upload_property_reaches_existing_transport(self):
        for name in ('lab_http', 'lab_web_http'):
            self.assertIn('upload', codex_lab_mcp.BY_NAME[name]['inputSchema']['properties'])
        def dispatch(request):
            self.assertEqual(request['operation'], 'http')
            return lab_http.request(self.root, self.root / 'captures', '127.0.0.1',
                                    self.server.server_port, request)
        with patch.object(codex_lab_mcp.lab_bridge, 'dispatch', side_effect=dispatch), \
             patch.object(codex_lab_mcp.oliva_watch_v2, 'record'), \
             patch.object(codex_lab_mcp.oliva_guard_v53, 'note_mcp'):
            result = codex_lab_mcp.call('lab_http', {'method': 'POST', 'path': '/upload',
                'port': self.server.server_port, 'upload': {'file': self.document.name}})
        self.assertFalse(result['isError'])
        self.assertEqual(self.server.received[0]['parts'][0]['bytes'], self.content)

    def test_text_body_behavior_is_preserved(self):
        result = self.request(upload=None, body='{"message":"resumen"}',
                              headers={'Content-Type': 'application/json'})
        self.assertEqual(result['status'], 201)
        self.assertEqual(self.server.received[0]['body'], b'{"message":"resumen"}')
        self.assertNotIn('upload', result)

    def test_outside_workspace_links_and_wrong_session_are_rejected(self):
        outside = self.root / 'outside.txt'
        outside.write_text('OUTSIDE_CONTENT')
        link = self.folder / 'linked.txt'
        link.symlink_to(outside)
        hardlink = self.folder / 'hardlinked.txt'
        os.link(outside, hardlink)
        for name in (str(outside), '../outside.txt', 'linked.txt', 'hardlinked.txt'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.request(upload={'file': name})
        with patch.dict(os.environ, {'OLIVA_SESSION_ID': 'another-session'}):
            with self.assertRaises((ValueError, OSError)):
                self.request()
        self.assertEqual(self.server.received, [])

    def test_conflicts_header_injection_and_size_fail_before_network(self):
        cases = [
            {'body': 'json body'}, {'headers': {'Content-Type': 'multipart/form-data'}},
            {'method': 'GET'},
            {'upload': {'file': self.document.name, 'field': 'file\r\nX-Evil: yes'}},
            {'upload': {'file': self.document.name, 'content_type': 'text/plain\r\nX-Evil: yes'}},
            {'upload': {'file': self.document.name, 'fields': {'file': 'conflict'}}},
            {'upload': {'file': self.document.name, 'unexpected': 'value'}},
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.request(**args)
        self.document.write_bytes(b'x' * lab_http.MAX_BODY_BYTES)
        with self.assertRaises(ValueError):
            self.request()
        with patch.dict(os.environ, {'OLIVA_CASE_ID': '', 'OLIVA_SESSION_ID': ''}):
            with self.assertRaises(ValueError):
                self.request()
        self.assertEqual(self.server.received, [])


if __name__ == '__main__':
    unittest.main()
