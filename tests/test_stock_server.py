import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parents[1]


class StockServerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='vp-http-checks-')
        cls.root = Path(cls.temporary.name)
        cls.payload = bytes(range(256))*4096
        source = cls.root/'fixture.bin'
        source.write_bytes(cls.payload)
        cls.session = cls.root/'session.json'
        cls.log = cls.root/'events.jsonl'
        cls.process = subprocess.Popen([sys.executable, '-B', str(BASE/'vision-stock-transfer.py'), 'serve',
            '--file', str(source), '--bind', '127.0.0.1', '--port', '0', '--duration', '15',
            '--session', str(cls.session), '--log', str(cls.log)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        deadline = time.monotonic()+6
        while not cls.session.exists() and time.monotonic() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError(cls.process.communicate()[1].decode())
            time.sleep(0.03)
        settings = json.loads(cls.session.read_text())
        url = urlsplit(settings['url'])
        cls.port, cls.prefix = url.port, url.path

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.communicate(timeout=5)
        cls.temporary.cleanup()

    def request(self, path, method='GET', body=None, headers=None):
        client = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        client.request(method, path, body=body, headers=headers or {})
        response = client.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        client.close()
        return result

    def test_english_page_and_capability_path(self):
        status, _, page = self.request(self.prefix)
        self.assertEqual(status, 200)
        self.assertIn(b'Test a 128 MiB network download', page)
        self.assertIn(b'performance.now()', page)
        self.assertEqual(self.request('/file')[0], 404)

    def test_file_and_head(self):
        status, headers, body = self.request(self.prefix+'file')
        self.assertEqual((status, body), (200, self.payload))
        self.assertEqual(headers['Accept-Ranges'], 'bytes')
        status, headers, body = self.request(self.prefix+'file', method='HEAD')
        self.assertEqual((status, len(body), int(headers['Content-Length'])), (200, 0, len(self.payload)))

    def test_ranges_and_invalid_ranges(self):
        status, _, body = self.request(self.prefix+'file', headers={'Range': 'bytes=5-99'})
        self.assertEqual((status, body), (206, self.payload[5:100]))
        status, _, body = self.request(self.prefix+'file', headers={'Range': 'bytes=-17'})
        self.assertEqual((status, body), (206, self.payload[-17:]))
        for value in ['bytes=-0', 'bytes=99-1', 'bytes=0-1,3-4', 'bytes=99999999-']:
            self.assertEqual(self.request(self.prefix+'file', headers={'Range': value})[0], 416)

    def test_bounded_uncached_benchmark(self):
        status, headers, body = self.request(self.prefix+'bench?bytes=65536')
        self.assertEqual((status, len(body)), (200, 65536))
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertNotEqual(body, bytes(len(body)))
        for size in ['0', '99999999999', 'not-a-number']:
            self.assertEqual(self.request(self.prefix+'bench?bytes='+size)[0], 400)

    def test_result_and_malformed_request(self):
        result = {'bytes': 134217728, 'seconds': 1, 'MBps': 134.217728, 'Mbps': 1073.741824}
        status, _, _ = self.request(self.prefix+'result', method='POST', body=json.dumps(result), headers={'Content-Type': 'application/json'})
        self.assertEqual(status, 204)
        events = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertTrue(any(item.get('reported') == result for item in events))
        self.assertEqual(self.request(self.prefix+'result', method='POST', body=b'x', headers={'Content-Length': 'invalid'})[0], 400)
        self.assertEqual(self.request(self.prefix+'result', method='POST', body=b'[]')[0], 400)


if __name__ == '__main__':
    unittest.main(verbosity=2)
