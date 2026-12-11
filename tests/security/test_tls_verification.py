"""
Regression tests for TLS certificate verification.

Earlier versions replaced Python's process-wide default HTTPS context with an
unverified one and opened the stream with ssl.CERT_NONE, so the API key could
be sent to any server presenting any certificate. These tests start a local
HTTPS server with a self-signed certificate (an impostor) and check that the
SDK refuses to talk to it, and that it talks to it once the certificate is
explicitly trusted.
"""

import http.server
import os
import pathlib
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import warnings
from unittest.mock import MagicMock, patch

import tradingeconomics as te
from tradingeconomics import functions as fn
from tradingeconomics import glob
from tradingeconomics import stream

FAKE_KEY = "TESTKEY:TESTSECRET"
PACKAGE_DIR = pathlib.Path(fn.__file__).resolve().parent


_OPENSSL_CONFIG = """\
[req]
distinguished_name = dn
x509_extensions = v3
prompt = no
[dn]
CN = 127.0.0.1
[v3]
basicConstraints = critical, CA:TRUE
keyUsage = critical, digitalSignature, keyEncipherment, keyCertSign
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
subjectAltName = IP:127.0.0.1, DNS:localhost
"""


def _find_openssl():
    """The openssl CLI: on PATH, or where Git for Windows or conda install it."""
    found = shutil.which("openssl")
    if found:
        return found
    candidates = [
        os.path.join(sys.prefix, "Library", "bin", "openssl.exe"),  # conda
        os.path.join(sys.base_prefix, "Library", "bin", "openssl.exe"),
    ]
    for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432")):
        if root:
            candidates.append(os.path.join(root, "Git", "usr", "bin", "openssl.exe"))
            candidates.append(os.path.join(root, "Git", "mingw64", "bin", "openssl.exe"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def _cert_with_openssl(openssl, cert, key, directory):
    # A config file instead of -addext, so this works with both OpenSSL and
    # LibreSSL (macOS). The extensions satisfy Python 3.13+ strict checks.
    config = os.path.join(directory, "openssl.cnf")
    with open(config, "w") as f:
        f.write(_OPENSSL_CONFIG)
    subprocess.run(
        [
            openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", key, "-out", cert, "-days", "2", "-config", config,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )


def _cert_with_cryptography(cert, key):
    # Same certificate as _OPENSSL_CONFIG, built with the cryptography package.
    import datetime
    import ipaddress
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    ski = x509.SubjectKeyIdentifier.from_public_key(private_key.public_key())
    now = datetime.datetime.now(datetime.timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=2))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False,
                key_encipherment=True, data_encipherment=False,
                key_agreement=False, key_cert_sign=True, crl_sign=False,
                encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(ski, critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ski),
            critical=False,
        )
        .add_extension(
            x509.SubjectAlternativeName([
                x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                x509.DNSName("localhost"),
            ]),
            critical=False,
        )
        .sign(private_key, hashes.SHA256())
    )
    with open(key, "wb") as f:
        f.write(private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        ))
    with open(cert, "wb") as f:
        f.write(certificate.public_bytes(serialization.Encoding.PEM))


def _make_self_signed_cert(directory):
    """
    Create a self-signed certificate for 127.0.0.1.

    Uses the openssl CLI if it can be found, otherwise the cryptography
    package. Returns None if neither is available.
    """
    cert = os.path.join(directory, "cert.pem")
    key = os.path.join(directory, "key.pem")
    openssl = _find_openssl()
    if openssl:
        _cert_with_openssl(openssl, cert, key, directory)
        return cert, key
    try:
        _cert_with_cryptography(cert, key)
    except ImportError:
        return None
    return cert, key


