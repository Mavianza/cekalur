"""Jalankan CekAlur melalui browser pada komputer ini."""
import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
from threading import Thread
import webbrowser

from src.graph import analyze, drawio, Invalid, layout, valid_project
from src.store import Conflict, Store

ROOT = Path(__file__).resolve().parent
MAX_REQUEST = 96 * 1024
STATIC = {
    "/": ("page.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/diagram.js": ("diagram.js", "text/javascript; charset=utf-8"),
}


def snapshot(rev, project):
    report = analyze(project)
    return {"revision": rev, "project": project, "report": report, "layout": layout(project, report)}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def bytes_response(self, code, content, mime, *, filename=None):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(content)

    def json_response(self, code, payload):
        self.bytes_response(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def authorized(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != expected or (origin and origin != "http://" + expected):
            self.json_response(HTTPStatus.FORBIDDEN, {"error": "Buka alamat 127.0.0.1 yang tercetak saat aplikasi berjalan."})
            return False
        return True

    def do_GET(self):
        if not self.authorized():
            return
        try:
            if self.path in STATIC:
                file, mime = STATIC[self.path]
                self.bytes_response(200, (ROOT / "src" / file).read_bytes(), mime)
            elif self.path == "/api/project":
                self.json_response(200, snapshot(*self.server.store.read()))
            elif self.path.startswith("/api/drawio?rev="):
                rev, project = self.server.store.read()
                if self.path != f"/api/drawio?rev={rev}":
                    raise Conflict("Versi berubah. Muat ulang sebelum mengunduh.")
                if not project["nodes"]:
                    raise Invalid("Tambahkan simpul sebelum mengunduh diagram.")
                self.bytes_response(200, drawio(project, analyze(project)), "application/vnd.jgraph.mxfile", filename="cekalur.drawio")
            else:
                self.json_response(404, {"error": "Alamat tidak ditemukan."})
        except Conflict as exc:
            self.json_response(409, {"error": str(exc)})
        except Invalid as exc:
            self.json_response(400, {"error": str(exc)})
        except (sqlite3.Error, FileNotFoundError):
            self.json_response(503, {"error": "Berkas aplikasi atau database belum dapat dibaca."})

    def do_POST(self):
        if not self.authorized():
            return
        if self.path != "/api/project":
            self.json_response(404, {"error": "Alamat tidak ditemukan."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_REQUEST or self.headers.get_content_type() != "application/json":
                raise Invalid("Badan permintaan harus JSON hingga 96 KiB.")
            request = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(request, dict) or type(request.get("revision")) is not int or not 0 <= request["revision"] < 2**53 - 1:
                raise Invalid("Revisi proyek harus bilangan bulat nonnegatif.")
            project = valid_project(request.get("project"))
            result = snapshot(request["revision"] + 1, project)
            self.server.store.save(request["revision"], project)
            self.json_response(200, result)
        except Conflict as exc:
            self.json_response(409, {"error": str(exc)})
        except Invalid as exc:
            self.json_response(400, {"error": str(exc)})
        except (ValueError, UnicodeDecodeError, RecursionError, TimeoutError):
            self.json_response(400, {"error": "JSON permintaan tidak dapat dibaca."})
        except sqlite3.Error:
            self.json_response(503, {"error": "Database sementara tidak dapat ditulis. Coba lagi."})

    def log_message(self, *_):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=Path.home() / ".cekalur" / "project.sqlite3")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port harus antara 0 dan 65535.")
    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            server.store = Store(args.db)
            url = f"http://127.0.0.1:{server.server_port}"
            print(f"CekAlur siap di {url}  (Ctrl+C untuk berhenti)", flush=True)
            if not args.no_browser:
                Thread(target=webbrowser.open, args=(url,), daemon=True).start()
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, sqlite3.Error) as exc:
        parser.exit(1, f"CekAlur tidak bisa dijalankan. Periksa port atau lokasi database. {exc}\n")


if __name__ == "__main__":
    main()
