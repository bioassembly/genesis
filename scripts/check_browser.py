#!/usr/bin/env python3
"""Deterministic headless Chrome smoke checks for the built GENESIS static site.

Python 3.10+ standard library only. Serves dist-web/ locally at its built base
path (/ or /genesis) and drives a local Chrome/Chromium instance over the
Chrome DevTools Protocol (CDP) across desktop and mobile viewports to verify
zero JavaScript console/runtime errors, zero broken local asset requests, and
basic page/interactive rendering.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import posixpath
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from catalog import ROOT

DEFAULT_CHROME_BINARIES = (
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
)
MACOS_CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

VIEWPORTS = (
    {"name": "desktop", "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False},
    {"name": "mobile", "width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True},
)

BASE_ROUTES = (
    "/",
    "/search",
    "/tools",
    "/downloads",
    "/stats",
    "/about",
    "/element/GENELEM_0001",
)

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def normalize_base(base: str) -> str:
    cleaned = "/" + base.strip("/")
    return "/" if cleaned == "/" else cleaned


def route_url(origin: str, base: str, route: str) -> str:
    prefix = "" if base == "/" else base
    if route == "/":
        return f"{origin}{prefix}/"
    return f"{origin}{prefix}{route}"


def find_chrome(explicit: str | None = None) -> tuple[str | None, str | None]:
    """Return (executable_path, error_message) for Chrome/Chromium discovery."""
    candidate = explicit or os.environ.get("CHROME_BIN")
    if candidate:
        resolved = shutil.which(candidate)
        if resolved:
            return resolved, None
        path = Path(candidate)
        if path.is_file() and os.access(path, os.X_OK):
            return str(path.resolve()), None
        return None, f"Specified Chrome binary is not executable: {candidate}"

    for name in DEFAULT_CHROME_BINARIES:
        found = shutil.which(name)
        if found:
            return found, None
    mac_path = Path(MACOS_CHROME_PATH)
    if mac_path.is_file() and os.access(mac_path, os.X_OK):
        return str(mac_path), None
    searched = ", ".join(DEFAULT_CHROME_BINARIES)
    return (
        None,
        f"No Chrome/Chromium binary found (searched: {searched}). "
        "Set --chrome PATH or CHROME_BIN, or pass --skip-if-missing to skip browser checks.",
    )


def select_safety_flagged_slug(registry: list[dict]) -> str | None:
    """Return the first deterministic public slug for a safety-flagged record."""
    flagged_ids = sorted(
        str(row["id"])
        for row in registry
        if isinstance(row, dict) and row.get("id") and row.get("safety_flags")
    )
    if not flagged_ids:
        return None
    return flagged_ids[0].replace(":", "_")


def build_routes(registry: list[dict]) -> tuple[list[str], str]:
    """Build the ordered route list including a live safety-flagged record."""
    flagged_slug = select_safety_flagged_slug(registry)
    if not flagged_slug:
        raise ValueError("No safety-flagged record found in built dist-web/data/registry.json")
    return [*BASE_ROUTES, f"/element/{flagged_slug}"], flagged_slug


def resolve_dist_file(dist: Path, base: str, raw_path: str) -> Path | None:
    """Resolve an HTTP request path against dist-web/ honoring the base prefix."""
    req_path = unquote(urlsplit(raw_path).path)
    if base != "/":
        if req_path == base:
            rel = ""
        elif req_path.startswith(base + "/"):
            rel = req_path[len(base):].lstrip("/")
        else:
            return None
    else:
        rel = req_path.lstrip("/")

    parts = [part for part in posixpath.normpath("/" + rel).split("/") if part]
    if any(part in {".", ".."} for part in parts):
        return None
    candidate = (dist.joinpath(*parts)).resolve()
    if not candidate.is_relative_to(dist):
        return None
    return candidate


class _StaticSiteServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, dist: Path, base: str):
        self.dist = dist.resolve()
        self.base = normalize_base(base)
        self.http_errors: list[tuple[int, str]] = []
        self._lock = threading.Lock()
        super().__init__(("127.0.0.1", 0), _StaticSiteHandler)

    def record_http_error(self, status: int, path: str) -> None:
        with self._lock:
            self.http_errors.append((status, path))

    def drain_http_errors(self) -> list[tuple[int, str]]:
        with self._lock:
            items = list(self.http_errors)
            self.http_errors.clear()
            return items


class _StaticSiteHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".jsonld": "application/ld+json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".txt": "text/plain; charset=utf-8",
        ".xml": "application/xml; charset=utf-8",
    }

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def send_response(self, code: int, message: str | None = None) -> None:
        if code >= 400:
            self.server.record_http_error(code, self.path)
        super().send_response(code, message)

    def translate_path(self, path: str) -> str:
        resolved = resolve_dist_file(self.server.dist, self.server.base, path)
        if resolved is None:
            return str(self.server.dist / "__genesis_outside_base_404__")
        return str(resolved)


@contextmanager
def serve_dist(dist: Path, base: str):
    server = _StaticSiteServer(dist, base)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        yield server, f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def encode_ws_frame(payload: bytes, opcode: int = 0x1, mask_key: bytes | None = None) -> bytes:
    """Encode one masked client-to-server RFC 6455 WebSocket frame."""
    key = mask_key if mask_key is not None else os.urandom(4)
    length = len(payload)
    header = bytearray([0x80 | (opcode & 0x0F)])
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(key)
    masked = bytes(byte ^ key[i & 3] for i, byte in enumerate(payload))
    return bytes(header) + masked


class MinimalWebSocket:
    """Minimal RFC 6455 text WebSocket client over loopback TCP (stdlib only)."""

    def __init__(self, sock: socket.socket, initial_buf: bytes = b""):
        self.sock = sock
        self._buf = bytearray(initial_buf)

    @classmethod
    def connect(cls, ws_url: str, timeout: float = 10.0) -> "MinimalWebSocket":
        parsed = urlsplit(ws_url)
        if parsed.scheme != "ws":
            raise ValueError(f"Unsupported WebSocket scheme: {ws_url}")
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"

        sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        ).encode("ascii")
        sock.sendall(request)

        raw = bytearray()
        while b"\r\n\r\n" not in raw:
            chunk = sock.recv(4096)
            if not chunk:
                sock.close()
                raise ConnectionError("WebSocket handshake closed before response headers")
            raw.extend(chunk)
        header_end = raw.index(b"\r\n\r\n")
        header_text = raw[:header_end].decode("latin-1")
        remainder = bytes(raw[header_end + 4:])

        lines = header_text.split("\r\n")
        if not lines or "101" not in lines[0]:
            sock.close()
            raise ConnectionError(f"WebSocket upgrade failed: {lines[0] if lines else 'empty'}")
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        expected = base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")
        if headers.get("sec-websocket-accept") != expected:
            sock.close()
            raise ConnectionError("WebSocket handshake returned invalid Sec-WebSocket-Accept")
        return cls(sock, remainder)

    def _recv_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self.sock.recv(max(4096, n - len(self._buf)))
            if not chunk:
                raise EOFError("WebSocket connection closed")
            self._buf.extend(chunk)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def send_text(self, text: str) -> None:
        self.sock.sendall(encode_ws_frame(text.encode("utf-8"), opcode=0x1))

    def recv_text(self, timeout: float) -> str:
        self.sock.settimeout(timeout)
        fragments: list[bytes] = []
        while True:
            b1, b2 = self._recv_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                (length,) = struct.unpack("!H", self._recv_exact(2))
            elif length == 127:
                (length,) = struct.unpack("!Q", self._recv_exact(8))
            mask_key = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length)
            if mask_key is not None:
                payload = bytes(byte ^ mask_key[i & 3] for i, byte in enumerate(payload))

            if opcode == 0x9:  # ping -> respond with pong
                self.sock.sendall(encode_ws_frame(payload, opcode=0xA))
                continue
            if opcode == 0xA:  # pong
                continue
            if opcode == 0x8:  # close
                raise EOFError("WebSocket closed by peer")
            if opcode in (0x1, 0x2, 0x0):
                fragments.append(payload)
                if fin:
                    return b"".join(fragments).decode("utf-8")

    def close(self) -> None:
        try:
            self.sock.sendall(encode_ws_frame(b"", opcode=0x8))
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class CDPClient:
    """Thin Chrome DevTools Protocol JSON-RPC client over MinimalWebSocket."""

    def __init__(self, ws: MinimalWebSocket, default_timeout: float = 15.0):
        self.ws = ws
        self.default_timeout = default_timeout
        self._next_id = 1
        self.events: list[dict] = []

    def send(self, method: str, params: dict | None = None, timeout: float | None = None) -> dict:
        req_id = self._next_id
        self._next_id += 1
        self.ws.send_text(json.dumps({"id": req_id, "method": method, "params": params or {}}))
        deadline = time.monotonic() + (timeout or self.default_timeout)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Timed out waiting for CDP response to {method}")
            msg = json.loads(self.ws.recv_text(remaining))
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} failed: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def wait_for_event(self, method: str, start_idx: int, timeout: float) -> dict:
        for ev in self.events[start_idx:]:
            if ev.get("method") == method:
                return ev
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Timed out waiting for CDP event {method}")
            msg = json.loads(self.ws.recv_text(remaining))
            self.events.append(msg)
            if msg.get("method") == method:
                return msg

    def drain_events(self, wait_seconds: float = 0.15) -> None:
        deadline = time.monotonic() + wait_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            try:
                msg = json.loads(self.ws.recv_text(remaining))
            except (TimeoutError, socket.timeout):
                return
            self.events.append(msg)

    def evaluate(self, expression: str, await_promise: bool = True, timeout: float | None = None):
        result = self.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": await_promise,
                "returnByValue": True,
            },
            timeout=timeout,
        )
        if "exceptionDetails" in result:
            raise RuntimeError(f"Evaluation error: {format_exception(result['exceptionDetails'])}")
        return result.get("result", {}).get("value")

    def close(self) -> None:
        self.ws.close()


def format_exception(details: dict) -> str:
    exc = details.get("exception") or {}
    desc = exc.get("description") or details.get("text") or "Uncaught JavaScript exception"
    first_line = str(desc).splitlines()[0]
    url = details.get("url")
    line = details.get("lineNumber")
    if url:
        return f"{first_line} ({url}:{line})"
    return first_line


def format_console_args(args: list[dict]) -> str:
    parts = []
    for arg in args:
        if "value" in arg:
            parts.append(str(arg["value"]))
        elif "description" in arg:
            parts.append(str(arg["description"]).splitlines()[0])
        elif "type" in arg:
            parts.append(f"<{arg['type']}>")
    return " ".join(parts) or "console.error()"


def collect_cdp_errors(events: list[dict], origin: str) -> list[str]:
    """Extract JS exceptions, console/browser errors, and local HTTP/network failures."""
    errors: list[str] = []
    req_urls: dict[str, str] = {}

    for ev in events:
        method = ev.get("method")
        params = ev.get("params") or {}
        if method == "Network.requestWillBeSent":
            req_id = params.get("requestId")
            url = (params.get("request") or {}).get("url", "")
            if req_id and url:
                req_urls[req_id] = url
        elif method == "Runtime.exceptionThrown":
            details = params.get("exceptionDetails") or {}
            errors.append(f"runtime exception: {format_exception(details)}")
        elif method == "Runtime.consoleAPICalled":
            if params.get("type") == "error":
                msg = format_console_args(params.get("args") or [])
                errors.append(f"console error: {msg}")
        elif method == "Log.entryAdded":
            entry = params.get("entry") or {}
            if entry.get("level") == "error":
                text = entry.get("text") or "browser log error"
                url = entry.get("url") or ""
                suffix = f" ({url})" if url else ""
                errors.append(f"browser log error: {text}{suffix}")
        elif method == "Network.responseReceived":
            resp = params.get("response") or {}
            url = resp.get("url") or ""
            status = int(resp.get("status") or 0)
            if url.startswith(origin) and status >= 400:
                errors.append(f"HTTP {status} for {url}")
        elif method == "Network.loadingFailed":
            if params.get("canceled"):
                continue
            url = req_urls.get(params.get("requestId", ""), "")
            if url.startswith(origin):
                err_text = params.get("errorText") or "request failed"
                errors.append(f"network failure ({err_text}) for {url}")
    return errors


@contextmanager
def launch_chrome(chrome_bin: str, timeout: float = 15.0, no_sandbox: bool = False):
    """Launch a single headless Chrome instance and yield a connected page CDPClient."""
    with tempfile.TemporaryDirectory(prefix="genesis-chrome-", ignore_cleanup_errors=True) as td:
        user_data_dir = Path(td)
        cmd = [
            chrome_bin,
            "--headless",
            "--disable-gpu",
            "--disable-extensions",
            "--disable-component-extensions-with-background-pages",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-default-apps",
            "--disable-dev-shm-usage",
            "--metrics-recording-only",
            "--mute-audio",
            "--no-first-run",
            "--no-default-browser-check",
            "--remote-debugging-port=0",
            f"--user-data-dir={user_data_dir}",
            "about:blank",
        ]
        if no_sandbox:
            cmd.insert(2, "--no-sandbox")

        stderr_path = user_data_dir / "chrome-stderr.log"
        stderr_file = stderr_path.open("w+", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=stderr_file,
            start_new_session=True,
        )
        cdp: CDPClient | None = None
        try:
            port_file = user_data_dir / "DevToolsActivePort"
            deadline = time.monotonic() + timeout
            port: int | None = None
            while time.monotonic() < deadline and port is None:
                if proc.poll() is not None:
                    stderr_file.flush()
                    stderr_file.seek(0)
                    stderr_out = stderr_file.read().strip()
                    raise RuntimeError(
                        f"Headless Chrome exited early (code {proc.returncode}): {stderr_out[:400]}"
                    )
                if port_file.is_file():
                    try:
                        lines = port_file.read_text(encoding="utf-8").splitlines()
                        if len(lines) >= 2 and lines[0].strip().isdigit():
                            port = int(lines[0].strip())
                            break
                    except OSError:
                        pass
                time.sleep(0.05)
            if port is None:
                raise TimeoutError("Timed out waiting for Chrome DevToolsActivePort")
            ws_url = None
            while time.monotonic() < deadline and not ws_url:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as resp:
                        targets = json.loads(resp.read().decode("utf-8"))
                    for target in targets:
                        if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                            ws_url = target["webSocketDebuggerUrl"]
                            break
                except (urllib.error.URLError, OSError, json.JSONDecodeError):
                    pass
                if not ws_url:
                    time.sleep(0.05)
            if not ws_url:
                raise RuntimeError("Could not discover an inspectable Chrome page target")

            ws = MinimalWebSocket.connect(ws_url, timeout=timeout)
            cdp = CDPClient(ws, default_timeout=timeout)
            cdp.send("Page.enable")
            cdp.send("Runtime.enable")
            cdp.send("Log.enable")
            cdp.send("Network.enable")
            cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
            yield cdp
        finally:
            if cdp is not None:
                try:
                    cdp.send("Browser.close", timeout=2.0)
                except Exception:
                    pass
                cdp.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait(timeout=2)
            stderr_file.close()


def page_check_script(route: str, expected_root: str, flagged_slug: str, timeout_ms: int) -> str:
    """Return an async JS expression that verifies DOM integrity and key interactions."""
    cfg = json.dumps({
        "route": route,
        "expectedRoot": expected_root,
        "flaggedSlug": flagged_slug,
        "timeoutMs": timeout_ms,
    })
    return f"""(async () => {{
  const cfg = {cfg};
  const issues = [];
  const waitUntil = async (fn, label) => {{
    const end = Date.now() + cfg.timeoutMs;
    while (Date.now() < end) {{
      if (fn()) return true;
      await new Promise((r) => setTimeout(r, 40));
    }}
    issues.push('timed out waiting for ' + label);
    return false;
  }};

  const root = document.documentElement.dataset.siteRoot || '';
  if (root !== cfg.expectedRoot) {{
    issues.push('data-site-root mismatch: got ' + JSON.stringify(root) + ', expected ' + JSON.stringify(cfg.expectedRoot));
  }}
  if (!document.title || !document.title.includes('GENESIS')) {{
    issues.push('missing GENESIS document title: ' + JSON.stringify(document.title));
  }}
  const main = document.getElementById('main-content');
  const h1 = main ? main.querySelector('h1') : null;
  if (!main || !h1 || !h1.textContent.trim()) {{
    issues.push('missing #main-content or non-empty h1');
  }}
  if (document.styleSheets.length < 1) {{
    issues.push('expected at least one loaded stylesheet');
  }}

  if (cfg.route === '/') {{
    await waitUntil(() => Boolean(window.GENESIS_SEARCH), 'GENESIS_SEARCH helper');
    const countEl = document.getElementById('result-count');
    await waitUntil(
      () => countEl && /Showing \\d+ to \\d+ of \\d+/.test(countEl.textContent || ''),
      'home index hydration'
    );
    const q = document.getElementById('f-q');
    const tbody = document.querySelector('#results tbody');
    if (q && tbody) {{
      q.value = 'GENELEM:0001';
      q.dispatchEvent(new Event('input', {{ bubbles: true }}));
      if (!tbody.textContent.includes('GENELEM:0001')) {{
        issues.push('home search failed to filter for GENELEM:0001');
      }}
      q.value = '';
      q.dispatchEvent(new Event('input', {{ bubbles: true }}));
    }} else {{
      issues.push('missing #f-q or #results tbody');
    }}
  }} else if (cfg.route === '/search') {{
    await waitUntil(() => Boolean(window.GENESIS_SEARCH), 'GENESIS_SEARCH helper');
    const kind = document.getElementById('s-kind');
    const epistemic = document.getElementById('s-epistemic');
    const verif = document.getElementById('s-verif');
    const clearBtn = document.getElementById('s-clear');
    const tbody = document.querySelector('#s-els tbody');
    if (!kind || !epistemic || !verif || !clearBtn || !tbody) {{
      issues.push('missing search facet controls or #s-els tbody');
    }} else {{
      await waitUntil(() => tbody.querySelectorAll('tr').length > 0, 'search table rows');
      const initialCount = (document.getElementById('s-count') || {{}}).textContent || '';
      if (initialCount.includes('Search is unavailable')) {{
        issues.push('search index failed to load');
      }}
      kind.value = 'sequence_motif';
      kind.dispatchEvent(new Event('change', {{ bubbles: true }}));
      await waitUntil(
        () => tbody.textContent.includes('GENELEM:0001') && window.location.search.includes('kind=sequence_motif'),
        'record_kind facet filter'
      );
      clearBtn.click();
    }}
  }} else if (cfg.route === '/tools') {{
    const scanBtn = document.getElementById('t-run');
    const statusEl = document.getElementById('t-status');
    const outEl = document.getElementById('t-out');
    const compBtn = document.getElementById('c-run');
    const compOut = document.getElementById('c-out');
    if (!scanBtn || !statusEl || !outEl || !compBtn || !compOut) {{
      issues.push('missing sequence tool controls');
    }} else {{
      const end = Date.now() + cfg.timeoutMs;
      let scanned = false;
      while (Date.now() < end) {{
        scanBtn.click();
        if (/\\d+ motif\\(s\\) hit/.test(statusEl.textContent || '')) {{
          scanned = true;
          break;
        }}
        await new Promise((r) => setTimeout(r, 60));
      }}
      if (!scanned) {{
        issues.push('motif scanner did not produce hits: ' + (outEl.textContent || statusEl.textContent || ''));
      }}
      compBtn.click();
      if (!(compOut.textContent || '').includes('GC content')) {{
        issues.push('reverse complement analysis did not render GC content');
      }}
    }}
  }} else if (cfg.route === '/downloads') {{
    for (const id of ['compatibility', 'checksums', 'quickstart', 'dl-copy', 'dl-bibtex']) {{
      if (!document.getElementById(id)) issues.push('missing #' + id + ' on /downloads');
    }}
  }} else if (cfg.route === '/stats') {{
    if (document.querySelectorAll('.stat-row .stat').length < 4) {{
      issues.push('missing summary stat cards on /stats');
    }}
    if (document.querySelectorAll('.bar-row').length < 10) {{
      issues.push('missing distribution bar rows on /stats');
    }}
  }} else if (cfg.route === '/about') {{
    for (const id of ['cite', 'about-copy', 'about-bibtex']) {{
      if (!document.getElementById(id)) issues.push('missing #' + id + ' on /about');
    }}
  }} else if (cfg.route === '/element/GENELEM_0001') {{
    if (!document.getElementById('verification')) {{
      issues.push('missing #verification section on GENELEM_0001');
    }}
    const ld = document.querySelector('script[type="application/ld+json"]');
    if (!ld) {{
      issues.push('missing JSON-LD script on GENELEM_0001');
    }} else {{
      try {{
        const parsed = JSON.parse(ld.textContent || '{{}}');
        if (parsed.identifier !== 'GENELEM:0001') {{
          issues.push('unexpected JSON-LD identifier: ' + parsed.identifier);
        }}
      }} catch (err) {{
        issues.push('invalid JSON-LD on GENELEM_0001');
      }}
    }}
  }} else if (cfg.route === '/element/' + cfg.flaggedSlug) {{
    const bodyText = main ? main.textContent : '';
    if (!bodyText.includes('Reference only')) {{
      issues.push('safety-flagged record missing Reference only notice');
    }}
    if (!bodyText.includes('Withheld')) {{
      issues.push('safety-flagged record missing Withheld infobox markers');
    }}
    if (document.getElementById('sequence')) {{
      issues.push('safety-flagged record unexpectedly rendered #sequence section');
    }}
  }}

  const overflowPx = Math.max(0, document.documentElement.scrollWidth - window.innerWidth);
  if (overflowPx > 1) {{
    issues.push('horizontal page overflow of ' + overflowPx + 'px at viewport width ' + window.innerWidth + 'px');
  }}
  return {{
    title: document.title,
    url: window.location.href,
    overflowPx,
    issues,
  }};
}})()"""


def run_browser_checks(
    dist: Path,
    base_override: str | None = None,
    chrome_arg: str | None = None,
    skip_if_missing: bool = False,
    timeout: float = 15.0,
    no_sandbox: bool = False,
) -> dict:
    """Serve dist-web/ locally and verify all required routes across viewports."""
    dist_dir = dist.resolve()
    meta_path = dist_dir / "data/meta.json"
    registry_path = dist_dir / "data/registry.json"
    if not meta_path.is_file() or not registry_path.is_file():
        return {
            "ok": False,
            "skipped": False,
            "error": (
                f"Built site metadata missing under {dist_dir}; "
                "run npm run sync --prefix web && npm run build --prefix web first."
            ),
            "checks": [],
        }

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    built_base = normalize_base(meta.get("base", "/"))
    base = normalize_base(base_override) if base_override else built_base
    if base != built_base:
        return {
            "ok": False,
            "skipped": False,
            "error": f"Built base {built_base} differs from expected base {base}",
            "checks": [],
        }

    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    routes, flagged_slug = build_routes(registry)

    chrome_bin, chrome_err = find_chrome(chrome_arg)
    if not chrome_bin:
        if skip_if_missing and not chrome_arg:
            return {
                "ok": True,
                "skipped": True,
                "reason": chrome_err,
                "base": base,
                "checks": [],
            }
        return {
            "ok": False,
            "skipped": False,
            "error": chrome_err,
            "base": base,
            "checks": [],
        }

    expected_root = "/" if base == "/" else f"{base}/"
    checks: list[dict] = []

    with serve_dist(dist_dir, base) as (server, origin):
        with launch_chrome(chrome_bin, timeout=timeout, no_sandbox=no_sandbox) as cdp:
            for vp in VIEWPORTS:
                cdp.send(
                    "Emulation.setDeviceMetricsOverride",
                    {
                        "width": vp["width"],
                        "height": vp["height"],
                        "deviceScaleFactor": vp["deviceScaleFactor"],
                        "mobile": vp["mobile"],
                    },
                )
                for route in routes:
                    target_url = route_url(origin, base, route)
                    # Reset document between routes so loadEventFired and JS state are isolated.
                    blank_idx = len(cdp.events)
                    cdp.send("Page.navigate", {"url": "about:blank"})
                    cdp.wait_for_event("Page.loadEventFired", blank_idx, timeout=min(5.0, timeout))
                    server.drain_http_errors()

                    start_idx = len(cdp.events)
                    route_errors: list[str] = []
                    overflow_px = 0
                    try:
                        nav = cdp.send("Page.navigate", {"url": target_url})
                        if nav.get("errorText"):
                            route_errors.append(f"navigation error: {nav['errorText']}")
                        else:
                            cdp.wait_for_event("Page.loadEventFired", start_idx, timeout=timeout)
                            probe = cdp.evaluate(
                                page_check_script(route, expected_root, flagged_slug, int(timeout * 1000)),
                                await_promise=True,
                                timeout=timeout + 2.0,
                            )
                            cdp.drain_events(0.15)
                            if isinstance(probe, dict):
                                route_errors.extend(probe.get("issues") or [])
                                overflow_px = int(probe.get("overflowPx") or 0)
                            else:
                                route_errors.append("page probe returned unexpected payload")
                    except (TimeoutError, RuntimeError) as exc:
                        route_errors.append(str(exc))

                    cdp_errors = collect_cdp_errors(cdp.events[start_idx:], origin)
                    route_errors.extend(cdp_errors)
                    for status, req_path in server.drain_http_errors():
                        full_url = f"{origin}{req_path}"
                        entry = f"HTTP {status} for {full_url}"
                        if entry not in route_errors:
                            route_errors.append(entry)

                    checks.append({
                        "viewport": vp["name"],
                        "width": vp["width"],
                        "height": vp["height"],
                        "route": route,
                        "url": target_url,
                        "ok": len(route_errors) == 0,
                        "overflow_px": overflow_px,
                        "errors": route_errors,
                    })

    failed = [item for item in checks if not item["ok"]]
    return {
        "ok": len(failed) == 0,
        "skipped": False,
        "chrome": chrome_bin,
        "base": base,
        "flagged_record": flagged_slug.replace("_", ":"),
        "checked": len(checks),
        "failed": len(failed),
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run headless Chrome smoke checks against built GENESIS dist-web/."
    )
    parser.add_argument("--dist", type=Path, default=ROOT / "dist-web", help="Built site directory")
    parser.add_argument("--base", help="Expected deployment base path (defaults to dist-web/data/meta.json)")
    parser.add_argument("--chrome", help="Path or command name for Chrome/Chromium (or set CHROME_BIN)")
    parser.add_argument(
        "--skip-if-missing",
        action="store_true",
        help="Exit 0 with a SKIP message if no local Chrome/Chromium binary is installed",
    )
    parser.add_argument("--timeout", type=float, default=15.0, help="Per-page timeout in seconds")
    parser.add_argument(
        "--no-sandbox",
        action="store_true",
        help="Pass --no-sandbox to Chrome (for restricted container environments)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    try:
        report = run_browser_checks(
            dist=args.dist,
            base_override=args.base,
            chrome_arg=args.chrome,
            skip_if_missing=args.skip_if_missing,
            timeout=args.timeout,
            no_sandbox=args.no_sandbox,
        )
    except Exception as exc:
        report = {"ok": False, "skipped": False, "error": str(exc), "checks": []}

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1

    if report.get("skipped"):
        print(f"SKIP: {report.get('reason')}")
        return 0
    if report.get("error"):
        print(f"ERR {report['error']}")
        return 1

    for item in report["checks"]:
        status = "PASS" if item["ok"] else "FAIL"
        print(f"[{status}] {item['viewport']:7s} {item['route']}")
        for err in item["errors"]:
            print(f"  ERR {err}")
    print(
        f"browser checks: {report['checked']} passed: {report['checked'] - report['failed']} "
        f"failed: {report['failed']} at {report['base']} (flagged: {report['flagged_record']})"
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
