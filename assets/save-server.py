#!/usr/bin/env python3
"""Identity-bound sidecar save endpoint for one markback Review Document."""

import argparse
import errno
import json
import os
import re
import secrets
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit


DEFAULT_PORT_START = 8737
DEFAULT_PORT_END = 8836
IDENTITY_HEADER = "x-markback-document-identity"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path, help="Review Document HTML path")
    parser.add_argument("--port-start", type=int, default=DEFAULT_PORT_START)
    parser.add_argument("--port-end", type=int, default=DEFAULT_PORT_END)
    args = parser.parse_args()
    if not 1 <= args.port_start <= args.port_end <= 65535:
        parser.error("port range must satisfy 1 <= start <= end <= 65535")
    if args.document.suffix != ".html" or not args.document.is_file():
        parser.error("document must be an existing .html file")
    return args


def request_handler(
    sidecar: Path, document_identity: str
) -> type[BaseHTTPRequestHandler]:
    expected_path = "/" + quote(sidecar.stem.removesuffix(".annotations"), safe="")

    class SaveHandler(BaseHTTPRequestHandler):
        def cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                f"content-type, {IDENTITY_HEADER}",
            )
            self.send_header("Access-Control-Allow-Private-Network", "true")

        def respond(self, status: int, payload: dict[str, str]) -> None:
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.cors()
            self.end_headers()

        def do_POST(self) -> None:
            if self.headers.get(IDENTITY_HEADER) != document_identity:
                self.respond(403, {"error": "document identity mismatch"})
                return
            if urlsplit(self.path).path != expected_path:
                self.respond(404, {"error": "review document not found"})
                return
            try:
                content_length = int(self.headers["Content-Length"])
            except (KeyError, TypeError, ValueError):
                self.respond(400, {"error": "valid Content-Length required"})
                return

            body = self.rfile.read(content_length)
            temporary = sidecar.with_name(sidecar.name + ".tmp")
            try:
                temporary.write_bytes(body)
                os.replace(temporary, sidecar)
            finally:
                temporary.unlink(missing_ok=True)
            self.respond(
                200,
                {
                    "sidecar": sidecar.name,
                    "directory": str(sidecar.parent),
                },
            )

        def log_message(self, *_args: object) -> None:
            pass

    return SaveHandler


def bind_first_available(
    handler: type[BaseHTTPRequestHandler], port_start: int, port_end: int
) -> HTTPServer:
    for port in range(port_start, port_end + 1):
        try:
            return HTTPServer(("127.0.0.1", port), handler)
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
    raise RuntimeError(f"no available port in range {port_start}-{port_end}")


def configure_document(document: Path, port: int, document_identity: str) -> None:
    source = document.read_text(encoding="utf-8")
    for name, value in (
        ("save-port", str(port)),
        ("document-identity", document_identity),
    ):
        pattern = rf'(<meta name="{name}" content=")[^"]*(">)'
        source, count = re.subn(pattern, rf"\g<1>{value}\g<2>", source, count=1)
        if count != 1:
            raise RuntimeError(f"Review Document is missing the {name} meta field")
    temporary = document.with_name(document.name + ".tmp")
    try:
        temporary.write_text(source, encoding="utf-8")
        os.replace(temporary, document)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    args = parse_args()
    document = args.document.resolve()
    sidecar = document.with_name(document.stem + ".annotations.js")
    document_identity = secrets.token_urlsafe(32)
    try:
        server = bind_first_available(
            request_handler(sidecar, document_identity),
            args.port_start,
            args.port_end,
        )
    except RuntimeError as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from error

    try:
        configure_document(document, server.server_port, document_identity)
    except (OSError, RuntimeError) as error:
        server.server_close()
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from error

    ready = {
        "port": server.server_port,
        "documentIdentity": document_identity,
        "sidecar": sidecar.name,
        "directory": str(sidecar.parent),
    }
    print(json.dumps(ready), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
