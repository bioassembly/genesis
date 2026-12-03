"""Unit tests for stdlib headless Chrome smoke checks (scripts/check_browser.py)."""

from __future__ import annotations

import io
import json
import os
import socket
import struct
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_browser as cb


def _server_ws_frame(payload: bytes, opcode: int = 0x1, fin: bool = True) -> bytes:
    """Build an unmasked server-to-client RFC 6455 frame for socketpair tests."""
    b1 = (0x80 if fin else 0x00) | (opcode & 0x0F)
    length = len(payload)
    if length < 126:
        header = bytes([b1, length])
    elif length < 65536:
        header = bytes([b1, 126]) + struct.pack("!H", length)
    else:
        header = bytes([b1, 127]) + struct.pack("!Q", length)
    return header + payload


def _decode_client_ws_frame(sock: socket.socket) -> tuple[int, bytes]:
    """Read and unmask one client-to-server RFC 6455 frame from a socket."""
    def recv_exact(n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise EOFError("socket closed")
            buf.extend(chunk)
        return bytes(buf)

    b1, b2 = recv_exact(2)
    opcode = b1 & 0x0F
    if not (b2 & 0x80):
        raise AssertionError("client WebSocket frame must be masked per RFC 6455")
    length = b2 & 0x7F
    if length == 126:
        (length,) = struct.unpack("!H", recv_exact(2))
    elif length == 127:
        (length,) = struct.unpack("!Q", recv_exact(8))
    mask = recv_exact(4)
    raw = recv_exact(length)
    return opcode, bytes(byte ^ mask[i & 3] for i, byte in enumerate(raw))


def _make_minimal_dist(root: Path, base: str = "/") -> Path:
    dist = root / "dist-web"
    (dist / "data").mkdir(parents=True, exist_ok=True)
    (dist / "search").mkdir(parents=True, exist_ok=True)
    (dist / "data/meta.json").write_text(json.dumps({"base": base, "version": "0.83.0"}), encoding="utf-8")
    (dist / "data/context.jsonld").write_text(json.dumps({"@context": {"@version": 1.1}}), encoding="utf-8")
    (dist / "data/registry.json").write_text(
        json.dumps([
            {"id": "GENELEM:0001", "name": "TATA box", "safety_flags": []},
            {"id": "GENELEM:0410", "name": "Flagged fixture", "safety_flags": ["annotation_only"]},
        ]),
        encoding="utf-8",
    )
    (dist / "index.html").write_text("<html><body>home</body></html>", encoding="utf-8")
    (dist / "search/index.html").write_text("<html><body>search</body></html>", encoding="utf-8")
    return dist


class CheckBrowserTests(unittest.TestCase):
    def test_base_and_route_url_normalization(self):
        self.assertEqual(cb.normalize_base("/"), "/")
        self.assertEqual(cb.normalize_base("/genesis/"), "/genesis")
        self.assertEqual(cb.route_url("http://127.0.0.1:8000", "/", "/"), "http://127.0.0.1:8000/")
        self.assertEqual(cb.route_url("http://127.0.0.1:8000", "/", "/search"), "http://127.0.0.1:8000/search")
        self.assertEqual(cb.route_url("http://127.0.0.1:8000", "/genesis", "/"), "http://127.0.0.1:8000/genesis/")
        self.assertEqual(
            cb.route_url("http://127.0.0.1:8000", "/genesis", "/element/GENELEM_0001"),
            "http://127.0.0.1:8000/genesis/element/GENELEM_0001",
        )

    def test_resolve_dist_file_enforces_base_prefix_and_traversal_guard(self):
        with tempfile.TemporaryDirectory() as td:
            dist = _make_minimal_dist(Path(td), base="/genesis").resolve()
            self.assertEqual(cb.resolve_dist_file(dist, "/genesis", "/genesis/"), dist)
            self.assertEqual(
                cb.resolve_dist_file(dist, "/genesis", "/genesis/data/meta.json?v=0.83.0"),
                dist / "data/meta.json",
            )
            self.assertIsNone(cb.resolve_dist_file(dist, "/genesis", "/data/meta.json"))
            self.assertIsNone(cb.resolve_dist_file(dist, "/genesis", "/genesis-other/index.html"))
            self.assertEqual(cb.resolve_dist_file(dist, "/", "/../../etc/passwd"), dist / "etc/passwd")

    def test_serve_dist_serves_project_base_and_tracks_outside_base_404(self):
        with tempfile.TemporaryDirectory() as td:
            dist = _make_minimal_dist(Path(td), base="/genesis")
            with cb.serve_dist(dist, "/genesis") as (server, origin):
                with urllib.request.urlopen(f"{origin}/genesis/", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("home", resp.read().decode("utf-8"))
                with urllib.request.urlopen(f"{origin}/genesis/search", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("search", resp.read().decode("utf-8"))
                with urllib.request.urlopen(f"{origin}/genesis/data/context.jsonld", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("application/ld+json", resp.headers.get("Content-Type", ""))
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{origin}/data/meta.json", timeout=5)
                self.assertEqual(ctx.exception.code, 404)
                http_errors = server.drain_http_errors()
                self.assertIn((404, "/data/meta.json"), http_errors)

    def test_build_routes_selects_deterministic_safety_flagged_record(self):
        registry = [
            {"id": "GENELEM:0428", "safety_flags": ["annotation_only"]},
            {"id": "GENELEM:0001", "safety_flags": []},
            {"id": "GENELEM:0410", "safety_flags": ["annotation_only"]},
        ]
        routes, flagged_slug = cb.build_routes(registry)
        self.assertEqual(flagged_slug, "GENELEM_0410")
        self.assertEqual(
            routes,
            [
                "/",
                "/search",
                "/tools",
                "/downloads",
                "/stats",
                "/about",
                "/element/GENELEM_0001",
                "/element/GENELEM_0410",
            ],
        )
        with self.assertRaises(ValueError):
            cb.build_routes([{"id": "GENELEM:0001", "safety_flags": []}])

    def test_missing_chrome_fails_cleanly_or_skips_when_requested(self):
        with tempfile.TemporaryDirectory() as td:
            dist = _make_minimal_dist(Path(td), base="/")
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("CHROME_BIN", None)
                with mock.patch.object(cb.shutil, "which", return_value=None), mock.patch.object(
                    cb.Path, "is_file", autospec=True,
                    side_effect=lambda p: False if str(p) == cb.MACOS_CHROME_PATH else Path.exists(p),
                ):
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        rc = cb.main(["--dist", str(dist)])
                    self.assertEqual(rc, 1)
                    self.assertIn("--skip-if-missing", buf.getvalue())

                    buf_skip = io.StringIO()
                    with redirect_stdout(buf_skip):
                        rc_skip = cb.main(["--dist", str(dist), "--skip-if-missing"])
                    self.assertEqual(rc_skip, 0)
                    self.assertTrue(buf_skip.getvalue().startswith("SKIP:"))

                    buf_json = io.StringIO()
                    with redirect_stdout(buf_json):
                        rc_json = cb.main(["--dist", str(dist), "--skip-if-missing", "--json"])
                    self.assertEqual(rc_json, 0)
                    payload = json.loads(buf_json.getvalue())
                    self.assertTrue(payload["ok"])
                    self.assertTrue(payload["skipped"])

                    # Explicit --chrome path pointing to a missing binary must still fail.
                    buf_explicit = io.StringIO()
                    with redirect_stdout(buf_explicit):
                        rc_explicit = cb.main([
                            "--dist", str(dist), "--chrome", "/no/such/chrome", "--skip-if-missing",
                        ])
                    self.assertEqual(rc_explicit, 1)
                    self.assertIn("not executable", buf_explicit.getvalue())

    def test_missing_dist_or_mismatched_base_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            missing_dist = Path(td) / "absent"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cb.main(["--dist", str(missing_dist)])
            self.assertEqual(rc, 1)
            self.assertIn("metadata missing", buf.getvalue())

            dist = _make_minimal_dist(Path(td), base="/genesis")
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cb.main(["--dist", str(dist), "--base", "/"])
            self.assertEqual(rc2, 1)
            self.assertIn("differs from expected base", buf2.getvalue())

    def test_websocket_framing_fragmentation_and_ping_pong(self):
        client_sock, peer_sock = socket.socketpair()
        try:
            ws = cb.MinimalWebSocket(client_sock)
            # Send both a short payload (<126 bytes) and an extended payload (>=126 bytes).
            ws.send_text("hello")
            opcode, data = _decode_client_ws_frame(peer_sock)
            self.assertEqual((opcode, data), (0x1, b"hello"))

            large_msg = "x" * 300
            ws.send_text(large_msg)
            opcode, data = _decode_client_ws_frame(peer_sock)
            self.assertEqual((opcode, data), (0x1, large_msg.encode("utf-8")))

            # Server sends fragment 1, interleaved ping, then final continuation fragment.
            peer_sock.sendall(
                _server_ws_frame(b'{"id":1,', opcode=0x1, fin=False)
                + _server_ws_frame(b"ping!", opcode=0x9, fin=True)
                + _server_ws_frame(b'"result":{"ok":true}}', opcode=0x0, fin=True)
            )
            received = ws.recv_text(timeout=2.0)
            self.assertEqual(json.loads(received), {"id": 1, "result": {"ok": True}})

            pong_op, pong_payload = _decode_client_ws_frame(peer_sock)
            self.assertEqual((pong_op, pong_payload), (0xA, b"ping!"))
        finally:
            client_sock.close()
            peer_sock.close()

    def test_collect_cdp_errors_filters_console_runtime_and_same_origin_network(self):
        origin = "http://127.0.0.1:41234"
        events = [
            {
                "method": "Network.requestWillBeSent",
                "params": {"requestId": "r1", "request": {"url": f"{origin}/style.css"}},
            },
            {
                "method": "Network.requestWillBeSent",
                "params": {"requestId": "r2", "request": {"url": f"{origin}/cancelled.js"}},
            },
            {
                "method": "Network.requestWillBeSent",
                "params": {"requestId": "r3", "request": {"url": "https://external.example/fail.js"}},
            },
            {
                "method": "Runtime.consoleAPICalled",
                "params": {"type": "log", "args": [{"value": "benign log"}]},
            },
            {
                "method": "Runtime.consoleAPICalled",
                "params": {"type": "error", "args": [{"value": "boom"}, {"value": 42}]},
            },
            {
                "method": "Runtime.exceptionThrown",
                "params": {
                    "exceptionDetails": {
                        "text": "Uncaught",
                        "url": f"{origin}/catalog-search.js",
                        "lineNumber": 12,
                        "exception": {"description": "TypeError: x is undefined\n  at foo"},
                    }
                },
            },
            {
                "method": "Log.entryAdded",
                "params": {"entry": {"level": "warning", "text": "ignore warning"}},
            },
            {
                "method": "Log.entryAdded",
                "params": {"entry": {"level": "error", "text": "CSP blocked", "url": f"{origin}/"}},
            },
            {
                "method": "Network.responseReceived",
                "params": {"response": {"url": f"{origin}/ok.js", "status": 200}},
            },
            {
                "method": "Network.responseReceived",
                "params": {"response": {"url": f"{origin}/missing.js", "status": 404}},
            },
            {
                "method": "Network.responseReceived",
                "params": {"response": {"url": "https://external.example/404", "status": 404}},
            },
            {
                "method": "Network.loadingFailed",
                "params": {"requestId": "r1", "errorText": "net::ERR_FAILED", "canceled": False},
            },
            {
                "method": "Network.loadingFailed",
                "params": {"requestId": "r2", "errorText": "net::ERR_ABORTED", "canceled": True},
            },
            {
                "method": "Network.loadingFailed",
                "params": {"requestId": "r3", "errorText": "net::ERR_NAME_NOT_RESOLVED", "canceled": False},
            },
        ]
        errs = cb.collect_cdp_errors(events, origin)
        self.assertEqual(len(errs), 5, errs)
        self.assertTrue(any("console error: boom 42" == e for e in errs), errs)
        self.assertTrue(any("runtime exception: TypeError: x is undefined" in e for e in errs), errs)
        self.assertTrue(any("browser log error: CSP blocked" in e for e in errs), errs)
        self.assertTrue(any(f"HTTP 404 for {origin}/missing.js" == e for e in errs), errs)
        self.assertTrue(any(f"network failure (net::ERR_FAILED) for {origin}/style.css" == e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
