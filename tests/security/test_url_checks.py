"""
Tests for the checks on where the API key is sent.

The API base URL and stream URL can be changed (TE_API_BASE_URL,
TE_STREAM_URL, or glob in code), and dataRequest accepts full URLs. The key
must only ever travel encrypted, and an unexpected host must be flagged.
"""

import json
import os
import subprocess
import sys
import unittest
import warnings
from unittest.mock import MagicMock, patch

from tradingeconomics import functions as fn
from tradingeconomics import glob
from tradingeconomics import stream

FAKE_KEY = "TESTKEY:TESTSECRET"


def _fake_response():
    response = MagicMock()
    response.getcode.return_value = 200
    response.read.return_value = json.dumps([{"ok": True}]).encode()
    response.headers = {"Content-Type": "application/json"}
    response.__enter__.return_value = response
    return response


class URLCheckTestCase(unittest.TestCase):
    def setUp(self):
        self._saved_key = glob.apikey
        glob.apikey = FAKE_KEY
        fn._warned_hosts.clear()

    def tearDown(self):
        glob.apikey = self._saved_key
        fn._warned_hosts.clear()

    def request(self, base_url, path="/markets/commodities"):
        """Call dataRequest with the given base URL; return (result, urlopen mock, warnings)."""
        with patch.object(glob, "API_BASE_URL", base_url), \
                patch("tradingeconomics.functions.urlopen", return_value=_fake_response()) as urlopen, \
                warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = fn.dataRequest(path, "raw")
        return result, urlopen, [w for w in caught if issubclass(w.category, UserWarning)]

    def assert_refused(self, base_url, path="/markets/commodities"):
        with patch.object(glob, "API_BASE_URL", base_url), \
                patch("tradingeconomics.functions.urlopen") as urlopen:
            with self.assertRaises(fn.WebRequestError) as cm:
                fn.dataRequest(path, "raw")
        urlopen.assert_not_called()  # nothing was sent
        self.assertIn("Refusing", str(cm.exception))
        self.assertNotIn("TESTSECRET", str(cm.exception))


class TestApiScheme(URLCheckTestCase):

    def test_default_https_url_works_without_warning(self):
        result, urlopen, caught = self.request("https://api.tradingeconomics.com")
        self.assertEqual(result, [{"ok": True}])
        urlopen.assert_called_once()
        self.assertEqual(caught, [])

    def test_plain_http_to_remote_host_is_refused(self):
        self.assert_refused("http://api.tradingeconomics.com")

    def test_scheme_check_is_case_insensitive(self):
        self.assert_refused("HTTP://api.tradingeconomics.com")
        result, _, _ = self.request("HTTPS://api.tradingeconomics.com")
        self.assertEqual(result, [{"ok": True}])

    def test_other_schemes_are_refused(self):
        self.assert_refused("ftp://api.tradingeconomics.com")

    def test_full_http_url_passed_to_dataRequest_is_refused(self):
        with patch("tradingeconomics.functions.urlopen") as urlopen:
            with self.assertRaises(fn.WebRequestError):
                fn.dataRequest("http://api.tradingeconomics.com/markets/commodities", "raw")
        urlopen.assert_not_called()

    def test_plain_http_to_localhost_is_allowed(self):
        for base in ("http://localhost:8080", "http://127.0.0.1:8080", "http://[::1]:8080"):
            with self.subTest(base=base):
                result, urlopen, caught = self.request(base)
                self.assertEqual(result, [{"ok": True}])
                urlopen.assert_called_once()
                self.assertEqual(caught, [])  # local servers are not flagged

    def test_check_applies_without_an_api_key(self):
        glob.apikey = ""
        self.assert_refused("http://api.tradingeconomics.com")


class TestApiHostWarning(URLCheckTestCase):

    def test_subdomains_of_tradingeconomics_are_trusted(self):
        for base in ("https://tradingeconomics.com", "https://api.tradingeconomics.com",
                     "https://staging.api.tradingeconomics.com"):
            with self.subTest(base=base):
                _, _, caught = self.request(base)
                self.assertEqual(caught, [])

    def test_other_host_warns_but_is_not_blocked(self):
        result, urlopen, caught = self.request("https://proxy.example.com")
        self.assertEqual(result, [{"ok": True}])
        urlopen.assert_called_once()
        self.assertEqual(len(caught), 1)
        self.assertIn("proxy.example.com", str(caught[0].message))
        self.assertNotIn("TESTSECRET", str(caught[0].message))

    def test_warning_is_given_once_per_host(self):
        _, _, first = self.request("https://proxy.example.com")
        _, _, second = self.request("https://proxy.example.com")
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])

    def test_lookalike_hosts_are_not_trusted(self):
        for base in ("https://eviltradingeconomics.com",
                     "https://tradingeconomics.com.evil.example",
                     "https://api.tradingeconomics.com@evil.example"):
            with self.subTest(base=base):
                fn._warned_hosts.clear()
                _, _, caught = self.request(base)
                self.assertEqual(len(caught), 1, base)


class TestStreamScheme(URLCheckTestCase):

    def start(self, url):
        with patch.object(stream, "te_url", url), \
                patch.object(stream.websocket, "WebSocketApp") as app:
            stream.start_socket(lambda ws, msg: None)
        return app

    def test_default_wss_url_connects(self):
        app = self.start("wss://stream.tradingeconomics.com")
        app.assert_called_once()

    def test_plain_ws_to_remote_host_is_refused(self):
        with patch.object(stream.websocket, "WebSocketApp") as app:
            with patch.object(stream, "te_url", "ws://stream.tradingeconomics.com"):
                with self.assertRaises(fn.WebRequestError):
                    stream.start_socket(lambda ws, msg: None)
        app.assert_not_called()  # no connection, so the key was not sent

    def test_plain_ws_to_localhost_is_allowed(self):
        app = self.start("ws://127.0.0.1:9000")
        app.assert_called_once()


class TestEnvironmentVariables(unittest.TestCase):
    """The environment variables are read at import, so check them in a fresh process."""

    def run_python(self, code, **env):
        full_env = dict(os.environ, **env)
        full_env.pop("apikey", None)
        return subprocess.run(
            [sys.executable, "-c", code], env=full_env,
            capture_output=True, text=True, timeout=60,
            cwd=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        )

    def test_http_base_url_from_environment_is_refused(self):
        code = (
            "import tradingeconomics as te\n"
            "te.login('TESTKEY:TESTSECRET')\n"
            "try:\n"
            "    te.getMarketsData(marketsField='commodities')\n"
            "except te.WebRequestError as e:\n"
            "    print('REFUSED' if 'Refusing' in str(e) else 'OTHER: ' + str(e))\n"
        )
        result = self.run_python(code, TE_API_BASE_URL="http://api.tradingeconomics.com")
        self.assertIn("REFUSED", result.stdout, result.stderr)


if __name__ == "__main__":
    unittest.main()
