from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json
from unittest import TestCase
from fastapi.testclient import TestClient

from app import app, examples
from engine import analyze, POLICIES
from test_runtime import HEAD, upload, PROFILES


class ClosureQuality(TestCase):
    def setUp(self):
        self.c = TestClient(app)
        self.samples = list(examples()["cases"].values())
        self.case = self.samples[-1]
        self.case["investigator"] = "Analyst A"

    def move(self, case, action="approve", **extra):
        trail = analyze(case)["review"]
        move = dict(
            fingerprint=trail["fingerprint"],
            head=trail["head"],
            reviewer="Analyst B",
            action=action,
            reason="Control reviewed",
        )
        return self.c.post("/decision", headers=HEAD, json=dict(case=case, move={**move, **extra}))

    def test_all_policies_require_evidence_for_both_checks(self):
        self.assertEqual(len(POLICIES), 12)
        for key, checks in POLICIES.items():
            case = deepcopy(self.case)
            case["policy"] = key
            for i, (source, action) in enumerate(checks.items()):
                case["evidence"][i]["source"] = source
                case["claims"][i].update(source=source, action=action)
            r = analyze(case)
            self.assertTrue(all(r["gates"].values()), key)
            self.assertEqual(r["quality"], 100)
            case["claims"].pop()
            self.assertFalse(analyze(case)["gates"]["REQUIRED"])
            self.assertEqual(self.move(case).status_code, 422)

    def test_high_score_cannot_override_mandatory_gates(self):
        for edit in (
            dict(unresolved=["Contact owner"]),
            dict(statements=[dict(claim_id="C0", count=2, origin="model")]),
        ):
            case = {**self.case, **edit}
            r = analyze(case)
            self.assertEqual(r["quality"], 100)
            self.assertTrue(r["blockers"])
            self.assertEqual(self.move(case).status_code, 422)

    def test_unlinked_draft_and_changed_support(self):
        case = self.samples[0]
        case["statements"] = [dict(claim_id="C0", count=0), dict(claim_id="unknown", count=0)]
        r = analyze(case)
        self.assertEqual(r["previous"]["statements"][0]["result"], "SUPPORTED")
        self.assertEqual([x["result"] for x in r["statements"]], ["CONTRADICTED", "UNLINKED"])
        self.assertEqual(r["claims"][0]["uncited"], ["EV-01"])

    def test_gap_attestations_clip_union_and_only_apply_at_confirmation(self):
        g = dict(
            finding_id="F1",
            case_id=self.case["case_id"],
            source="mfa",
            type="telemetry_gap",
            status="confirmed",
            start="2026-12-01T09:59:00Z",
            end="2026-12-01T10:02:00Z",
            confirmed_at="2026-12-01T10:08:00Z",
            evidence_refs=["Audit-1"],
        )
        self.case["confirmed_gaps"] = [
            g,
            dict(g, finding_id="F2", start="2026-12-01T10:01:00Z", end="2026-12-01T10:03:00Z"),
        ]
        r = analyze(self.case)
        self.assertFalse(r["previous"]["blockers"])
        self.assertEqual(r["claims"][1]["result"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(len(r["coverage"]["mfa"]), 1)
        self.assertEqual(r["sources"][1]["coverage_pct"], 40)
        for field, value in (
            ("case_id", "other"),
            ("status", "suspected"),
            ("source", "other"),
            ("evidence_refs", []),
        ):
            with self.assertRaises(ValueError):
                analyze({**self.case, "confirmed_gaps": [{**g, field: value}]})

    def test_approval_separation_rationale_and_checksum(self):
        for invalid in (
            dict(reviewer=" analyst a "),
            dict(reason=" "),
            dict(reviewer=" "),
            dict(fingerprint="wrong"),
        ):
            self.assertEqual(self.move(self.case, **invalid).status_code, 422)
        approved = self.move(self.case).raise_for_status().json()["case"]
        self.assertEqual(analyze(approved)["review"]["state"], "approve")
        approved["unresolved"] = ["New issue"]
        self.assertEqual(analyze(approved)["review"]["state"], "stale")
        self.assertEqual(self.move(approved).status_code, 422)
        returned = self.move(approved, "return").raise_for_status().json()["case"]
        self.assertEqual(analyze(returned)["review"]["state"], "return")
        returned["decisions"][0]["reason"] = "modified"
        with self.assertRaises(ValueError):
            analyze(returned)

    def test_link_context_exact_id_and_time_with_no_automatic_gaps(self):
        detection = self.c.get("/handoff/sample").json()
        case = self.samples[0]
        baseline = analyze(case)
        r = analyze(dict(case, detection=detection))
        self.assertEqual(r["handoff"][0]["late_matches"], [dict(event="EV-01", refs=["E2"])])
        self.assertEqual(r["gates"], baseline["gates"])
        detection["timeline"][0]["time"] = "2026-12-01T10:01:01Z"
        self.assertFalse(analyze(dict(case, detection=detection))["handoff"][0]["late_matches"])
        detection["timeline"][0]["time"] = 42
        reply = self.c.post("/analyze", headers=HEAD, json=dict(case, detection=detection))
        self.assertEqual(reply.status_code, 422)

    def test_detection_cannot_add_evidence(self):
        c = self.samples[0]
        current = analyze(c)
        report = self.c.get("/handoff/sample").json()
        for code in ("RUN_FAILED", "NO_TICKET", "INSUFFICIENT_EVIDENCE"):
            report["runs"][0]["result"] = code
            report["import_audit"]["complete"] = False
            report["import_audit"]["generated_ids"] = 1
            r = analyze(dict(c, detection=report))
            self.assertEqual(r["coverage"], current["coverage"])
            self.assertEqual(r["claims"], current["claims"])
            self.assertFalse(r["handoff"][0]["late_matches"])
        for change in ({"version": True}, {"related_replays": [{}]}, {"case_id": "other"}, {"runs": []}):
            with self.assertRaises(ValueError):
                analyze(dict(c, detection=dict(report, **change)))

    def test_cross_source_collision_is_only_a_warning(self):
        case = self.samples[0]
        case["evidence"][1]["events"] = [dict(case["evidence"][2]["events"][0], action="approved")]
        before = analyze(case)
        case["detection"] = self.c.get("/handoff/sample").json()
        after = analyze(case)
        self.assertFalse(after["handoff"][0]["late_matches"])
        self.assertEqual(after["handoff"][0]["ambiguous_events"], ["EV-01"])
        for key in ["claims", "coverage", "gates", "quality"]:
            self.assertEqual(before[key], after[key])
        team = self.c.post("/team", headers=HEAD, json={"cases": [case]}).raise_for_status().json()
        self.assertEqual(team["ambiguous"], 1)
        self.assertNotIn("EV-01", str(team))
        for lang, phrase in [("en", "cross-source"), ("zh-HK", "跨來源")]:
            doc = self.c.post(
                "/reports/html", headers=HEAD, json={"case": case, "options": {"language": lang}}
            ).raise_for_status()
            self.assertIn(phrase, doc.text)
            self.assertNotIn("EV-01", doc.text)

    def test_same_source_copies_still_link_to_one_event(self):
        case = self.samples[0]
        case["evidence"].append(dict(case["evidence"][2], id="E3"))
        case["detection"] = self.c.get("/handoff/sample").json()
        result = analyze(case)
        self.assertEqual(result["claims"][0]["observed"], 1)
        self.assertEqual(result["handoff"][0]["late_matches"], [dict(event="EV-01", refs=["E2", "E3"])])
        self.assertFalse(result["handoff"][0]["ambiguous_events"])

    def test_generated_counts_and_repeated_references_require_validation(self):
        case = self.samples[0]
        report = self.c.get("/handoff/sample").json()
        case["detection"] = report
        for invalid in [False, 0.0, -1, "0"]:
            report["import_audit"]["generated_ids"] = invalid
            with self.assertRaises(ValueError):
                analyze(case)
        report["import_audit"].pop("generated_ids")
        self.assertFalse(analyze(case)["handoff"][0]["late_matches"])
        report["runs"][0]["late"] = ["EV-01", "EV-01"]
        with self.assertRaises(ValueError):
            analyze(case)

    def test_each_profile_import_forces_human_review_and_preserves_source(self):
        for key in PROFILES:
            obj = upload(key)
            obj.target = "evidence"
            obj.settings = dict(
                id="external",
                source="authentication",
                status="complete",
                start=self.case["start"],
                end=self.case["end"],
                received=self.case["as_of"],
            )
            result = (
                self.c.post("/import", headers=HEAD, json=dict(case=self.case, upload=obj.model_dump()))
                .raise_for_status()
                .json()
            )
            self.assertEqual(result["review"]["claims"][0]["result"], "CONTRADICTED")
            self.assertEqual(result["case"]["evidence"][-1]["profile"], key)
            self.assertEqual(len(self.case["evidence"]), 2)

    def test_sentinel_partial_result_is_downgraded(self):
        o = upload("sentinel")
        o.data = json.dumps(dict(json.loads(o.data), error={"code": "PartialError"}))
        o.target = "evidence"
        evidence = self.case["evidence"].pop(0)
        evidence.pop("events")
        o.settings = evidence
        body = (
            self.c.post("/import", headers=HEAD, json=dict(case=self.case, upload=o.model_dump()))
            .raise_for_status()
            .json()
        )
        self.assertEqual(body["case"]["evidence"][-1]["status"], "truncated")
        self.assertFalse(body["review"]["gates"]["COVERAGE"])

    def test_aggregate_excludes_people_and_deduplicates_cases(self):
        reply = self.c.post("/team", headers=HEAD, json=dict(cases=self.samples))
        self.assertEqual(reply.json()["blocked"], 5)
        self.assertEqual(reply.json()["changed"], 1)
        for key in ("Analyst A", "LAB-001", "EV-01", "example.invalid"):
            self.assertNotIn(key, reply.text)
        self.assertEqual(
            self.c.post("/team", headers=HEAD, json=dict(cases=[self.case, self.case])).status_code, 422
        )

    def test_masked_report_does_not_disclose_free_text(self):
        case = dict(self.case, subject="<svg onload='bad'>", unresolved=["PRIVATE-MESSAGE"])
        for language in ("en", "zh-HK"):
            reply = self.c.post(
                "/reports/html", headers=HEAD, json=dict(case=case, options=dict(language=language))
            )
            self.assertEqual(reply.status_code, 200)
            for marker in ("onload", "Analyst A", "PRIVATE-MESSAGE", self.case["case_id"]):
                self.assertNotIn(marker, reply.text)

    def test_team_reports_match_downloads_and_validate_before_rendering(self):
        for lang in ["en", "zh-HK"]:
            args = {
                "cases": list(examples()["cases"].values()),
                "options": {"language": lang, "zone": "HKT"},
            }
            result = self.c.post("/team/reports/html", headers=HEAD, json=args).raise_for_status()
            self.assertEqual(
                result.text, Path(f"samples/ClosureLens-team-{lang}.html").read_text(encoding="utf8")
            )
            self.assertIn("83.3%", result.text)
            self.assertEqual(result.headers["X-Report-AI"], "off")
            self.assertNotIn("LAB-001", result.text)
        duplicate = dict(self.case, case_id=self.case["case_id"] + " ")
        args["cases"] = [self.case, duplicate]
        with patch("app.print_pdf") as render_pdf:
            self.assertEqual(self.c.post("/team/reports/pdf", headers=HEAD, json=args).status_code, 422)
            render_pdf.assert_not_called()

    def test_stale_team_review_and_optional_model_only_receive_counts(self):
        recorded = self.move(self.case).raise_for_status().json()["case"]
        recorded["subject"] = "Subject removed from reports"
        recorded["unresolved"] = ["Keep this text private"]
        out = self.c.post("/team", headers=HEAD, json={"cases": [recorded]}).raise_for_status().json()
        self.assertEqual(out["decisions"]["stale"], 1)
        self.assertEqual(out["decisions"]["approve"], 0)
        with patch("app.local_answer", return_value="DECISIONS") as answer:
            doc = self.c.post(
                "/team/reports/html",
                headers=HEAD,
                json={"cases": [recorded], "options": {"local_ai": True}},
            ).raise_for_status()
            self.assertEqual(doc.headers["X-Report-AI"], "included")
            self.assertIn("Stale", doc.text)
            for marker in [
                "Subject removed from reports",
                "Keep this text private",
                "Analyst B",
                self.case["case_id"],
            ]:
                self.assertNotIn(marker, str(answer.call_args))
                self.assertNotIn(marker, doc.text)
