"""verity serve: HTTP server + SSE for the VERITY Console.

Watches a trace file and streams new events to browser clients.
Also serves the built React app from web/dist/.
"""
from __future__ import annotations

import http.server
import json
import queue
import threading
import time
from pathlib import Path
from socketserver import ThreadingMixIn, TCPServer


class TraceBroadcaster:
    def __init__(self, trace_path: Path):
        self.trace_path = trace_path
        self.clients: list[queue.Queue] = []
        self.lock = threading.Lock()
        self._pos = 0
        self._stop = threading.Event()
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        while not self._stop.is_set():
            try:
                if self.trace_path.exists():
                    with self.trace_path.open("r", encoding="utf-8") as f:
                        f.seek(self._pos)
                        for line in f.readlines():
                            if line.strip():
                                self._broadcast(line.strip())
                        self._pos = f.tell()
            except Exception:
                pass
            time.sleep(0.1)

    def _broadcast(self, line: str) -> None:
        with self.lock:
            for q in list(self.clients):
                try:
                    q.put_nowait(line)
                except queue.Full:
                    pass

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=2000)
        with self.lock:
            self.clients.append(q)
        if self.trace_path.exists():
            for line in self.trace_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    q.put_nowait(line.strip())
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            if q in self.clients:
                self.clients.remove(q)

    def stop(self) -> None:
        self._stop.set()


class Handler(http.server.BaseHTTPRequestHandler):
    broadcaster: TraceBroadcaster | None = None
    web_dir: Path = Path("web/dist")

    def log_message(self, fmt, *args):
        pass

    def do_GET(self) -> None:
        try:
            if self.path.startswith("/api/stream"):
                self._sse()
            elif self.path.startswith("/api/trace"):
                self._trace()
            else:
                self._static()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _sse(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if self.broadcaster is None:
            return
        q = self.broadcaster.subscribe()
        try:
            while True:
                try:
                    line = q.get(timeout=30)
                    self.wfile.write(f"data: {line}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
        finally:
            self.broadcaster.unsubscribe(q)

    def _trace(self) -> None:
        if self.broadcaster is None or not self.broadcaster.trace_path.exists():
            self.send_error(404)
            return
        data = self.broadcaster.trace_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/x-jsonlines")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _static(self) -> None:
        path = self.path.split("?")[0]
        if path == "/":
            path = "/index.html"
        file = self.web_dir / path.lstrip("/")
        if not file.exists():
            # SPA fallback
            file = self.web_dir / "index.html"
            if not file.exists():
                self.send_error(404)
                return
        data = file.read_bytes()
        ct = {
            ".html": "text/html", ".js": "application/javascript",
            ".css": "text/css", ".json": "application/json",
            ".svg": "image/svg+xml", ".png": "image/png",
        }.get(file.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Server(ThreadingMixIn, TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def serve(trace_path: Path, port: int = 8000, web_dir: Path = Path("web/dist")) -> None:
    b = TraceBroadcaster(trace_path)
    Handler.broadcaster = b
    Handler.web_dir = web_dir
    srv = Server(("0.0.0.0", port), Handler)
    print(f"VERITY Console: http://localhost:{port}")
    print(f"watching: {trace_path}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        b.stop()
        srv.shutdown()