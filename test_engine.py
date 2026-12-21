import unittest
from app import examples
from engine import analyze


class Review(unittest.TestCase):
    def setUp(self):
        self.cases = list(examples()["cases"].values())
        self.c = self.cases[0]

    def test_golden(self):
        reports = [analyze(x) for x in self.cases]
        self.assertEqual([len(x["blockers"]) for x in reports], [2, 1, 1, 2, 2, 0])
        self.assertEqual(reports[0]["previous"]["blockers"], [])
        self.assertEqual(reports[0]["changes"], ["C0 · SUPPORTED → CONTRADICTED"])
        self.assertEqual(reports[1]["claims"][1]["result"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(reports[2]["claims"][0]["result"], "CITATION_GAP")

    def test_uncited_contradiction(self):
        self.c["claims"][0]["refs"] = []
        self.assertEqual(analyze(self.c)["claims"][0]["result"], "CONTRADICTED")

    def test_as_of(self):
        self.c["as_of"] = self.c["reviewed"]
        self.assertEqual(analyze(self.c)["blockers"], [])

    def test_partial(self):
        c = self.cases[1]
        e = c["evidence"][1]
        c["evidence"].append(dict(e, id="E3", start=e["end"], end=c["end"]))
        self.assertEqual(analyze(c)["claims"][1]["result"], "CITATION_GAP")
        c["claims"][1]["refs"].append("E3")
        self.assertEqual(analyze(c)["blockers"], [])

    def test_failed(self):
        c = self.cases[-1]
        for status in ("partial", "failed", "truncated", "unavailable"):
            c["evidence"][0]["status"] = status
            self.assertTrue(analyze(c)["blockers"])

    def test_dedup(self):
        e = self.c["evidence"][-1]
        self.c["evidence"].append(dict(e, id="E4"))
        self.assertEqual(analyze(self.c)["claims"][0]["observed"], 1)
        self.c["evidence"][-1]["events"] = [dict(e["events"][0], action="failure")]
        with self.assertRaises(ValueError):
            analyze(self.c)

    def test_coverage_is_not_detection(self):
        self.c["detection"] = dict(
            case_id="LAB-001", tool="MissedSignal", version=1, runs=[{"result": "RUN_FAILED"}]
        )
        self.assertEqual(analyze(self.c)["coverage"]["authentication"], [])
        self.c["detection"]["case_id"] = "wrong"
        with self.assertRaises(ValueError):
            analyze(self.c)

    def test_policy_cannot_be_weakened(self):
        c = self.cases[-1]
        c["additional_checks"] = {"authentication": "failure"}
        self.assertTrue(analyze(c)["blockers"])
        c["claims"].pop()
        self.assertEqual(len(analyze(c)["blockers"]), 2)

    def test_unknown_action_is_not_a_negative(self):
        self.c["evidence"][-1]["events"][0]["action"] = "Success"
        with self.assertRaises(ValueError):
            analyze(self.c)
