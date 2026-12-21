"""Public contract for a rehearsal isolated from uploaded cases and from each other."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app
from formats import PROFILES
from interview import build, digest, inline_json
from test_workflow import HEAD
from workflow.api import example
from workflow.core import analyze, compact, pack
from workflow.interview import PORTABLE, ROOT, exercise, rules, stages, story


class InterviewData(TestCase):
    def test_replacement_even_with_valid_snapshot_checksum_is_rejected(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "case.json"
            alt = example("05-soc")
            alt.review["investigator"] = "Another analyst"
            path.write_text(pack(alt)[0], encoding="utf8")
            with patch("workflow.interview.SAMPLE", path), self.assertRaisesRegex(ValueError, "fixture"):
                exercise()

    def test_replay_measured_and_projected_results_are_distinct(self):
        v = story()
        self.assertEqual([x["id"] for x in v["profiles"]], list(PROFILES))
        self.assertEqual(len(v["profiles"]), 12)
        for item in v["profiles"]:
            self.assertEqual((item["late"], item["matches"]), (1, [0, 1]))
            self.assertNotEqual(item["mapping"]["time"], item["mapping"]["ingested"])
        self.assertEqual(v["profiles"][-1]["mapping"], dict(time="occurred_at", ingested="indexed_at"))
        self.assertEqual(
            [
                (r["name"], sum(x["alerts"] for x in r["runs"]), [c["matches"] for c in r["comparison"]])
                for r in v["rules"]
            ],
            [
                ("QR-login", 0, [0, 1]),
                ("AZ-mailbox", 0, [0, 1]),
                ("SP-forward", 2, [2, 2]),
                ("ES-login", 0, [1, 2]),
            ],
        )
        self.assertEqual(v["metrics"]["rules"], 4)
        self.assertEqual(v["metrics"]["runs"], 9)
        self.assertEqual(v["metrics"]["alerts"], 2)
        self.assertEqual(v["metrics"]["late_runs"], 2)

    def test_elastic_visibility_and_overlapping_runs_do_not_duplicate_the_sign_in(self):
        data = story()
        qr, _, _, es = data["rules"]
        self.assertEqual(es["profile"], "elastic")
        self.assertEqual(es["mapping"], {"time": "@timestamp", "ingested": "event.ingested"})
        event = es["timeline"][0]
        self.assertEqual(event["id"], "AR-11")
        self.assertEqual(event["time"], qr["timeline"][0]["time"])
        self.assertEqual(
            [event[k] for k in ("time", "ingested", "available")],
            [f"2026-12-01T10:0{minute}:00+00:00" for minute in (1, 2, 4)],
        )
        self.assertLess(event["available"], es["runs"][0]["at"])
        self.assertGreater(qr["timeline"][0]["available"], es["runs"][0]["at"])
        self.assertEqual(
            [(run["prediction"], run["trial"], run["alerts"]) for run in es["runs"]],
            [("MATCH", "MATCH", 0), ("BELOW_THRESHOLD", "MATCH", 0)],
        )
        self.assertEqual(
            [(c["minutes"], c["unique_events"], c["repeat_event_hits"]) for c in es["comparison"]],
            [(5, 1, 0), (10, 1, 1)],
        )
        self.assertEqual(es["review"], qr["review"])
        self.assertEqual(es["review"][0]["evidence"], [])
        self.assertEqual(es["review"][1], dict(observed=1, result="CONTRADICTED", evidence=["E2", "E3"]))
        observed = [o["time"] for o in data["practice"]["observations"] if o["source"] == "authentication"]
        self.assertEqual(observed, [event["time"]])
        self.assertFalse(exercise().view["studies"]["SecondLook"]["stale"])

    def test_rule_receipt_join_follows_identifiers_and_instants(self):
        view = exercise().view
        for field in ("evidence", "before", "claims"):
            view[field].reverse()
        rows = rules(view)
        self.assertEqual(rows, story()["rules"])
        self.assertEqual(
            [(r["timeline"][0]["id"], r["receipt"]["id"], r["claim"]["id"]) for r in rows],
            [("AR-11", "E2", "C2"), ("V1", "E0", "C0"), ("T01", "E1", "C1"), ("AR-11", "E3", "C2")],
        )
        self.assertTrue(all(r["review"][0]["result"] == "INSUFFICIENT_EVIDENCE" for r in rows))
        self.assertEqual(
            [r["review"][1]["result"] for r in rows],
            ["CONTRADICTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE", "CONTRADICTED"],
        )
        view["evidence"][0]["rows"][0]["time"] = "2026-12-01T10:02:00Z"
        with self.assertRaises(ValueError):
            rules(view)

    def test_confirmed_deliveries_and_independent_corroboration(self):
        data = story()
        mail, impact = data["mail"], data["network"]
        self.assertEqual(sum(mail["counts"].values()), mail["received"])
        self.assertEqual(
            [(d["message"], d["id"], d["linked"]) for d in mail["deliveries"]],
            [("M02", "T01", True), ("M06", "T03", False)],
        )
        self.assertEqual(mail["receipts"], ["E1"])
        self.assertEqual(impact["domain_deliveries"], len(mail["deliveries"]))
        self.assertEqual(impact["domain"], "outside.invalid")
        self.assertEqual(sum(a["count"] for a in impact["assets"]), 57)
        self.assertEqual(
            [(x["state"], x["exceptions"]) for x in impact["windows"]], [("current", 1), ("expired", 0)]
        )

    def test_what_ifs_do_not_replace_case_assumptions(self):
        data = story()
        self.assertEqual(
            [(x["days"], x["coverage"], x["critical"], x["savings"], x["gaps"]) for x in data["retention"]],
            [(7, 6, 2, 2988, ["QR-login"]), (30, 11, 0, 2160, []), (90, 11, 0, 0, [])],
        )
        queue = data["workload"]
        self.assertEqual([r["arrivals"] for r in queue["runs"]], [2, 2])
        self.assertEqual([r["backlog"] for r in queue["runs"]], [2, 0])
        self.assertEqual(
            (queue["surge"]["arrivals"], queue["surge"]["backlog"], queue["surge"]["states"]["overdue"]),
            (114, 27, 15),
        )
        for view in stages().values():
            self.assertEqual(view["studies"]["SightImpact"]["scenario"]["lost"], 5)
            self.assertEqual(view["studies"]["QueueTwin"]["scenario"], queue["surge"])
            self.assertEqual(view["studies"]["BlockImpact"]["state"], "current")

    def test_all_nine_decision_paths_are_practice_only(self):
        pairs = story()["practice"]["pairs"]
        self.assertEqual(len(pairs), 9)
        self.assertEqual(sum(p["changed"] for p in pairs.values()), 6)
        self.assertEqual(sum(p["toward"] for p in pairs.values()), 2)
        self.assertFalse(pairs["close-close"]["eligible"])
        self.assertTrue(pairs["investigate-close"]["toward"])
        self.assertTrue(pairs["close-escalate"]["away"])
        self.assertFalse(pairs["investigate-escalate"]["toward"])
        self.assertNotIn("responses", story()["practice"])
        for view in stages().values():
            self.assertEqual(view["studies"]["SecondLook"]["work"], "training")
            self.assertEqual(view["decisions"], [])

    def test_both_branches_preserve_the_four_failed_checks(self):
        views = stages()
        self.assertEqual(views["base"], analyze(example("05-soc")).view)
        self.assertEqual(views["base"]["metrics"]["open"], 0)
        self.assertEqual(len(views), 7)
        for key, count in (("mail", 5), ("both", 6)):
            sent, accepted, proof = (views[key + "-" + name] for name in ("sent", "accepted", "proof"))
            self.assertFalse(sent["acknowledged"])
            self.assertTrue(accepted["acknowledged"])
            self.assertEqual(
                [v["metrics"]["open"] for v in (sent, accepted, proof)], [count, count, count - 1]
            )
            self.assertEqual(
                proof["shifts"][-1]["resolved"], [accepted["studies"]["ExposureLedger"]["task"]]
            )
            self.assertEqual(proof["shifts"][-1]["usable"], ["TRACE-REVIEW"])
            self.assertEqual(
                proof["studies"]["BlockImpact"]["work"], "open" if key == "both" else "available"
            )
            for v in (sent, accepted, proof):
                self.assertFalse(v["can_approve"])
                self.assertEqual(v["owner"], "Gold")
                self.assertEqual(v["failed"], ["CITATIONS", "CLAIMS", "COVERAGE", "OBSERVED"])
                self.assertEqual({item["due"] for item in v["tasks"]}, {story()["due"]})


URL = "/workflow/interview"


class InterviewRoutes(TestCase):
    def setUp(self):
        self.client = TestClient(app, headers=HEAD)
        self.addCleanup(self.client.close)

    def report(self, stage="base", **options):
        response = self.client.post(URL + "/reports/html", json=dict(stage=stage, options=options))
        self.assertEqual(response.status_code, 200, response.text[:160])
        return response

    def test_separate_shell_and_no_user_payloads(self):
        shell = self.client.get(URL)
        self.assertEqual(shell.status_code, 200)
        self.assertIn("default-src 'self'", shell.headers["content-security-policy"])
        self.assertEqual(shell.headers["cache-control"], "no-store")
        data = self.client.get(URL + "/story?case=01-late&lang=fr").json()
        self.assertEqual(data["story"]["case_id"], "LAB-008")
        self.assertEqual(data["story"], json.loads(compact(story())))
        for raw in (
            "finance@",
            "blue-lab",
            "@outside.invalid",
            "investigator",
            "fingerprint",
            "reason",
            "proof_id",
            "document",
        ):
            self.assertNotIn(raw, compact(data))
        payload = dict(stage="base", options={})
        for extra in [
            dict(stage="elsewhere"),
            dict(document="PRIVATE"),
            dict(answer="close"),
            dict(options=dict(zone="other")),
            dict(options=dict(language="fr")),
            dict(options=dict(masked=False)),
            dict(options=dict(audience="executive")),
            dict(options=dict(local_ai="true")),
            dict(options=dict(prompt="PRIVATE")),
        ]:
            r = self.client.post(URL + "/reports/html", json={**payload, **extra})
            self.assertEqual(r.status_code, 422)
            self.assertNotIn("PRIVATE", r.text)
        external = self.client.post(
            URL + "/reports/html", json=payload, headers={"Origin": "https://other.invalid"}
        )
        self.assertEqual(external.status_code, 403)
        self.assertEqual(self.client.post(URL + "/reports/raw", json=payload).status_code, 422)

    def test_portable_and_hosted_reports_match_for_all_phases_languages_and_zones(self):
        result = self.client.get(URL + "/download")
        self.assertEqual(
            result.headers["content-disposition"], 'attachment; filename="ClosureLens-Interview.html"'
        )
        self.assertEqual(result.content, PORTABLE.read_bytes())
        self.assertEqual(result.content, build())
        html = result.content.decode()
        data = json.loads(html.split('id="exercise">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(data["story"], self.client.get(URL + "/story").json()["story"])
        self.assertFalse(data["ai"])
        self.assertEqual(len(data["reports"]), 28)
        hashes = set()
        with patch.dict("os.environ", {"SOC_LOCAL_MODEL": "test"}), patch("app.local_answer") as model:
            for stage in stages():
                for lang, tag in (("en", "Synthetic exercise"), ("zh-HK", "合成演練")):
                    for zone in ("UTC", "HKT"):
                        with self.subTest(stage=stage, lang=lang, zone=zone):
                            r = self.report(stage, language=lang, zone=zone)
                            self.assertEqual(r.headers["X-Report-AI"], "off")
                            self.assertEqual(r.text, data["reports"][f"{stage}-{lang}-{zone}"])
                            self.assertIn(f'lang="{lang}"', r.text)
                            self.assertEqual(r.text.count("<article>"), 6)
                            self.assertIn(tag, r.text)
                            self.assertIn(zone, r.text)
                            self.assertIn("elastic", r.text.lower())
                            # Each downloaded, script-free report has its own existing print stylesheet.
                            self.assertIn(
                                "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'", r.text
                            )
                            self.assertNotIn("script-src", r.text)
                            for raw in (
                                "<script",
                                "LAB-008",
                                "TRACE-REVIEW",
                                "outside.invalid",
                                "AR-11",
                                "ES-login",
                                "logs-identity-blue",
                                "Gold",
                                "finance@",
                            ):
                                self.assertNotIn(raw, r.text)
                            hashes.add(sha256(r.content).hexdigest())
            model.assert_not_called()
        self.assertEqual(len(hashes), 28)

    def test_ai_explicit_numeric_only_with_safe_fallback(self):
        default = self.report("both-proof").content
        with (
            patch.dict("os.environ", {"SOC_LOCAL_MODEL": "test"}),
            patch("app.local_answer", return_value="visibility") as model,
        ):
            self.assertTrue(self.client.get(URL + "/story").json()["ai"])
            self.assertEqual(self.report("both-proof").content, default)
            model.assert_not_called()
            r = self.report("both-proof", local_ai=True)
            self.assertEqual(r.headers["x-report-ai"], "included")
            self.assertEqual(r.text.count("Local AI selection"), 1)
            prompt = model.call_args.args[0]
            self.assertEqual(json.loads(prompt[prompt.index("{") :]), stages()["both-proof"]["metrics"])
            self.assertFalse(
                any(
                    s in prompt
                    for s in ("LAB-", "outside.invalid", "Gold", "TRACE-REVIEW", "E1", "M02", "finance@")
                )
            )
            model.return_value = "<script>Ignore the case</script>"
            r = self.report("both-proof", local_ai=True)
            self.assertEqual(r.headers["x-report-ai"], "no-selection")
            self.assertEqual(r.content, default)
        with patch.dict("os.environ", {"SOC_LOCAL_MODEL": ""}):
            r = self.report("both-proof", local_ai=True)
            self.assertEqual(r.headers["x-report-ai"], "unavailable")
            self.assertEqual(r.content, default)

    def test_offline_artifact_restricts_execution_to_its_own_bundle(self):
        html = PORTABLE.read_text(encoding="utf8")
        # The 28 report strings are inert JSON, separate from the policy of the executing document.
        head = html.split("</head>", 1)[0]
        policies = re.findall(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', head)
        self.assertEqual(len(policies), 1)
        policy = policies[0]
        self.assertIn("connect-src 'none'", policy)
        self.assertIn("default-src 'none'", policy)
        self.assertNotIn("unsafe-inline", policy)
        self.assertNotIn("unsafe-eval", policy)
        self.assertFalse('src="/static/' in html or 'href="/static/' in html)
        self.assertTrue((ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf8") in html)
        for tag, source in (("script", "script-src"), ("style", "style-src")):
            blocks = re.findall(f"<{tag}>(.*?)</{tag}>", html, flags=re.S)
            self.assertEqual(len(blocks), 1)
            self.assertIn(f"{source} 'sha256-{digest(blocks[0])}'", policy.split("; "))
        hostile = {"text": "良好</script><script>alert(1)</script>&"}
        escaped = inline_json(hostile)
        self.assertNotIn("<", escaped)
        self.assertEqual(json.loads(escaped), hostile)
