#!/usr/bin/env python3
"""Local HTTP server entrypoint for NVIP Imagery Platform (F3, F4, F5).

Binds strictly to loopback (127.0.0.1). Serves the local interactive comparison viewer
and provides the REST API endpoints (/api/v1/images, /api/v1/images/compare, /api/v1/annotations).
"""

import argparse
from http import HTTPStatus
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import mimetypes
from pathlib import Path
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nvip_imagery.service import ImageryService

DEFAULT_PORT = 8000
DEFAULT_HOST = "127.0.0.1"


class NVIPRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler dispatching API routes to ImageryService and serving static viewer assets."""

    service: ImageryService = None
    review_dir: Path = ROOT / "output" / "hassan-imagery" / "review"
    raw_dir: Path = ROOT / "data" / "Imagery_Data" / "bronze" / "raw" / "hg-01"
    ui_dir: Path = ROOT / "src" / "nvip_imagery" / "ui"

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Actor-Id")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/v1/"):
            self._handle_api("GET", parsed.path, parsed.query)
        else:
            self._handle_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/v1/"):
            content_len = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else ""
            self._handle_api("POST", parsed.path, parsed.query, body)
        else:
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED, "POST not supported on static files")

    def do_PUT(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/v1/"):
            content_len = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else ""
            self._handle_api("PUT", parsed.path, parsed.query, body)
        else:
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/v1/"):
            self._handle_api("DELETE", parsed.path, parsed.query)
        else:
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

    def _handle_api(self, method: str, path: str, query: str = "", body: str = ""):
        # Default unauthenticated requests to read-only 'guest'
        actor_id = self.headers.get("X-Actor-Id")
        if not actor_id:
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                token = auth[7:].strip()
                if token in ("token-analyst-hassan", "analyst-hassan"):
                    actor_id = "analyst-hassan"
                elif token in ("token-reviewer-shahd", "reviewer-shahd"):
                    actor_id = "reviewer-shahd"
            if not actor_id:
                actor_id = "guest"
        status, response = self.service.handle_request(
            method=method,
            path=path,
            query_string=query,
            body_json=body if body else None,
            actor_id=actor_id,
        )
        data = json.dumps(response, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(data)

    def _handle_static(self, path: str):
        clean = path.strip("/")
        if not clean or clean == "index.html":
            file_path = self.review_dir / "index.html"
            if not file_path.exists():
                file_path = self.ui_dir / "viewer.html"
        elif clean.endswith(".png"):
            file_path = self.raw_dir / Path(clean).name
        elif clean in ("viewer.js", "viewer.css"):
            file_path = self.review_dir / clean
            if not file_path.exists():
                file_path = self.ui_dir / clean
        else:
            # Check review dir first, then ui dir
            file_path = self.review_dir / clean
            if not file_path.exists():
                file_path = self.ui_dir / clean

        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, f"File not found: {path}")
            return

        # Security check: ensure path is within repository bounds
        try:
            resolved = file_path.resolve()
            resolved.relative_to(ROOT)
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN, "Access denied")
            return

        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            mime_type = "application/octet-stream"
        if file_path.suffix in (".html", ".css", ".js", ".json"):
            mime_type += "; charset=utf-8"

        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(content)

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Credentials", "true")

    def log_message(self, format, *args):
        # Override to format log lines cleanly
        sys.stderr.write(f"[{self.log_date_time_string()}] {format % args}\n")


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT):
    """Run local loopback server."""
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError(f"Security violation: Server must bind only to loopback (127.0.0.1), got {host}")

    service = ImageryService()
    NVIPRequestHandler.service = service

    server_address = (host, port)
    httpd = HTTPServer(server_address, NVIPRequestHandler)
    print(f"NVIP Imagery Platform running at http://{host}:{port}/")
    print("Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        httpd.server_close()
        service.store.close()
        print("Server stopped cleanly.")


def main():
    parser = argparse.ArgumentParser(description="Serve NVIP imagery explorer and API.")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host to bind (must be loopback)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to listen on")
    args = parser.parse_args()

    run_server(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
