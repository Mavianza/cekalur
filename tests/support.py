"""Jalankan CLI aplikasi sebagai proses dengan database tes sendiri."""
from contextlib import contextmanager
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def app():
    with TemporaryDirectory(prefix="Cek Alur DB ") as tmp:
        database = Path(tmp) / "project.sqlite3"
        proc = subprocess.Popen(
            [sys.executable, "-B", str(ROOT / "cekalur.py"), "--no-browser", "--port", "0", "--db", str(database)],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:
            line = proc.stdout.readline()
            if not (match := re.search(r"http://127\.0\.0\.1:\d+", line)):
                raise RuntimeError("Server tes gagal: " + line)
            yield match.group(0), database
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stdout.close()


def branch_project(back="n3"):
    return {
        "version": 1, "name": 'Alur "A" & B',
        "nodes": [
            {"id": "n1", "kind": "start", "title": "Mulai"},
            {"id": "n2", "kind": "choice", "title": "Lengkap?"},
            {"id": "n3", "kind": "step", "title": "Cek <ulang>"},
            {"id": "n4", "kind": "end", "title": "Selesai"},
        ],
        "edges": [
            {"id": "e1", "source": "n1", "target": "n2", "label": ""},
            {"id": "e2", "source": "n2", "target": "n3", "label": "Tidak"},
            {"id": "e3", "source": "n2", "target": "n4", "label": 'Ya "final"'},
            {"id": "e4", "source": "n3", "target": back, "label": ""},
        ],
    }
