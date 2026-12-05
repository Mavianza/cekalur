import unittest
from xml.etree.ElementTree import fromstring

from src.graph import Invalid, analyze, drawio, layout, valid_project
from support import branch_project


class GraphTest(unittest.TestCase):
    def test_one_exit_for_self_loop_missing_then_open(self):
        trapped = analyze(valid_project(branch_project()))
        cyc = next(issue for issue in trapped["issues"] if issue["code"] == "cycle-trap")
        self.assertEqual((trapped["reached"], trapped["canFinish"]), (4, 3))
        self.assertEqual(cyc["path"], ["n1", "n2", "n3"])
        self.assertEqual(cyc["nodes"], ["n3"])
        self.assertEqual(cyc["severity"], "error")

        repaired = analyze(valid_project(branch_project(back="n2")))
        self.assertEqual((repaired["reached"], repaired["canFinish"]), (4, 4))
        self.assertEqual([(x["code"], x["severity"]) for x in repaired["issues"]], [("cycle-exit", "warning")])
        self.assertEqual(repaired["issues"][0]["path"], ["n1", "n2"])

    def test_detects_cycle_with_multiple_vertices_and_no_finish(self):
        project = branch_project()
        project["nodes"].append({"id": "n5", "kind": "step", "title": "Kembali"})
        project["edges"][3]["target"] = "n5"
        project["edges"].append({"id": "e5", "source": "n5", "target": "n3", "label": ""})
        report = analyze(valid_project(project))
        found, = (issue for issue in report["issues"] if issue["code"] == "cycle-trap")
        self.assertEqual(found["nodes"], ["n3", "n5"])
        self.assertEqual(found["path"], ["n1", "n2", "n3"])

    def test_identifies_unreachable_and_dead_branch_even_with_one_working_branch(self):
        project = branch_project()
        project["edges"].pop()
        project["nodes"].append({"id": "n8", "kind": "end", "title": "Lepas"})
        report = analyze(valid_project(project))
        self.assertEqual([x["code"] for x in report["issues"]], ["step-exit", "unreachable", "dead-route"])
        self.assertEqual(report["issues"][2]["path"], ["n1", "n2", "n3"])

    def test_ignores_outgoing_edges_from_terminal_when_computing_reachability(self):
        project = branch_project()
        project["edges"].pop(1)
        project["edges"].append({"id": "e5", "source": "n4", "target": "n3", "label": ""})
        report = analyze(valid_project(project))
        self.assertNotIn("n3", report["levels"])
        self.assertTrue({"end-exit", "unreachable", "choice-labels"}.issubset(x["code"] for x in report["issues"]))

    def test_rejects_dangling_edges_duplicate_ids_and_wrong_text(self):
        project = branch_project()
        for changes in (
            {"edges": [dict(project["edges"][0], target="n9")]},
            {"nodes": project["nodes"] + project["nodes"][:1]},
            {"nodes": [dict(project["nodes"][0], kind=[])], "edges": []},
            {"name": "\x00Alur"},
        ):
            with self.subTest(changes=changes), self.assertRaises(Invalid):
                valid_project({**project, **changes})

    def test_export_is_reproducible_and_labels_remain_xml_text(self):
        project = branch_project(back="n2")
        first = valid_project(project)
        second = valid_project({**project, "nodes": project["nodes"][::-1], "edges": project["edges"][::-1]})
        first_report, second_report = analyze(first), analyze(second)
        self.assertEqual(first_report, second_report)
        self.assertEqual(layout(first, first_report), layout(second, second_report))
        xml = drawio(first, first_report)
        self.assertEqual(xml, drawio(second, second_report))
        page = fromstring(xml).find("diagram")
        self.assertEqual(page.attrib["name"], project["name"])
        cells = {item.attrib["id"]: item.attrib for item in page.findall("mxGraphModel/root/mxCell")}
        self.assertEqual(cells["n3"]["value"], "Cek <ulang>")
        self.assertEqual((cells["e4"]["source"], cells["e4"]["target"]), ("n3", "n2"))
        self.assertIn("html=0", cells["n3"]["style"])
