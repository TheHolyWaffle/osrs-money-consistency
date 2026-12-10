import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import history, pipeline

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
PREFS = pipeline.DATA_DIR / "prefs.json"

state = {"running": False, "done": 0, "total": 0, "current": "", "error": None}
lock = threading.Lock()


def refresh(until: str | None) -> None:
    def progress(i, n, name):
        with lock:
            state.update(done=i, total=n, current=name)

    try:
        pipeline.run(until, progress)
    except Exception as e:
        with lock:
            state["error"] = str(e)
    finally:
        with lock:
            state["running"] = False


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, status: int = 200) -> None:
        self._send(status, json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, (WEB_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/results":
            if pipeline.RESULTS.exists():
                self._send(200, pipeline.RESULTS.read_bytes(), "application/json")
            else:
                self._json({"methods": []})
        elif self.path == "/api/history":
            self._json(history.load())
        elif self.path == "/api/prefs":
            self._send(200, PREFS.read_bytes() if PREFS.exists() else b"{}", "application/json")
        elif self.path == "/api/status":
            with lock:
                self._json(dict(state))
        else:
            self._send(404, b"not found", "text/plain")

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length) or b"{}")

    def do_PUT(self):
        if self.path != "/api/prefs":
            return self._send(404, b"not found", "text/plain")
        prefs = self._body()
        if not isinstance(prefs, dict):
            return self._json({"error": "prefs must be a JSON object"}, 400)
        PREFS.parent.mkdir(exist_ok=True)
        tmp = PREFS.with_suffix(".tmp")
        tmp.write_text(json.dumps(prefs, indent=1))
        tmp.replace(PREFS)
        self._json({"ok": True})

    def do_POST(self):
        if self.path != "/api/refresh":
            return self._send(404, b"not found", "text/plain")
        body = self._body()
        with lock:
            if state["running"]:
                return self._json(dict(state), 409)
            state.update(running=True, done=0, total=0, current="Fetching method list", error=None)
        until = (body.get("until") or "").strip() or None
        threading.Thread(target=refresh, args=(until,), daemon=True).start()
        self._json(dict(state), 202)

    def log_message(self, *_):
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description="Serve the money making consistency page")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Serving on http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
