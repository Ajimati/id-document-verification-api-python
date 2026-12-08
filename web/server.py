"""Browser demo server: serves web/public and proxies /api/* to Veristack,
adding the X-API-Key header here so the key never reaches the browser.

Usage: python web/server.py
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import requests  # noqa: E402

from veristack.core import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
API_KEY = os.environ.get("VERISTACK_API_KEY")
if not API_KEY:
    sys.exit("Missing VERISTACK_API_KEY. Copy .env.example to .env and add your key.")
BASE_URL = (os.environ.get("VERISTACK_BASE_URL") or "https://veristack.id/api/v1").rstrip("/")
PORT = int(os.environ.get("PORT", "3042"))

# Veristack paths the proxy forwards. Anything else gets a 404.
ALLOWED = [re.compile(p) for p in [r"/document/(read|liveness)"]]

# Static mounts: URL prefix -> folder. "/" must be last.
MOUNTS = [
    ("/samples/", ROOT / "samples"),
    ("/lib/", ROOT / "web" / "lib"),
    ("/", ROOT / "web" / "public"),
]
mimetypes.add_type("text/javascript", ".js")

http = requests.Session()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quieter than the default
        pass

    def _json(self, status: int, body: str) -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _proxy(self, path: str, query: str) -> None:
        if not any(r.fullmatch(path) for r in ALLOWED):
            return self._json(404, '{"error":"not_proxied","message":"This path is not exposed by the demo."}')
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {"X-API-Key": API_KEY}
        if self.headers.get("content-type"):
            headers["content-type"] = self.headers["content-type"]
        started = time.time()
        try:
            up = http.request(self.command, BASE_URL + path + (f"?{query}" if query else ""),
                              data=body, headers=headers, timeout=120)
        except requests.RequestException as e:
            return self._json(502, '{"error":"proxy_error","message":%s}' % json.dumps(str(e)))
        print(f"{self.command} {path} -> {up.status_code} ({int((time.time() - started) * 1000)} ms)", flush=True)
        self.send_response(up.status_code)
        self.send_header("content-type", up.headers.get("content-type", "application/json"))
        self.send_header("content-length", str(len(up.content)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(up.content)

    def _static(self, path: str) -> None:
        for prefix, folder in MOUNTS:
            if path.startswith(prefix):
                rel = path[len(prefix):] or "index.html"
                folder = folder.resolve()
                file = (folder / unquote(rel)).resolve()
                if folder in file.parents and file.is_file():
                    data = file.read_bytes()
                    self.send_response(200)
                    self.send_header("content-type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
                    self.send_header("content-length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                break
        self._json(404, '{"error":"not_found"}')

    def _handle(self) -> None:
        url = urlsplit(self.path)
        if url.path.startswith("/api/"):
            return self._proxy(url.path[4:], url.query)
        if self.command != "GET":
            return self._json(405, '{"error":"method_not_allowed"}')
        self._static(url.path)

    do_GET = do_POST = do_DELETE = do_PATCH = _handle


if __name__ == "__main__":
    print(f"Veristack document demo (Python) on http://localhost:{PORT}  (API: {BASE_URL})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