class _RecordingHandler(http.server.BaseHTTPRequestHandler):
    """Records every request that gets past the TLS handshake."""

    def do_GET(self):
        self.server.received.append(
            (self.path, self.headers.get("Authorization"))
        )
        body = b'[{"Country":"United States","Category":"GDP"}]'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TLSServerTestCase(unittest.TestCase):
    """Starts a local HTTPS server with a self-signed (untrusted) certificate."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        made = _make_self_signed_cert(cls.tmp)
        if made is None:
            # Fail, never skip: a skipped security test looks like a pass.
            raise RuntimeError(
                "The TLS tests need the openssl command or the 'cryptography' "
                "package to create a test certificate. Install Git for Windows "
                "or run: pip install cryptography"
            )
        cls.cert, cls.key = made

        cls.server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), _RecordingHandler
        )
        cls.server.received = []
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cls.cert, cls.key)
        cls.server.socket = ctx.wrap_socket(cls.server.socket, server_side=True)
        cls.port = cls.server.server_address[1]
        cls.base_url = "https://127.0.0.1:%d" % cls.port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.server.received.clear()
        patchers = [
            patch.object(glob, "API_BASE_URL", self.base_url),
            patch.object(glob, "apikey", FAKE_KEY),
        ]
        for p in patchers:
            p.start()
            self.addCleanup(p.stop)

    def assert_nothing_received(self):
        self.assertEqual(
            self.server.received, [],
            "the untrusted server received a request (and the API key)",
        )


class TestUntrustedServerIsRefused(TLSServerTestCase):

    def test_request_is_refused_and_key_is_not_sent(self):
        with self.assertRaises(fn.WebRequestError) as cm:
            te.getIndicatorData(country="United States", output_type="raw")
        self.assertIn("TLS certificate verification failed", str(cm.exception))
        self.assert_nothing_received()

    def test_error_message_does_not_contain_key_in_url(self):
        # getMarketsIntradayByInterval used to put the key in the query string.
        with self.assertRaises(fn.WebRequestError) as cm:
            te.getMarketsIntradayByInterval(
                symbol="CL1:COM", interval="1m",
                initDate="2024-01-01", endDate="2024-01-02",
            )
        self.assertIn("TLS certificate verification failed", str(cm.exception))
        self.assertNotIn("TESTSECRET", str(cm.exception))
        self.assert_nothing_received()

    def test_sdk_does_not_disable_verification_for_the_whole_process(self):
        original = ssl._create_default_https_context
        with self.assertRaises(fn.WebRequestError):
            te.getIndicatorData(country="United States", output_type="raw")
        self.assertIs(ssl._create_default_https_context, original)
        self.assertIs(ssl._create_default_https_context, ssl.create_default_context)
        # Unrelated urllib code in the same process must still verify.
        with self.assertRaises(urllib.error.URLError) as cm:
            urllib.request.urlopen(self.base_url + "/unrelated", timeout=10)
        self.assertIsInstance(cm.exception.reason, ssl.SSLCertVerificationError)
        self.assert_nothing_received()


class TestTrustedServerIsAccepted(TLSServerTestCase):
    """Once the certificate is trusted (SSL_CERT_FILE), requests go through."""

    def test_request_succeeds_when_certificate_is_trusted(self):
        with patch.dict(os.environ, {"SSL_CERT_FILE": self.cert}):
            result = te.getIndicatorData(country="United States", output_type="raw")
        self.assertEqual(result, [{"Country": "United States", "Category": "GDP"}])
        self.assertEqual(len(self.server.received), 1)
        self.assertEqual(self.server.received[0][1], FAKE_KEY)


class TestStreamVerifiesCertificates(TLSServerTestCase):

    def _sslopt_used_by_stream(self):
        with patch.object(stream.websocket, "WebSocketApp") as app:
            app.return_value = MagicMock()
            stream.start_socket(lambda *a: None)
        kwargs = app.return_value.run_forever.call_args.kwargs
        return kwargs.get("sslopt", {})

    def test_stream_requires_certificate(self):
        sslopt = self._sslopt_used_by_stream()
        self.assertEqual(sslopt.get("cert_reqs"), ssl.CERT_REQUIRED)
        self.assertNotEqual(sslopt.get("check_hostname"), False)

    def test_stream_options_refuse_untrusted_server(self):
        # Use the stream's real options against the impostor server.
        sslopt = self._sslopt_used_by_stream()
        url = "wss://127.0.0.1:%d/?client=%s" % (self.port, FAKE_KEY)
        with self.assertRaises(ssl.SSLCertVerificationError):
            stream.websocket.create_connection(url, sslopt=sslopt, timeout=10)
        self.assert_nothing_received()


class TestDeprecatedSetupSslContext(unittest.TestCase):

    def test_is_a_noop_with_deprecation_warning(self):
        original = ssl._create_default_https_context
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            fn.setup_ssl_context()
        self.assertTrue(any(issubclass(w.category, DeprecationWarning) for w in caught))
        self.assertIs(ssl._create_default_https_context, original)


class TestNoVerificationBypassInSource(unittest.TestCase):
    """Fails if code that disables certificate checks comes back."""

    FORBIDDEN = re.compile(
        r"CERT_NONE|_create_unverified_context|_create_default_https_context\s*="
        r"|check_hostname\s*=\s*False|verify\s*=\s*False|fn\.setup_ssl_context\(\)"
    )

    def test_package_source_has_no_bypass(self):
        offenders = []
        for path in sorted(PACKAGE_DIR.rglob("*.py")):
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if self.FORBIDDEN.search(line):
                    offenders.append("%s:%d: %s" % (path.name, lineno, line.strip()))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
