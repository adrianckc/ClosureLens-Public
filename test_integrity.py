"""Regression checks at the analyst-facing API. All inputs are synthetic."""

import json
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient

from app import app, examples
from engine import analyze
from test_runtime import HEAD


class Integrity(TestCase):
    def imported(self, data, *, profile="generic", mapping=None):
        case = deepcopy(self.control)
        settings = case["evidence"].pop(0)
        settings.pop("events")
        upload = dict(
            target="evidence", profile=profile, data=data, mapping=mapping or {}, settings=settings
        )
        return self.client.post("/import", headers=HEAD, json=dict(case=case, upload=upload))

    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        cases = examples()["cases"]
        self.control = dict(cases["06 Control"], investigator="Analyst A")
        self.late = dict(cases["01 Late evidence"], investigator="Analyst A")

    def decision(self, case, *, reviewer="Reviewer B", reason="Checked both exports", action="approve"):
        snapshot = analyze(case)["review"]
        move = dict(
            action=action,
            reviewer=reviewer,
            reason=reason,
            head=snapshot["head"],
            fingerprint=snapshot["fingerprint"],
        )
        return self.client.post("/decision", headers=HEAD, json=dict(case=case, move=move))

    def test_invisible_scope_cannot_pass_a_complete_control(self):
        case = deepcopy(self.control)
        case["additional_checks"] = {"audit log": "viewed"}
        case["claims"].append(dict(id="C2", source="audit log", action="viewed", count=0, refs=["E2"]))
        case["evidence"].append(dict(case["evidence"][0], id="E2", source="audit log"))
        self.assertEqual(self.decision(case).raise_for_status().json()["state"], "approve")
        hidden = dict(case, subject="\u200b")
        self.assertEqual(self.client.post("/analyze", headers=HEAD, json=hidden).status_code, 422)
        case["additional_checks"] = {"audit log": " "}
        case["claims"][-1]["action"] = " "
        self.assertEqual(self.client.post("/analyze", headers=HEAD, json=case).status_code, 422)

    def test_partial_citation_identifies_the_unreferenced_window(self):
        case = deepcopy(self.control)
        first = case["evidence"][0]
        halfway = "2026-12-01T10:02:00Z"
        case["evidence"].append(dict(first, id="suffix", start=halfway))
        first["end"] = halfway
        result = analyze(case)
        self.assertEqual(result["claims"][0]["result"], "CITATION_GAP")
        missing = result["trace"]["missing"]
        self.assertEqual(missing["intervals"], {})
        self.assertEqual(missing["uncited"], {})
        self.assertEqual(missing["citation_intervals"], {"C0": [[halfway, case["end"]]]})
        case["claims"][0]["refs"].append("suffix")
        reviewed = analyze(case)
        self.assertEqual(reviewed["trace"]["missing"]["citation_intervals"], {})
        self.assertEqual(reviewed["claims"][0]["result"], "SUPPORTED")

    def test_gap_attestation_requires_distinct_visible_source_references(self):
        for refs in (["\u200b"], ["A", "A"], [" proof "]):
            case = deepcopy(self.control)
            case["confirmed_gaps"] = [
                dict(
                    finding_id="G",
                    case_id=case["case_id"],
                    type="telemetry_gap",
                    source="authentication",
                    start=case["start"],
                    end=case["end"],
                    confirmed_at=case["reviewed"],
                    status="confirmed",
                    evidence_refs=refs,
                )
            ]
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                analyze(case)

    def test_normalized_profile_labels_match_the_host(self):
        from closurelens_review.core import PROFILE_NAMES
        from formats import PROFILES

        self.assertEqual(PROFILE_NAMES, set(PROFILES))

    def test_documented_csv_replays_the_json_case_without_a_server(self):
        fixture = Path(__file__).parent / "docs" / "fixtures" / "late-sign-in.csv"
        data = fixture.read_text(encoding="utf-8")
        case = self.control
        settings = dict(
            id="E2",
            source="authentication",
            start=case["start"],
            end=case["end"],
            received="2026-12-01T10:08:00Z",
            status="partial",
        )
        upload = dict(target="evidence", profile="generic", data=data, settings=settings)
        response = self.client.post("/import", headers=HEAD, json=dict(case=case, upload=upload))
        result = response.raise_for_status().json()
        self.assertEqual(result["audit"]["rows"], 1)
        self.assertEqual(
            result["review"]["trace"]["receipts"][-1]["import_hash"], result["audit"]["file_sha256"]
        )
        original = analyze(self.late)
        for key in ("metrics", "changes", "gates", "blockers", "claims"):
            self.assertEqual(result["review"][key], original[key], key)

    def test_pending_confirmations_carry_through_team_and_dashboard_reports(self):
        from test_workflow import intake
        from workflow.api import example

        w = example("03-clear")
        gap = dict(
            finding_id="G9",
            case_id=w.review["case_id"],
            type="telemetry_gap",
            source="mfa",
            start=w.review["start"],
            end=w.review["end"],
            confirmed_at="2026-12-01T12:00:00Z",
            status="confirmed",
            evidence_refs=["outage-check"],
        )
        w.review["confirmed_gaps"] = [gap]
        team = self.client.post("/team", headers=HEAD, json={"cases": [w.review]}).raise_for_status().json()
        self.assertEqual((team["blocked"], team["held"]), (1, 1))
        result = self.client.post("/workflow/start", headers=HEAD, json=intake(w)).raise_for_status().json()
        self.assertEqual(result["view"]["status"], "evidence")
        self.assertFalse(result["view"]["can_approve"])
        self.assertEqual(result["view"]["failed"], [])
        body = {key: result[key] for key in ("revision", "document")}
        for lang, text in (("en", "Advance the cutoff"), ("zh-HK", "推進覆核截點")):
            options = dict(language=lang, audience="technical")
            r = self.client.post("/workflow/reports/html", headers=HEAD, json=dict(body, options=options))
            self.assertIn(text, r.raise_for_status().text)
            self.assertNotIn("outage-check", r.text)
            r = self.client.post(
                "/team/reports/html",
                headers=HEAD,
                json={"cases": [w.review], "options": {"language": lang}},
            )
            self.assertIn(text, r.raise_for_status().text)

    def test_dashboard_findings_match_the_four_profile_graph_and_standalone_review(self):
        saved = self.client.get("/workflow/examples/05-soc").raise_for_status().json()
        payload = {k: saved[k] for k in ("document", "revision")}

        def export(kind):
            response = self.client.post(f"/workflow/export/{kind}", headers=HEAD, json=payload)
            return response.raise_for_status().json()

        findings = export("findings")
        trace = findings["trace"]
        self.assertEqual(findings, self.client.post("/analyze", headers=HEAD, json=export("review")).json())
        self.assertEqual(len(trace["facts"]), 3)
        self.assertEqual(trace["duplicate_rows"], 1)
        graph = saved["view"]["graph"]
        self.assertEqual(len(graph["events"]), len(trace["facts"]))
        for event, fact in zip(graph["events"], trace["facts"], strict=True):
            receipts = [saved["view"]["evidence"][j] for j in event["refs"]]
            self.assertEqual(receipts[0]["rows"][event["row"]]["id"], fact["event"])
            self.assertEqual(
                {r["profile"] for r in receipts},
                {trace["receipts"][j]["profile"] for j in fact["receipts"]},
            )
        self.assertNotIn('"trace":{', saved["document"])

    def test_optional_compact_projection_keeps_every_decision_and_clock_order(self):
        case = deepcopy(self.late)
        rows = case["evidence"][-1]["events"]
        rows.extend(
            [
                dict(id="F", action="failure", time="2026-12-01T18:01:00.000001+08:00"),
                dict(id="B", action="failure", time="2026-12-01T09:00:59-01:00"),
                dict(id="A", action="failure", time="2026-12-01T10:01:00Z"),
            ]
        )
        report = analyze(case)
        self.assertEqual([r["event"] for r in report["trace"]["facts"]], ["B", "A", "EV-01", "F"])
        report.pop("trace")
        self.assertEqual(analyze(case, include_trace=False), report)
        self.assertEqual(
            analyze(examples()["cases"]["01 Late evidence"])["review"]["fingerprint"],
            "e63dec4caf5f3475d6320ab09ff033b35a61757fbd65a8eff9e88bb81db9b80c",
        )

    def test_technical_report_shows_receipt_quality_without_raw_identifiers(self):
        case = deepcopy(self.late)
        case["evidence"].append(dict(case["evidence"][-1], id="LAB-PRIVATE", profile="elastic"))
        for language, marker in (("en", "Duplicate rows"), ("zh-HK", "重複行數")):
            options = dict(language=language, audience="technical", masked=True)
            result = self.client.post("/reports/html", headers=HEAD, json=dict(case=case, options=options))
            self.assertIn(marker, result.raise_for_status().text)
            for raw in ("LAB-PRIVATE", "EV-01", "LAB-001", self.late["subject"]):
                self.assertNotIn(raw, result.text)
            case_at_review = dict(case, as_of=case["reviewed"])
            held = self.client.post(
                "/reports/html", headers=HEAD, json=dict(case=case_at_review, options=options)
            ).raise_for_status()
            self.assertIn("Advance the cutoff" if language == "en" else "推進覆核截點", held.text)

    def test_trace_reconciles_receipts_with_one_fact_and_a_changed_verdict(self):
        case = deepcopy(self.late)
        case["evidence"][-1].update(profile="qradar", import_hash="1" * 64)
        copy = deepcopy(case["evidence"][-1])
        copy.update(id="E3", profile="elastic", received="2026-12-01T10:09:00Z", import_hash="2" * 64)
        copy["events"][0]["time"] = "2026-12-01T18:01:00+08:00"
        copy["events"] *= 2
        case["evidence"].insert(0, copy)
        response = self.client.post("/analyze", headers=HEAD, json=case).raise_for_status().json()
        self.assertEqual(response["metrics"], {"Claims": 2, "Supported": 1, "Changed": 1, "Blockers": 2})
        trace = response["trace"]
        self.assertEqual(trace["duplicate_rows"], 2)
        self.assertEqual(len(trace["facts"]), 1)
        fact = trace["facts"][0]
        self.assertEqual((fact["event"], fact["time"]), ("EV-01", "2026-12-01T10:01:00Z"))
        receipts = [trace["receipts"][i] for i in fact["receipts"]]
        self.assertEqual([r["id"] for r in receipts], ["E2", "E3"])
        self.assertEqual([r["profile"] for r in receipts], ["qradar", "elastic"])
        self.assertTrue(all(r["late"] for r in receipts))
        self.assertEqual(receipts[1]["import_hash"], "2" * 64)
        self.assertEqual(trace["judgments"][0]["verdict"], "CONTRADICTED")
        self.assertEqual(trace["judgments"][0]["cited"], ["E0"])
        self.assertEqual(trace["missing"]["uncited"], {"C0": ["EV-01"]})
        self.assertNotIn(self.late["subject"], json.dumps(trace))
        past = analyze(dict(case, as_of=self.late["reviewed"]))["trace"]
        self.assertFalse(past["facts"])
        self.assertEqual([e["id"] for e in past["receipts"]], ["E0", "E1"])
        self.assertNotIn("EV-01", json.dumps(past))
        self.assertNotIn("2" * 64, json.dumps(past))

    def test_invalid_numbers_in_embedded_json_and_jsonl_fail_even_in_unused_columns(self):
        ok = '{"id":"A","time":"2026-12-01T10:01:00Z","action":"failure","unused":0}'
        for number in ("NaN", "-Infinity", "1e999"):
            bad = ok.replace('"unused":0', '"unused":' + number)
            for raw in ("[" + bad + "]", ok + "\n" + bad):
                with self.subTest(number=number, lines=raw.count("\n")):
                    self.assertEqual(self.imported(raw).status_code, 422)
        self.imported(ok.replace('"unused":0', '"unused":"NaN"')).raise_for_status()

    def test_malformed_or_invisible_identifiers_cannot_look_like_zero_results(self):
        for data in (
            "id,time,action\n  ,2026-12-01T10:01:00Z,failure",
            "id,time,action\n EV-1,2026-12-01T10:01:00Z,failure",
            "id,time,action\nA,2026-12-01T10:01:00,failure",
            "id,time,action\nA,2026-12-01T10:05:00Z,failure",
            "id,time,action\nA,2026-12-01T10:01:00Z",
            "id,time,action\nA,2026-12-01T10:01:00Z,failure,extra",
        ):
            self.assertEqual(self.imported(data).status_code, 422)
        for field in ("claims", "evidence"):
            for key in ("  ", "\u200b", "E0\n", "\u202eE0"):
                case = deepcopy(self.control)
                case[field][0]["id"] = key
                with self.subTest(field=field, key=key), self.assertRaises(ValueError):
                    analyze(case)
        case = deepcopy(self.late)
        case["evidence"][-1]["events"][0]["id"] = "EV\u200b-01"
        with self.assertRaises(ValueError):
            analyze(case)

    def test_zero_rows_need_the_right_columns_and_an_explicit_attestation(self):
        for bad in (
            "unrelated,columns\n",
            "id,time\n",
            "no records found",
            "id,time,action,   \n",
            "id,action,action",
        ):
            with self.subTest(bad=bad):
                self.assertEqual(self.imported(bad).status_code, 422)
        wrong_table = '{"tables":[{"columns":["other"],"rows":[]}]}'
        self.assertEqual(self.imported(wrong_table, profile="sentinel").status_code, 422)
        for data, mapping in (
            ("\ufeffid,time,action\r\n", {}),
            ("ref,at,verb", {"id": "ref", "time": "at", "action": "verb"}),
            ("[]", {}),
        ):
            result = self.imported(data, mapping=mapping).raise_for_status().json()
            self.assertEqual(result["review"]["metrics"]["Supported"], 2)
            self.assertEqual(result["audit"]["rows"], 0)
        self.imported("id,devicetime,action", profile="qradar").raise_for_status()

    def test_citing_an_unavailable_query_does_not_borrow_another_receipts_coverage(self):
        for status in ("failed", "unavailable"):
            with self.subTest(status=status):
                case = deepcopy(self.control)
                case["evidence"].append(dict(case["evidence"][0], id="E9", status=status))
                self.assertEqual(analyze(case)["metrics"]["Supported"], 2)
                case["claims"][0]["refs"].append("E9")
                claim = analyze(case)["claims"][0]
                self.assertEqual(claim["result"], "CITATION_GAP")
                self.assertEqual(claim["invalid"], ["E9"])
                self.assertFalse(claim["citations_ok"])
                self.assertEqual(self.decision(case).status_code, 422)

    def test_cutoff_blocks_approval_without_leaking_future_content(self):
        pending = dict(self.late, as_of=self.late["reviewed"])
        now = analyze(pending)
        self.assertEqual(now["blockers"], [])
        self.assertEqual(now["claims"][0]["observed"], 0)
        self.assertNotIn("EV-01", json.dumps(now))
        self.assertEqual(self.decision(pending).status_code, 422)
        self.assertEqual(now["review"]["holds"], {"receipts": 1, "gaps": 0})
        self.assertEqual(self.decision(pending, action="return").status_code, 200)
        self.assertEqual(analyze(self.late)["review"]["holds"], {"receipts": 0, "gaps": 0})
        for language, phrase in (("en", "Advance the cutoff"), ("zh-HK", "推進覆核截點")):
            r = self.client.post(
                "/reports/html",
                headers=HEAD,
                json={"case": pending, "options": {"language": language, "masked": True}},
            )
            self.assertIn(phrase, r.raise_for_status().text)
            self.assertNotIn("EV-01", r.text)
        gap = dict(
            finding_id="G",
            case_id=self.control["case_id"],
            type="telemetry_gap",
            source="mfa",
            start=self.control["start"],
            end=self.control["end"],
            confirmed_at="2026-12-01T10:20:00Z",
            status="confirmed",
            evidence_refs=["A"],
        )
        future_gap = dict(self.control, confirmed_gaps=[gap])
        self.assertEqual(analyze(future_gap)["review"]["holds"], {"receipts": 0, "gaps": 1})
        self.assertEqual(self.decision(future_gap).status_code, 422)
        self.assertEqual(self.decision(future_gap, action="escalate").status_code, 200)
        scoped = dict(
            self.control,
            evidence=self.control["evidence"]
            + [
                dict(
                    self.control["evidence"][0],
                    id="other",
                    start=self.control["end"],
                    end="2026-12-01T10:07:00Z",
                    received="2026-12-01T11:00:00Z",
                )
            ],
        )
        self.assertEqual(self.decision(scoped).status_code, 200)

    def test_blank_glyphs_do_not_establish_a_review_identity_or_rationale(self):
        for symbol in ("\u2800", "\u3164", "\ufe0f", "\u034f", "\U000e0100", "\u115f", "\uffa0"):
            with self.subTest(symbol=ascii(symbol)):
                self.assertEqual(self.decision(self.control, reviewer=symbol).status_code, 422)
                self.assertEqual(self.decision(self.control, reason=symbol).status_code, 422)
                same = self.control["investigator"] + symbol
                self.assertEqual(self.decision(self.control, reviewer=same).status_code, 422)
        reviewer = "覆核員乙\U000e0100"
        outcome = self.decision(self.control, reviewer=reviewer).raise_for_status().json()
        self.assertEqual(outcome["case"]["decisions"][-1]["reviewer"], reviewer)

    def test_reviewer_identity_is_meaningful_and_distinct(self):
        from test_workflow import intake
        from workflow.api import example

        for label, enabled in (("\u200b", False), ("\ufeff", False), ("...", False), ("調查員甲", True)):
            with self.subTest(investigator=label):
                workspace = example("03-clear")
                workspace.review["investigator"] = label
                started = self.client.post("/workflow/start", headers=HEAD, json=intake(workspace))
                self.assertIs(started.raise_for_status().json()["view"]["can_approve"], enabled)
        for name in ("Ａｎａｌｙｓｔ  Ａ", "Analyst\u200b A", "Analyst\tA", "\u200b"):
            with self.subTest(name=name):
                self.assertEqual(self.decision(self.control, reviewer=name).status_code, 422)
        self.assertEqual(self.decision(self.control, reason="\u200b").status_code, 422)
        self.assertEqual(self.decision(dict(self.control, investigator="\u200b")).status_code, 422)
        self.assertEqual(self.decision(self.control, reviewer="覆核員乙").json()["state"], "approve")
