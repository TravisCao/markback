#!/usr/bin/env python3
"""Minimal sidecar write endpoint for markback docs. ~30 lines."""
import sys, json
from http.server import HTTPServer, BaseHTTPRequestHandler

OUTDIR = sys.argv[1] if len(sys.argv) > 1 else "."
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8737

class H(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        slug = self.path.strip("/").replace("/", "_") or "doc"
        with open(f"{OUTDIR}/{slug}.annotations.js", "wb") as f:
            f.write(body)
        self.send_response(200); self._cors(); self.end_headers()
        self.wfile.write(b"ok")
    def log_message(self, *a): pass

HTTPServer(("127.0.0.1", PORT), H).serve_forever()
