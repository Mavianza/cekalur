"""Penyimpanan satu dokumen melalui transaksi bersyarat versi."""
from contextlib import closing
import json
import sqlite3
from pathlib import Path

EMPTY = {"version": 1, "name": "Alur baru", "nodes": [], "edges": []}


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as con, con:
            con.execute("CREATE TABLE IF NOT EXISTS project (id INTEGER PRIMARY KEY, rev INTEGER NOT NULL, doc TEXT NOT NULL)")
            con.execute("INSERT OR IGNORE INTO project VALUES(1, 0, ?)", (json.dumps(EMPTY),))

    def connect(self):
        return sqlite3.connect(self.path, timeout=4)

    def read(self):
        with closing(self.connect()) as con:
            rev, doc = con.execute("SELECT rev, doc FROM project WHERE id=1").fetchone()
        return rev, json.loads(doc)

    def save(self, expected, project):
        text = json.dumps(project, ensure_ascii=False, separators=(",", ":"))
        with closing(self.connect()) as con, con:
            changed = con.execute("UPDATE project SET rev=rev+1, doc=? WHERE id=1 AND rev=?", (text, expected)).rowcount
            if changed != 1:
                raise Conflict("Proyek telah diubah dari tab lain. Muat ulang proyek sebelum menyimpan.")
        return expected + 1
