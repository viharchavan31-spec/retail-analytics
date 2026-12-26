"""Static assets + a small loopback-only JSON API."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

WEB = Path(__file__).resolve().parent


def serve(port, api):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, data, kind, status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlsplit(self.path)
            if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return self.send_error(403)
            assets = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                      "/style.css": ("style.css", "text/css")}
            if url.path in assets and self.command == "GET":
                name, kind = assets[url.path]
                return self.reply((WEB / name).read_bytes(), kind)
            if url.path != "/api":
                return self.send_error(404)
            try:
                payload = {k: v[0] for k, v in parse_qs(url.query).items()}
                if self.command == "POST":
                    if self.headers.get_content_type() != "application/json":
                        raise ValueError("Expected JSON.")
                    size = int(self.headers.get("Content-Length", 0))
                    if not 0 < size <= 7600000:
                        raise ValueError("Check the upload size.")
                    payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict):
                    raise ValueError("Expected an object.")
                result = api(self.command, payload)
                self.reply(json.dumps(result).encode(), "application/json")
            except (TypeError, ValueError, KeyError) as exc:
                self.reply(json.dumps({"error": str(exc)}).encode(), "application/json", 400)
            except Exception:
                self.reply(b'{"error":"Unable to process this request."}', "application/json", 500)

        do_POST = do_GET

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Open http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
