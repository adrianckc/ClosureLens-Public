"""Contracts for the read-only, case-scoped investigation graph."""

import json
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app
from workflow.api import SAMPLES, example
from workflow.core import analyze
from workflow.graph import investigation_graph, tool_links
from workflow.interview import stages


def relationships(view):
    return {(e["source"], e["target"]): e["kind"] for e in tool_links(view)}


class GraphTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = analyze(example("05-soc")).view

    def setUp(self):
        self.view = deepcopy(self.base)

    def test_four_receipts_are_three_observations_with_four_replays(self):
        v = self.view
        g = v["graph"]
        self.assertEqual([e["refs"] for e in g["events"]], [[0], [1], [2, 3]])
        self.assertEqual(g["replay_links"], 4)
        for event in g["events"]:
            profiles = {v["evidence"][r]["profile"] for r in event["refs"]}
            self.assertEqual({v["rules"][i]["profile"] for i in event["replays"]}, profiles)
        self.assertEqual({e["profile"] for e in v["evidence"]}, {"sentinel", "splunk", "elastic", "qradar"})
        self.assertEqual(g["ambiguous"], 0)

    def test_pair_by_transport_time_not_message_time(self):
        g = self.view["graph"]
        self.assertEqual(g["timing"], dict(delivery=1, login=2, seconds=840))
        mail = self.view["studies"]["ExposureLedger"]
        link = mail["deliveries"][g["events"][1]["delivery"]]
        self.assertEqual((link["trace"], link["message"], link["domain"]), ("T01", "M02", "outside.invalid"))
        self.assertIn("09:47:00", link["time"])
        self.assertEqual(g["missing_receipts"], 1)
        self.assertFalse(any(n["delivery"] == 1 for n in g["events"]))
        self.assertEqual(self.view["evidence"][1]["status"], "partial")

    def test_no_delivery_link_after_review_cutoff(self):
        w = example("05-soc")
        w.review["evidence"][1]["received"] = "2026-12-01T16:05:00Z"
        view = analyze(w).view
        g = view["graph"]
        self.assertFalse(view["evidence"][1]["included"])
        self.assertEqual(g["missing_receipts"], 2)
        self.assertEqual(len(g["events"]), 2)
        self.assertIsNone(g["timing"])
        self.assertEqual(relationships(view)["ExposureLedger", "ClosureLens"], "context")

    def test_half_open_window_and_stable_row_references(self):
        v = self.view
        receipt = v["evidence"][0]
        receipt["rows"] = [
            dict(id="END", time=v["end"], action="other"),
            dict(id="BEGIN", time=v["start"], action="other"),
            dict(id="EARLY", time="2026-12-01T08:59:59.999999Z", action="other"),
            receipt["rows"][0],
        ]
        v["evidence"].reverse()
        before = deepcopy(v)
        g = investigation_graph(v)
        self.assertEqual(len(g["events"]), 4)
        self.assertEqual([e["row"] for e in g["events"][:2]], [1, 3])
        self.assertEqual(g["events"][0]["refs"], [3])
        self.assertEqual(g["timing"]["seconds"], 840)
        self.assertEqual(v, before)

    def test_time_zones_compare_instants_not_clock_text(self):
        self.view["evidence"][1]["rows"][0]["time"] = "2026-12-01T17:47:00+08:00"
        self.assertEqual(investigation_graph(self.view), self.base["graph"])

    def test_same_trace_at_a_different_instant_is_not_a_match(self):
        w = example("05-soc")
        w.review["evidence"][1]["events"][0]["time"] = "2026-12-01T09:47:00.001Z"
        g = analyze(w).view["graph"]
        self.assertIsNone(g["timing"])
        self.assertEqual(g["missing_receipts"], 2)
        self.assertEqual(g["events"][1]["replays"], [])

    def test_clock_order_can_be_reversed_or_equal(self):
        v = self.view
        for stamp, seconds in (("09:40:00", -420), ("09:47:00", 0), ("09:47:00.125", 0.125)):
            with self.subTest(stamp=stamp):
                for r in v["evidence"][2:]:
                    r["rows"][0]["time"] = f"2026-12-01T{stamp}Z"
                g = investigation_graph(v)
                self.assertEqual(g["timing"]["seconds"], seconds)
                self.assertEqual(g["replay_links"], 2)

    def test_earlier_success_is_not_hidden_by_later_corroboration(self):
        v = self.view
        v["evidence"][2]["rows"].append(dict(id="X1", time="2026-12-01T09:30:00Z", action="success"))
        g = investigation_graph(v)
        self.assertEqual(g["timing"], dict(delivery=2, login=0, seconds=-1020))

    def test_ambiguous_source_never_picks_arbitrary_replay(self):
        v = self.view
        other = deepcopy(v["evidence"][2])
        other.update(id="E4", source="endpoint")
        v["evidence"].append(other)
        g = investigation_graph(v)
        self.assertEqual(len(g["events"]), 4)
        self.assertEqual(g["ambiguous"], 1)
        self.assertEqual(g["events"][2]["replays"], [3])
        self.assertEqual(g["events"][3]["replays"], [])

    def test_generated_ids_and_other_platforms_are_not_join_keys(self):
        v = self.view
        v["rules"][0]["generated"] = 1
        v["rules"][1]["profile"] = "qradar"
        g = investigation_graph(v)
        self.assertEqual(g["replay_links"], 2)
        self.assertEqual(g["events"][0]["replays"], [])
        self.assertEqual(g["events"][2]["replays"], [3])

    def test_no_phantom_events_or_studies_in_clear_case(self):
        g = analyze(example("03-clear")).view["graph"]
        self.assertEqual(g["events"], [])
        self.assertIsNone(g["timing"])
        self.assertEqual([e["kind"] for e in g["tools"]], ["replay", "handover"])
        self.assertEqual(g["replay_links"], 0)

    def test_all_tools_have_named_relationships_and_separate_scenarios(self):
        v = self.view
        links = relationships(v)
        self.assertEqual(len(set().union(*links)), 8)
        self.assertEqual(links["ClosureLens", "SecondLook"], "practice")
        self.assertEqual(links["ExposureLedger", "BlockImpact"], "domain")
        self.assertEqual(links["MissedSignal", "SightImpact"], "rule")
        self.assertEqual(links["ClosureLens", "QueueTwin"], "scenario")
        v["studies"]["QueueTwin"].update(origin="runs", stale=False)
        self.assertEqual(relationships(v)["MissedSignal", "QueueTwin"], "counts")
        v["studies"]["QueueTwin"]["stale"] = True
        v["studies"]["BlockImpact"]["domain_deliveries"] = 0
        v["studies"]["SightImpact"]["links"] = {}
        updated = relationships(v)
        self.assertEqual(updated["ClosureLens", "QueueTwin"], "scenario")
        self.assertEqual(updated["ClosureLens", "SightImpact"], "scenario")
        self.assertEqual(updated["ClosureLens", "BlockImpact"], "context")

    def test_handover_and_partial_resolution_follow_proof(self):
        views = stages()
        for name in ("both-sent", "both-accepted", "both-proof"):
            v = views[name]
            self.assertEqual(v["graph"]["tools"], tool_links(v))
            self.assertEqual(v["graph"]["events"], views["base"]["graph"]["events"])
            links = relationships(v)
            self.assertEqual(links["BlockImpact", "ShiftTrace"], "open")
            self.assertEqual(links["ExposureLedger", "ShiftTrace"], "resolved" if name == "both-proof" else "open")


