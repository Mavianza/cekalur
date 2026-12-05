from concurrent.futures import ThreadPoolExecutor
import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree.ElementTree import fromstring

from src.store import Store
from support import app, branch_project


class HttpWorkflow(unittest.TestCase):
    def fetch(self, server, path="/api/project", payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(server + path, data=data, headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=6)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            return response.status, json.loads(body) if response.headers.get_content_type() == "application/json" else body

    def test_saves_reloads_and_exports_actual_xml(self):
        with app() as (url, file):
            status, first = self.fetch(url)
            self.assertEqual((status, first["revision"]), (200, 0))
            graph = branch_project(back="n2")
            status, result = self.fetch(url, payload={"revision": 0, "project": graph})
            self.assertEqual((status, result["revision"], result["report"]["canFinish"]), (200, 1, 4))
            self.assertEqual(self.fetch(url)[1]["project"], graph)
            self.assertEqual(Store(file).read(), (1, graph))
            status, xml = self.fetch(url, "/api/drawio?rev=1")
            self.assertEqual(status, 200)
            self.assertEqual(len(fromstring(xml).findall(".//mxCell[@vertex='1']")), 4)

    def test_dangling_edge_rejects_complete_replacement(self):
        with app() as (url, file):
            valid = branch_project()
            self.assertEqual(self.fetch(url, payload={"revision": 0, "project": valid})[0], 200)
            invalid = branch_project()
            invalid["name"] = "Nama berbeda"
            invalid["edges"][3]["target"] = "n32"
            status, error = self.fetch(url, payload={"revision": 1, "project": invalid})
            self.assertEqual(status, 400)
            self.assertIn("simpul yang ada", error["error"])
            self.assertEqual(Store(file).read(), (1, valid))

    def test_concurrent_same_revision_cannot_overwrite_and_export_requires_current_revision(self):
        with app() as (url, db):
            graphs = [dict(branch_project(), name=name) for name in ("Tab satu", "Tab dua")]
            with ThreadPoolExecutor(max_workers=2) as pool:
                result = list(pool.map(lambda graph: self.fetch(url, payload={"revision": 0, "project": graph}), graphs))
            self.assertEqual(sorted(status for status, _ in result), [200, 409])
            winner, = (body["project"] for status, body in result if status == 200)
            self.assertEqual(Store(db).read(), (1, winner))
            self.assertEqual(self.fetch(url, "/api/drawio?rev=0")[0], 409)

    def test_invalid_revision_is_handled_without_touching_initial_project(self):
        with app() as (url, db):
            self.assertEqual(self.fetch(url, payload={"revision": 2**90, "project": branch_project()})[0], 400)
            self.assertEqual(self.fetch(url)[1]["revision"], 0)
