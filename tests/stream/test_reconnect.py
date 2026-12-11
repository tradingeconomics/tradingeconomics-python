"""
The stream reconnects in a loop when the connection drops, calls the user's
close callback, and stops on Ctrl+C.

Earlier versions reconnected by calling start_socket() from inside the close
callback (growing the stack on every reconnect), and that callback had the
wrong signature for websocket-client 1.x, so in practice the stream never
reconnected and the close callback never ran.
"""

import base64
import hashlib
import inspect
import os
import signal
import socket
import struct
import subprocess
import sys
import textwrap
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from tradingeconomics import glob, stream

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# A minimal WebSocket server (standard library only), also used by the
# subprocess tests below, so it is kept as source text.
SERVER_SOURCE = textwrap.dedent('''
    import base64, hashlib, socket, struct, threading, time

    class MiniWSServer:
        """For each connection: handshake, send one text message, wait
        `hold` seconds, then close."""
        GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

        def __init__(self, hold=0.0):
            self.hold = hold
            self.connections = 0
            self.sock = socket.socket()
            self.sock.bind(("127.0.0.1", 0))
            self.sock.listen(16)
            self.url = "ws://127.0.0.1:%d/" % self.sock.getsockname()[1]
            threading.Thread(target=self._serve, daemon=True).start()

        def _serve(self):
            while True:
                try:
                    conn, _ = self.sock.accept()
                except OSError:
                    return
                self.connections += 1
                threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

        def _handle(self, conn):
            try:
                req = b""
                while b"\\r\\n\\r\\n" not in req:
                    part = conn.recv(4096)
                    if not part:
                        return
                    req += part
                key = [l.split(b":", 1)[1].strip() for l in req.split(b"\\r\\n")
                       if l.lower().startswith(b"sec-websocket-key")][0]
                accept = base64.b64encode(hashlib.sha1(key + self.GUID).digest())
                conn.sendall(b"HTTP/1.1 101 Switching Protocols\\r\\nUpgrade: websocket\\r\\n"
                             b"Connection: Upgrade\\r\\nSec-WebSocket-Accept: " + accept + b"\\r\\n\\r\\n")
                msg = b'{"s":"EURUSD:CUR","price":1.08}'
                conn.sendall(bytes([0x81, len(msg)]) + msg)
                time.sleep(self.hold)
                conn.sendall(bytes([0x88, 2]) + struct.pack("!H", 1000))
                time.sleep(0.2)
            except OSError:
                pass
            finally:
                conn.close()

        def stop(self):
            self.sock.close()
''')
_ns = {}
exec(SERVER_SOURCE, _ns)
MiniWSServer = _ns["MiniWSServer"]


class StreamTestCase(unittest.TestCase):
    def setUp(self):
        self._saved = (stream.te_url, glob.apikey, stream.reconnect_timeout,
                       list(stream.function_to_restart), list(glob._event))
        glob.apikey = "TESTKEY:TESTSECRET"
        glob._event[:] = []
        stream.reconnect_timeout = 0.2

    def tearDown(self):
        (stream.te_url, glob.apikey, stream.reconnect_timeout,
         stream.function_to_restart[:], glob._event[:]) = self._saved
        stream._stop_requested.clear()


class TestReconnectsAgainstRealServer(StreamTestCase):

    def test_reconnects_calls_close_callback_and_keeps_a_flat_stack(self):
        server = MiniWSServer()
        stream.te_url = server.url
        messages, closes, depths = [], [], []

        real_on_open = stream.on_open

        def on_open(ws):
            depths.append(len(inspect.stack()))
            real_on_open(ws)

        with patch.object(stream, "on_open", on_open), patch("builtins.print"):
            t = threading.Thread(
                target=stream.run,
                args=(lambda ws, m: messages.append(m), lambda ws, m: closes.append(m)),
                daemon=True)
            t.start()
            deadline = time.time() + 15
            while server.connections < 5 and time.time() < deadline:
                time.sleep(0.05)
            time.sleep(0.3)
            still_running = t.is_alive()
            # Stop this test's stream: ask run() to stop, close the server so
            # the current connection ends, and wait for run() to return.
            stream._stop_requested.set()
            server.stop()
            t.join(10)
        self.assertFalse(t.is_alive(), "run() did not stop when asked")

        self.assertTrue(still_running, "run() returned instead of reconnecting")
        self.assertGreaterEqual(server.connections, 5, "the stream did not reconnect")
        self.assertGreaterEqual(len(messages), 5)
        self.assertGreaterEqual(len(closes), 4, "the close callback was not called")
        self.assertEqual(closes[0], '{"msg": "CLOSING"}')
        # Reconnecting must not nest calls: the stack depth stays the same.
        self.assertEqual(len(set(depths)), 1, f"stack depth changed across reconnects: {depths}")


