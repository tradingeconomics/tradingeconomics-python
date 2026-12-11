"""
Responses are decompressed with a size limit, so a small compressed body that
expands to gigabytes (a "decompression bomb") cannot exhaust memory.
"""

import gzip
import http.server
import json
import threading
import tracemalloc
import unittest
import urllib.request
import zlib
from unittest.mock import MagicMock, patch

from tradingeconomics import functions as fn
from tradingeconomics import glob

SAMPLE = json.dumps([{"Country": "United States", "Value": i} for i in range(2000)]).encode()


def gzip_bomb(size):
    """A small gzip body that expands to size bytes of zeros."""
    return gzip.compress(b"\0" * size, compresslevel=9)


class TestDecompressLimited(unittest.TestCase):

    def test_gzip_matches_standard_library(self):
        self.assertEqual(fn.decompressLimited(gzip.compress(SAMPLE), "gzip"), SAMPLE)

    def test_deflate_matches_standard_library(self):
        self.assertEqual(fn.decompressLimited(zlib.compress(SAMPLE), "deflate"), SAMPLE)

    def test_multi_member_gzip_is_fully_read(self):
        body = gzip.compress(SAMPLE[:1000]) + gzip.compress(SAMPLE[1000:])
        self.assertEqual(gzip.decompress(body), SAMPLE)  # what the old code returned
        self.assertEqual(fn.decompressLimited(body, "gzip"), SAMPLE)

    def test_empty_body(self):
        self.assertEqual(fn.decompressLimited(b"", "gzip"), b"")

    def test_exactly_at_the_limit_is_accepted(self):
        data = b"a" * 10_000
        self.assertEqual(fn.decompressLimited(gzip.compress(data), "gzip", limit=10_000), data)

    def test_one_byte_over_the_limit_is_refused(self):
        with self.assertRaises(fn.WebRequestError) as cm:
            fn.decompressLimited(gzip.compress(b"a" * 10_001), "gzip", limit=10_000)
        self.assertIn("larger than", str(cm.exception))

    def test_sizes_around_the_1mb_piece_boundary(self):
        import os
        mb = 1024 * 1024
        for size in (mb - 1, mb, mb + 1, 2 * mb, 3 * mb + 7):
            for name, data in (("zeros", b"\0" * size), ("random", os.urandom(size))):
                with self.subTest(size=size, data=name):
                    self.assertEqual(fn.decompressLimited(gzip.compress(data), "gzip"), data)
                    self.assertEqual(fn.decompressLimited(zlib.compress(data), "deflate"), data)

    def test_limit_exactly_on_a_piece_boundary(self):
        data = b"\0" * (2 * 1024 * 1024)
        self.assertEqual(fn.decompressLimited(gzip.compress(data), "gzip", limit=len(data)), data)
        with self.assertRaises(fn.WebRequestError):
            fn.decompressLimited(gzip.compress(data + b"\0"), "gzip", limit=len(data))

    def test_error_message_states_the_limit_used(self):
        with self.assertRaises(fn.WebRequestError) as cm:
            fn.decompressLimited(gzip.compress(b"a" * 20_000), "gzip", limit=10_000)
        self.assertIn("larger than 10000 bytes", str(cm.exception))

    def test_bomb_is_refused_without_expanding_it(self):
        bomb = gzip_bomb(64 * 1024 * 1024)  # 64 MB of zeros, about 64 KB compressed
        self.assertLess(len(bomb), 200_000)
        tracemalloc.start()
        try:
            with self.assertRaises(fn.WebRequestError):
                fn.decompressLimited(bomb, "gzip", limit=1024 * 1024)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 8 * 1024 * 1024, "decompression used far more memory than the limit")

    def test_bomb_in_a_later_gzip_member_is_refused(self):
        body = gzip.compress(b"[]") + gzip_bomb(4 * 1024 * 1024)
        with self.assertRaises(fn.WebRequestError):
            fn.decompressLimited(body, "gzip", limit=1024 * 1024)


def _fake_response(body, encoding):
    response = MagicMock()
    response.getcode.return_value = 200
    response.read.side_effect = lambda n=-1: body if n is None or n < 0 else body[:n]
    response.headers = {"Content-Type": "application/json; charset=utf-8",
                        "Content-Encoding": encoding}
    response.__enter__.return_value = response
    return response


class TestDataRequestLimit(unittest.TestCase):

    def call(self, body, encoding):
        with patch("tradingeconomics.functions.urlopen", return_value=_fake_response(body, encoding)):
            return fn.dataRequest("/markets/commodities", "raw")

    def test_normal_gzip_response_works(self):
        self.assertEqual(self.call(gzip.compress(SAMPLE), "gzip"), json.loads(SAMPLE))

    def test_normal_deflate_response_works(self):
        self.assertEqual(self.call(zlib.compress(SAMPLE), "deflate"), json.loads(SAMPLE))

    def test_uncompressed_response_works(self):
        self.assertEqual(self.call(SAMPLE, ""), json.loads(SAMPLE))

    def test_bomb_gives_a_clear_error(self):
        with patch.object(fn, "MAX_RESPONSE_BYTES", 1024 * 1024):
            with self.assertRaises(fn.WebRequestError) as cm:
                self.call(gzip_bomb(16 * 1024 * 1024), "gzip")
        self.assertIn("larger than 1 MB", str(cm.exception))
        self.assertNotIn("Unexpected error", str(cm.exception))

    def test_oversized_uncompressed_body_is_refused(self):
        with patch.object(fn, "MAX_RESPONSE_BYTES", 1000):
            with self.assertRaises(fn.WebRequestError) as cm:
                self.call(b"x" * 5000, "")
        self.assertIn("larger than", str(cm.exception))

    def test_corrupt_gzip_still_raises_web_request_error(self):
        with self.assertRaises(fn.WebRequestError):
            self.call(b"not really gzip", "gzip")


class TestBombFromRealServer(unittest.TestCase):
    """End to end: a local HTTP server sends a gzip bomb to dataRequest."""

    BOMB = gzip_bomb(64 * 1024 * 1024)

    @classmethod
    def setUpClass(cls):
        bomb = cls.BOMB

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(bomb)))
                self.end_headers()
                self.wfile.write(bomb)

            def log_message(self, *args):
                pass

        cls.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_bomb_is_refused_with_little_memory(self):
        url = "http://127.0.0.1:%d/bomb" % self.server.server_port
        saved = glob.apikey
        glob.apikey = ""
        tracemalloc.start()
        try:
            # urlopen caches a global opener (with the trust store loaded on
            # Python 3.12+); keep it from leaking into other tests.
            with patch.object(fn, "MAX_RESPONSE_BYTES", 2 * 1024 * 1024), \
                    patch.object(urllib.request, "_opener", None):
                with self.assertRaises(fn.WebRequestError) as cm:
                    fn.dataRequest(url, "raw")
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
            glob.apikey = saved
        self.assertIn("larger than 2 MB", str(cm.exception))
        self.assertLess(peak, 16 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
