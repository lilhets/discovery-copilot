"""Offline checks of the step 4 rules. Run: python -m unittest discover tests"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from architecture import (  # noqa: E402
    add_sources, apply_verdicts, check_design, check_plan, check_verdicts, citation_items, mermaid, repair_not_covered,
    repair_services)
from transcript import number_turns  # noqa: E402
from validation import validate_architecture  # noqa: E402

PASSAGES = {"D1": {"service": "Amazon S3", "text": "Amazon S3 is an object storage service that stores any amount of data.", "url": "https://x"},
            "D2": {"service": "AWS WAF", "text": "AWS WAF is a web application firewall that protects your site.", "url": "https://y"}}
CLOUD = {"model": "public_cloud", "status": "proposed"}
SURE = {"level": "high", "reason": "clear"}
GOOD = {
    "components": [
        {"id": "C1", "name": "Photos", "service": "Amazon S3", "location": "aws", "purpose": "Stores photos.", "requirement_ids": ["R1"],
         "citations": [{"passage_id": "D1", "quote": "an object storage service that stores any amount"}], "confidence": SURE},
        {"id": "C2", "name": 'ERP "old" [v1]', "service": None, "location": "external", "purpose": "Sends stock.", "requirement_ids": [],
         "citations": [], "confidence": SURE}],
    "connections": [{"from": "C2", "to": "C1", "label": "stock file"}],
    "not_covered": [{"requirement_id": "R2", "reason": "deadline"}], "options": []}


class Design(unittest.TestCase):
    def errors(self, change=None, deployment=CLOUD):
        arch = copy.deepcopy(GOOD)
        if change:
            change(arch)
        return " | ".join(check_design(arch, {"R1", "R2"}, {"Q1"}, PASSAGES, deployment))

    def test_good_design(self):
        self.assertEqual(self.errors(), "")
        wrapped = {"architecture": {**copy.deepcopy(GOOD), "diagram": mermaid(GOOD)}}
        wrapped["architecture"]["components"][0]["citations"] = ["D1"]
        add_sources(wrapped, PASSAGES)
        self.assertEqual(validate_architecture(wrapped), [])
        self.assertEqual(wrapped["architecture"]["components"][0]["citations"], [{"passage_id": "D1", "quote": PASSAGES["D1"]["text"], "url": "https://x"}])

    def test_bad_citations(self):
        cite = lambda **k: lambda a: a["components"][0]["citations"][0].update(k)  # noqa: E731
        self.assertIn("not provided", self.errors(cite(passage_id="D9")))
        self.assertIn("is about AWS WAF", self.errors(cite(passage_id="D2")))
        self.assertIn("no citation", self.errors(lambda a: a["components"][0].update(citations=[])))

    def test_requirements_all_placed_once(self):
        self.assertIn("in no component", self.errors(lambda a: a.update(not_covered=[])))
        self.assertIn("both in a component", self.errors(lambda a: a["not_covered"].append({"requirement_id": "R1", "reason": "x"})))
        self.assertIn("R7 does not exist", self.errors(lambda a: a["components"][0]["requirement_ids"].append("R7")))

    def test_deployment_is_respected(self):
        self.assertIn("no component can be on_premises", self.errors(lambda a: a["components"][1].update(location="on_premises")))
        self.assertIn("at least one component on_premises", self.errors(deployment={"model": "hybrid", "status": "proposed"}))
        self.assertIn("no component can be aws", self.errors(deployment={"model": "on_premises", "status": "proposed"}))
        self.assertIn("at least one option", self.errors(deployment={"model": "public_cloud", "status": "needs_clarification"}))

    def test_connections(self):
        self.assertIn("C2 appears in no connection", self.errors(lambda a: a.update(connections=[{"from": "C1", "to": "C1", "label": "x"}])))
        self.assertIn("unknown component C8", self.errors(lambda a: a["connections"].append({"from": "C1", "to": "C8", "label": "x"})))

    def test_diagram_is_safe(self):
        diagram = mermaid(GOOD)
        self.assertIn('C2["ERP  old   v1"]', diagram)
        self.assertIn('C2 -->|"stock file"| C1', diagram)

    def test_repair_keeps_the_component(self):
        arch = copy.deepcopy(GOOD)
        arch["not_covered"].append({"requirement_id": "R1", "reason": "x"})
        repair_not_covered(arch)
        self.assertEqual([n["requirement_id"] for n in arch["not_covered"]], ["R2"])
        repair_not_covered({"not_covered": [1, {}], "components": [None, {"requirement_ids": None}]})

    def test_unproven_citation_lowers_confidence(self):
        arch = copy.deepcopy(GOOD)
        pairs, items = citation_items(arch)
        self.assertEqual([i["n"] for i in items], [1])
        self.assertEqual(apply_verdicts(arch, pairs, [{"n": 1, "answer": "no"}]), 0)
        self.assertEqual(arch["components"][0]["confidence"]["level"], "low")
        self.assertEqual(arch["components"][1]["confidence"]["level"], "high")
        self.assertTrue(check_verdicts({"checks": [{"n": 1, "answer": "maybe"}]}, 1))
        self.assertTrue(check_verdicts({"checks": []}, 1))
        self.assertEqual(check_verdicts({"checks": [{"n": 1, "answer": "yes"}]}, 1), [])

    def test_plan(self):
        self.assertIn("not in the catalogue", check_plan({"components": [{"service": "Amazon Magic", "location": "aws", "query": "x", "requirement_ids": ["R1"]}]}, {"R1"}, ["Amazon S3"])[0])
        self.assertTrue(check_plan([], {"R1"}, []))
        plan = {"components": [{"service": "null"}]}
        repair_services(plan)
        self.assertIsNone(plan["components"][0]["service"])


class Transcript(unittest.TestCase):
    def test_type_label_is_hidden(self):
        text, lines = number_turns("Scenario\nType: hybrid\n---\n[Presales] Hi\n[Ana] Type: a word")
        self.assertNotIn("hybrid", text)
        self.assertEqual(lines["L2"], ("Ana", "Type: a word"))


if __name__ == "__main__":
    unittest.main()
