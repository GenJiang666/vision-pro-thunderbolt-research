import concurrent.futures
import http.client
import importlib.util
import os
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.parse import quote

spec = importlib.util.spec_from_file_location('lan_share', Path(__file__).resolve().parents[1]/'lan_share.py')
share = importlib.util.module_from_spec(spec)
spec.loader.exec_module(share)


class ShareChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='lan-share-checks-')
        cls.base = Path(cls.temporary.name)
        cls.root = cls.base/'shared'
        cls.root.mkdir()
        cls.data = bytes(range(256))*4096
        (cls.root/'video.bin').write_bytes(cls.data)
        (cls.root/'\u5b50\u76ee\u5f55').mkdir()
        (cls.root/'\u5b50\u76ee\u5f55'/'\u4e2d\u6587 & "<\u6587\u4ef6>.txt').write_bytes('\u4f60\u597d\uff0cLocal network'.encode())
        (cls.root/'empty').write_bytes(b'')
        (cls.root/'.hidden.txt').write_text('also shared')
        (cls.base/'private.txt').write_text('must stay outside')
        (cls.root/'outside-link').symlink_to(cls.base/'private.txt')
        (cls.root/'directory-link').symlink_to(cls.base, target_is_directory=True)
        os.mkfifo(cls.root/'pipe')
        cls.large_offset = 5*1024**3
        with (cls.root/'large-sparse.bin').open('wb') as f:
            f.seek(cls.large_offset)
            f.write(b'large-file-marker')
        cls.state = share.ShareState(cls.root)
        cls.server = share.ThreadingHTTPServer(('127.0.0.1', 0), share.make_handler(cls.state))
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.state.close()
        cls.temporary.cleanup()

    def request(self, path, method='GET', headers=None):
        client = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        client.request(method, path, headers=headers or {})
        response = client.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        client.close()
        return result

    def test_directory_browsing_and_escaping(self):
        status, _, body = self.request('/')
        self.assertEqual(status, 200)
        self.assertIn('\u5b50\u76ee\u5f55'.encode(), body)
        self.assertIn(b'.hidden.txt', body)
        self.assertNotIn(b'outside-link', body)
        self.assertNotIn(b'private.txt', body)
        status, _, body = self.request('/browse/'+quote('\u5b50\u76ee\u5f55')+'/')
        self.assertEqual(status, 200)
        self.assertIn(b'&amp; &quot;&lt;', body)
        self.assertNotIn(b'"<', body)
        self.assertIn('Back to parent'.encode(), body)

    def test_full_download_and_unicode_filename(self):
        status, headers, body = self.request('/download/video.bin')
        self.assertEqual((status, body), (200, self.data))
        self.assertEqual(int(headers['Content-Length']), len(self.data))
        self.assertIn('attachment;', headers['Content-Disposition'])
        status, headers, body = self.request('/download/'+quote('\u5b50\u76ee\u5f55/\u4e2d\u6587 & "<\u6587\u4ef6>.txt', safe='/'))
        self.assertEqual(status, 200)
        self.assertEqual(body, '\u4f60\u597d\uff0cLocal network'.encode())
        self.assertIn("filename*=UTF-8''", headers['Content-Disposition'])

    def test_head_ranges_and_resume_validators(self):
        status, headers, body = self.request('/download/video.bin', method='HEAD')
        self.assertEqual((status, body), (200, b''))
        etag = headers['ETag']
        for value, expected in [('bytes=11-99', self.data[11:100]), ('bytes=-33', self.data[-33:]),
                                ('bytes=1048560-', self.data[1048560:])]:
            status, headers, body = self.request('/download/video.bin', headers={'Range': value, 'If-Range': etag})
            self.assertEqual((status, body), (206, expected))
            self.assertEqual(int(headers['Content-Length']), len(expected))
        status, _, body = self.request('/download/video.bin', headers={'Range': 'bytes=0-9', 'If-Range': '"old"'})
        self.assertEqual((status, body), (200, self.data))
        status, headers, body = self.request('/download/video.bin', method='HEAD', headers={'Range': 'bytes=4-11'})
        self.assertEqual((status, len(body), headers['Content-Length']), (206, 0, '8'))

    def test_empty_and_large_files(self):
        self.assertEqual(self.request('/download/empty')[::2], (200, b''))
        status, headers, body = self.request('/download/large-sparse.bin', headers={'Range': f'bytes={self.large_offset}-'})
        self.assertEqual((status, body), (206, b'large-file-marker'))
        self.assertTrue(headers['Content-Range'].startswith(f'bytes {self.large_offset}-'))

    def test_unsatisfied_and_multiple_ranges(self):
        for value in ['bytes=9-2', 'bytes=-0', 'bytes=999999999-', 'bytes=1-2,5-6', 'bytes=-', 'bytes=oops']:
            status, headers, body = self.request('/download/video.bin', headers={'Range': value})
            self.assertEqual((status, body), (416, b''))
            self.assertEqual(headers['Content-Range'], f'bytes */{len(self.data)}')

    def test_containment_symlinks_and_special_files(self):
        for path in ['/download/../private.txt', '/download/%2e%2e/private.txt',
                     '/browse/%2e%2e/', '/download/%2ftmp/private.txt', '/download/outside-link',
                     '/download/directory-link/private.txt', '/download/pipe', '/download/\u5b50\u76ee\u5f55']:
            status, _, body = self.request(quote(path, safe='/%'))
            self.assertIn(status, (400, 403))
            self.assertNotIn(b'must stay outside', body)

    def test_missing_file_and_read_only(self):
        self.assertEqual(self.request('/download/not-here')[0], 404)
        self.assertEqual(self.request('/browse/not-here/')[0], 404)
        self.assertEqual(self.request('/download/video.bin', method='POST')[0], 501)
        self.assertEqual((self.root/'video.bin').read_bytes(), self.data)

    def test_simultaneous_downloads_and_assets(self):
        def transfer(_):
            status, _, body = self.request('/download/video.bin', headers={'Range': 'bytes=0-65535'})
            return status == 206 and body == self.data[:65536]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            self.assertTrue(all(pool.map(transfer, range(16))))
        for path, mime in [('/assets/share.css', 'text/css'), ('/assets/share.js', 'text/javascript')]:
            status, headers, body = self.request(path)
            self.assertEqual(status, 200)
            self.assertTrue(headers['Content-Type'].startswith(mime))
            self.assertTrue(body)


if __name__ == '__main__':
    unittest.main(verbosity=2)