class GraphApiTests(TestCase):
    def setUp(self):
        self.client = TestClient(app, headers={"X-Local-Review": "1"})
        self.addCleanup(self.client.close)

    def test_every_saved_case_rebuilds_the_graph_without_persisting_it(self):
        for key in SAMPLES:
            with self.subTest(key=key):
                response = self.client.get("/workflow/examples/" + key).raise_for_status().json()
                doc = response["document"]
                self.assertNotIn("graph", json.loads(doc))
                self.assertNotIn('"replay_links"', doc)
                reopened = self.client.post("/workflow/open", json={"document": doc}).raise_for_status().json()
                self.assertEqual(reopened, response)

    def test_bilingual_masked_reports_do_not_need_a_model(self):
        with patch("app.local_answer", side_effect=AssertionError("unexpected model call")) as ai:
            result = self.client.get("/workflow/examples/05-soc").raise_for_status().json()
            body = {k: result[k] for k in ("revision", "document")}
            for language, title, interval in (
                ("en", "Investigation graph", "14 min"),
                ("zh-HK", "調查關聯圖", "14 分鐘"),
            ):
                for zone, clock in (("HKT", "17:47"), ("UTC", "09:47")):
                    with self.subTest(language=language, zone=zone):
                        options = dict(language=language, zone=zone, masked=True, local_ai=False)
                        report = self.client.post("/workflow/reports/html", json=dict(body, options=options))
                        self.assertEqual(report.status_code, 200, report.text[:130])
                        for value in (title, interval, clock):
                            self.assertIn(value, report.text)
                        for raw in ("AR-11", "outside.invalid", "ERP-01", result["view"]["subject"]):
                            self.assertNotIn(raw, report.text)
            ai.assert_not_called()
