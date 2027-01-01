"""Run with python3 ui/server.py /path/to/a/trusted/repository."""

import argparse
import fcntl
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from store import Conflict, Store

WEB = Path(__file__).parent / "web"
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass  # No request data in terminal logs.

    def send(self, status, body=b"", mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            self.send(403)
            return False
        if self.command == "POST" and self.headers.get("Origin") != f"http://{host}":
            self.send(403)
            return False
        if not secrets.compare_digest(self.headers.get("Authorization", "").encode(),
                                      b"Bearer " + self.server.key):
            self.send(401)
            return False
        return True

    def do_GET(self):
        if self.path in ASSETS:
            asset, mime = ASSETS[self.path]
            self.send(200, (WEB / asset).read_bytes(), mime)
        elif self.path != "/state":
            self.send(404)
        elif self.authorized():
            self.send(200, json.dumps(self.server.store.snapshot()).encode())

    def do_POST(self):
        if not self.authorized():
            return
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 1024 * 1024 or self.headers.get_content_type() != "application/json":
                raise ValueError
            self.server.store.submit(self.path.removeprefix("/"), json.loads(self.rfile.read(size)))
        except (TypeError, ValueError, KeyError, AttributeError):
            self.send(400, b'"Check the request, ticket text and answers."')
        except Conflict as exc:
            self.send(409, json.dumps(str(exc)).encode())
        else:
            self.server.wake.set()
            self.send(204)


def worker(server, stop):
    # Serialize turns in the same checkout. An open briefing occupies no worker.
    while not stop.is_set():
        server.wake.wait()
        server.wake.clear()
        while not stop.is_set() and server.store.advance():
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    project = args.project.resolve()
    if not shutil.which("codex"):
        parser.error("Install and sign in to Codex CLI first.")
    root = subprocess.check_output(["git", "-C", str(project), "rev-parse", "--show-toplevel"], text=True)
    if Path(root.strip()).resolve() != project:
        parser.error("Choose the root of the Git checkout.")
    os.umask(0o077)
    folder = Path.home() / ".taskwheel-ui" / hashlib.sha256(os.fsencode(project)).hexdigest()[:20]
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("a") as lock, ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("TaskWheel is already running for this checkout.")
        key = folder / "key"
        if not key.exists():
            key.write_text(secrets.token_urlsafe(32))
        server.key = key.read_bytes().strip()
        if not server.key:
            parser.error("The access key is empty.")
        server.store = Store(project, folder / "runs.db")
        server.wake = threading.Event()
        stop = threading.Event()
        thread = threading.Thread(target=worker, args=(server, stop))
        thread.start()
        server.wake.set()
        print(f"Open http://127.0.0.1:{server.server_port} and enter the key from {key}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Closing TaskWheel. Waiting for the current turn.")
        finally:
            stop.set()
            server.wake.set()
            thread.join()


if __name__ == "__main__":
    main()