class TestRunLoop(StreamTestCase):
    """run()'s loop with the connection mocked out."""

    def run_with(self, run_forever):
        app = MagicMock()
        app.return_value.run_forever.side_effect = run_forever
        with patch.object(stream.websocket, "WebSocketApp", app), \
                patch.object(stream, "sleep") as sleep, patch("builtins.print"):
            done = threading.Event()
            threading.Thread(target=lambda: (stream.run(lambda *a: None), done.set()),
                             daemon=True).start()
            finished = done.wait(5)
        return finished, app.return_value.run_forever.call_count, sleep

    def test_ctrl_c_reported_through_on_error_stops_the_loop(self):
        # How websocket-client reports Ctrl+C: on_error(ws, KeyboardInterrupt()).
        def run_forever(**kw):
            stream.on_error(None, KeyboardInterrupt())
            return False
        finished, calls, sleep = self.run_with(run_forever)
        self.assertTrue(finished, "run() kept reconnecting after Ctrl+C")
        self.assertEqual(calls, 1)
        sleep.assert_not_called()

    def test_ctrl_c_raised_from_the_connection_stops_the_loop(self):
        def run_forever(**kw):
            raise KeyboardInterrupt
        finished, calls, _ = self.run_with(run_forever)
        self.assertTrue(finished)
        self.assertEqual(calls, 1)

    def test_ctrl_c_while_waiting_to_reconnect_stops_the_loop(self):
        app = MagicMock()
        with patch.object(stream.websocket, "WebSocketApp", app), \
                patch.object(stream, "sleep", side_effect=KeyboardInterrupt), \
                patch("builtins.print"):
            stream.run(lambda *a: None)  # returns instead of raising
        self.assertEqual(app.return_value.run_forever.call_count, 1)

    def test_on_error_does_not_print_ctrl_c(self):
        with patch("builtins.print") as p:
            stream.on_error(None, KeyboardInterrupt())
        p.assert_not_called()

    def test_close_callback_accepts_websocket_client_1x_arguments(self):
        closes = []
        with patch.object(stream.websocket, "WebSocketApp") as app:
            stream.start_socket(lambda *a: None, lambda ws, m: closes.append(m))
        on_close = app.call_args.kwargs["on_close"]
        on_close("ws", 1000, "bye")   # websocket-client 1.x
        on_close("ws")                # older form
        time.sleep(0.2)
        self.assertEqual(closes, ['{"msg": "CLOSING"}'] * 2)


@unittest.skipUnless(hasattr(signal, "CTRL_BREAK_EVENT") or os.name == "posix",
                     "needs a way to interrupt a child process")
class TestRealInterrupt(unittest.TestCase):
    """Interrupt a real streaming process, as Ctrl+C would."""

    CHILD = SERVER_SOURCE + textwrap.dedent('''
        import os, signal, sys, threading
        sys.path.insert(0, __ROOT__)
        if hasattr(signal, "SIGBREAK"):   # Windows: make Ctrl+Break act like Ctrl+C
            signal.signal(signal.SIGBREAK, signal.default_int_handler)
        import tradingeconomics as te
        from tradingeconomics import stream, glob
        server = MiniWSServer(hold=__HOLD__)
        stream.te_url = server.url
        glob.apikey = "TESTKEY:TESTSECRET"
        stream.reconnect_timeout = __TIMEOUT__
        def on_message(ws, m):
            print("MESSAGE", flush=True)
        te.run(on_message)
        print("RUN RETURNED connections=%d" % server.connections, flush=True)
    ''')

    def interrupt_child(self, hold, timeout, wait_for, after):
        code = (self.CHILD.replace("__ROOT__", repr(REPO_ROOT))
                .replace("__HOLD__", repr(hold)).replace("__TIMEOUT__", repr(timeout)))
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        # -u: unbuffered, so every line the child prints reaches us at once.
        child = subprocess.Popen([sys.executable, "-u", "-c", code], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, **kwargs)
        lines = []
        seen = threading.Event()

        def reader():  # a thread, so a silent child can never block the test
            for line in child.stdout:
                lines.append(line.strip())
                if wait_for in line:
                    seen.set()

        reader_thread = threading.Thread(target=reader, daemon=True)
        reader_thread.start()
        try:
            self.assertTrue(seen.wait(20), f"child never printed {wait_for!r}: {lines}")
            time.sleep(after)
            child.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGINT)
            child.wait(timeout=15)
            reader_thread.join(5)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
        return child.returncode, lines

    def test_interrupt_while_connected_stops_streaming(self):
        rc, lines = self.interrupt_child(hold=30, timeout=0.2, wait_for="MESSAGE", after=0.5)
        self.assertIn("RUN RETURNED connections=1", lines, lines)
        self.assertEqual(rc, 0, lines)

    @unittest.skipIf(os.name == "nt",
                     "Windows: a test can only send Ctrl+Break to a child process, and "
                     "time.sleep wakes for Ctrl+C but not Ctrl+Break. Covered by "
                     "TestRunLoop with a mocked interrupt, and runs on Linux CI.")
    def test_interrupt_while_waiting_to_reconnect_stops_streaming(self):
        rc, lines = self.interrupt_child(hold=0, timeout=30, wait_for="reconnect in", after=0.5)
        self.assertIn("RUN RETURNED connections=1", lines, lines)
        self.assertEqual(rc, 0, lines)


if __name__ == "__main__":
    unittest.main()
