"""Exercise the stateless dashboard over its public API and the native three-engine boundary."""

import json
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app
from engine import POLICIES
from formats import PROFILES
from stage_exchange import checksum
from test_runtime import encoded
from verify_engines import verify
from workflow.api import ROOT, SAMPLES, example
from workflow.core import analyze, compact

HEAD = {"X-Local-Review": "1"}
NOW = datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


def body(response):
    return {k: response[k] for k in ("document", "revision")}


def packet(name, case, tenant="blue-lab", subject="demo@example.invalid"):
    data = dict(
        format="soc-stage/v1",
        tool=name,
        case_id=case["case_id"],
        case=case,
        subject=subject,
        tenant=tenant,
    )
    return compact(dict(data, sha256=checksum(data)))


def intake(w):
    return dict(
        subject=w.review["subject"],
        tenant=w.tenant,
        confirmed=True,
        detection=packet("MissedSignal", w.detection, w.tenant, w.review["subject"]),
        review=packet("ClosureLens", w.review, w.tenant, w.review["subject"]),
        shift=packet("ShiftTrace", w.shift, w.tenant, w.review["subject"]),
    )


def receipt(profile="generic", data=None):
    return dict(
        kind="evidence",
        confirmed=True,
        cutoff="2026-12-01T10:21:00Z",
        upload=dict(
            target="evidence",
            profile=profile,
            data=data or compact(encoded(profile)),
            path="payload.items" if profile == "custom" else None,
            settings=dict(
                id="Eplus",
                source="authentication",
                start="2026-12-01T10:00:00Z",
                end="2026-12-01T10:05:00Z",
                received="2026-12-01T10:20:00Z",
                status="partial",
            ),
        ),
    )


def assignment(**kw):
    return dict(
        dict(
            kind="handover",
            shift_id="S2",
            at="2026-12-01T13:00:00Z",
            owner="Gold",
            due="2026-12-01T19:00:00Z",
            note="Verify incoming events.",
            confirmed=True,
        ),
        **kw,
    )


def proof(items, **kw):
    return dict(
        dict(
            kind="resolve",
            shift_id="S3",
            at="2026-12-01T14:00:00Z",
            owner="Gold",
            proof_id="R1",
            source="Validation record",
            received="2026-12-01T13:50:00Z",
            event="2026-12-01T13:40:00Z",
            reason="Checked receipts.",
            items=items,
        ),
        **kw,
    )


def decision(**kw):
    return dict(
        dict(kind="decision", action="approve", reviewer="Reviewer B", reason="All receipts reviewed."),
        **kw,
    )


class Workflow(TestCase):
    def setUp(self):
        self.client = TestClient(app, headers=HEAD)
        self.addCleanup(self.client.close)
        time_patch = patch("extensions.datetime")
        clock = time_patch.start()
        self.addCleanup(time_patch.stop)
        clock.now.return_value = NOW

    def sample(self, key="01-late"):
        r = self.client.get("/workflow/examples/" + key)
        self.assertEqual(200, r.status_code, r.text[:200])
        return r.json()

    def send(self, path, payload, status=200):
        response = self.client.post("/workflow/" + path, json=payload)
        self.assertEqual(status, response.status_code, response.text[:250])
        return response

    def preview(self, d, a, status=200):
        return self.send("preview", dict(body(d), change=a), status).json()

    def test_pin_and_config(self):
        verify()
        r = self.client.get("/workflow/config").json()
        self.assertEqual(len(r["profiles"]), 12)
        self.assertEqual(len(r["policies"]), 12)
        self.assertEqual(set(r["samples"]), set(SAMPLES))
        self.assertEqual(self.client.get("/workflow/examples/unknown").status_code, 404)

    def test_files_in_sample_catalog_can_be_resumed_and_queued_directly(self):
        files = []
        for key in SAMPLES:
            saved = (ROOT / "workflow_samples" / f"{key}.json").read_text(encoding="utf8")
            self.assertEqual(self.send("open", {"document": saved}).json(), self.sample(key))
            files.append(saved)
        self.assertEqual(self.send("queue", {"documents": files}).json()["metrics"]["cases"], len(SAMPLES))

    def test_actual_replay_context_and_reassessment(self):
        view = self.sample()["view"]
        self.assertEqual(view["failed"], ["CITATIONS", "CLAIMS", "OBSERVED"])
        self.assertEqual(view["handoff"][0]["late_matches"], [dict(event="EV-01", refs=["E2"])])
        self.assertEqual((view["metrics"]["original_quality"], view["metrics"]["quality"]), (100, 75))
        self.assertEqual(view["rules"][0]["runs"][1]["trial"], "MATCH")
        self.assertEqual(view["metrics"]["open"], 0)
        self.assertEqual(view["metrics"]["new_work"], 3)
        self.assertIsNone(view["rules"][0]["runs"][0]["ticket"])

    def test_mixed_rule_isolation_and_shared_dependency(self):
        d = self.sample("02-mixed")
        v = d["view"]
        self.assertEqual([x["profile"] for x in v["rules"]], ["qradar", "sentinel", "splunk"])
        self.assertEqual(v["metrics"]["runs"], 7)
        self.assertTrue(v["shared"])
        self.assertIn("COVERAGE", v["failed"])
        newer = self.preview(d, dict(kind="trial", rule=1, minutes=12))
        after = newer["view"]["rules"]
        self.assertEqual((after[0], after[2]), (v["rules"][0], v["rules"][2]))
        self.assertEqual(after[1]["comparison"][1]["minutes"], 12)
        self.assertEqual(newer["base"], d["revision"])
        self.assertEqual(d, self.sample("02-mixed"))
        self.preview(d, dict(kind="trial", rule=3, minutes=12), 422)

    def test_inputs_need_explicit_scope(self):
        w = example("01-late")
        raw = intake(w)
        expected = self.sample()
        self.assertEqual(self.send("start", raw).json(), expected)
        for name, value in [
            ("confirmed", False),
            ("tenant", "Other"),
            ("subject", "Other"),
            ("review", raw["detection"]),
            ("detection", raw["detection"].replace("Entra", "Other")),
            ("review", raw["review"].replace("soc-stage/v1", "soc-stage/v2")),
        ]:
            self.send("start", dict(raw, **{name: value}), 422)
        raw.update(review=compact(w.review), shift=compact(w.shift), detection=compact(w.detection))
        self.assertEqual(self.send("start", raw).json(), expected)
        self.send("start", dict(raw, shift=compact(dict(w.shift, case_id="lab-001"))), 422)
        self.send("start", dict(raw, review=compact(dict(w.review, subject="different"))), 422)
        self.send("start", dict(raw, shift=compact(dict(w.shift, tenant="different"))), 422)

    def test_native_round_trip_and_stale_attachment(self):
        for key in SAMPLES:
            d = self.sample(key)
            files = {k: self.send("export/" + k, body(d)).text for k in ("detection", "review", "shift")}
            linked = self.send("export/replay", body(d)).json()
            self.assertEqual(json.loads(files["review"])["detection"], linked)
            findings = self.send("export/findings", body(d)).json()
            self.assertEqual(findings["handoff"], d["view"]["handoff"])
            self.assertIn("trace", findings)
            native = self.client.post("/analyze", json=json.loads(files["review"])).raise_for_status()
            self.assertEqual(findings, native.json())
            self.assertEqual(self.send("export/draft", body(d)).json()["work"], d["view"]["tasks"])
            join = dict(**files, tenant=d["view"]["tenant"], subject=d["view"]["subject"], confirmed=True)
            if d["view"]["studies"]:
                join["studies"] = [
                    self.send(f"analyses/{name}/stage", body(d)).text for name in d["view"]["studies"]
                ]
                self.send("start", dict(join, studies=[]), 422)
            self.assertEqual(self.send("start", join).json(), d)
            self.send(
                "start", dict(join, detection=compact(dict(json.loads(files["detection"]), trial=17))), 422
            )

    def test_integrity_continuity_and_opaque_large_ids(self):
        w = example("01-late")
        w.detection["rows"][0]["id"] = 9007199254740993
        d = self.send("start", intake(w)).json()
        self.assertEqual(
            json.loads(d["document"])["workspace"]["detection"]["rows"][0]["id"], 9007199254740993
        )
        d = self.preview(d, dict(kind="trial", rule=0, minutes=9))
        d = self.preview(d, dict(kind="reviewer", investigator="Analyst C"))
        self.assertEqual(len(d["history"]), 2)
        restored = self.send("open", {"document": d["document"]}).json()
        self.assertEqual(restored, {k: v for k, v in d.items() if k != "base"})
        self.send("open", {"document": d["document"].replace("Analyst C", "Analyst D")}, 422)
        tampered = json.loads(d["document"])
        del tampered["sha256"]
        tampered["history"][-1]["before"] = "1" * 64
        self.send("open", {"document": compact(dict(tampered, sha256=checksum(tampered)))}, 422)
        self.send("export/review", dict(body(d), revision="1" * 64), 409)
        self.preview(d, dict(kind="trial", rule=0, minutes=9), 422)

    def test_create_every_policy_without_manufacturing_evidence(self):
        w = example("03-clear")
        for policy, checks in POLICIES.items():
            with self.subTest(policy=policy):
                p = dict(
                    tenant=w.tenant,
                    subject=w.review["subject"],
                    confirmed=True,
                    detection=packet("MissedSignal", w.detection),
                    policy=policy,
                    investigator="Analyst A",
                    owner="Blue",
                    severity="medium",
                    counts={k: 0 for k in checks},
                    **{k: w.review[k] for k in ("start", "end", "reviewed", "as_of")},
                )
                v = self.send("begin", p).json()["view"]
                self.assertIn("COVERAGE", v["failed"])
                self.assertFalse(v["evidence"] or v["acknowledged"])
                self.assertEqual(v["status"], "accept")
        for field, val in [
            ("counts", {}),
            ("confirmed", False),
            ("as_of", w.review["reviewed"]),
            ("start", "2026-12-01T10:00:00"),
            ("policy", "unknown"),
        ]:
            self.send("begin", dict(p, **{field: val}), 422)

    def test_twelve_actual_siem_shapes_reach_both_engines(self):
        d = self.sample("03-clear")
        for profile in PROFILES:
            with self.subTest(profile=profile):
                # Replay the exported event against the existing predicate. No visibility clock supplied.
                payload = compact(encoded(profile))
                data = dict(
                    kind="events",
                    rule=0,
                    source="Lab",
                    profile=profile,
                    confirmed=True,
                    data=payload,
                    mapping={"outcome": "action", "time": PROFILES[profile][1]},
                    path="payload.items" if profile == "custom" else None,
                    complete=True,
                )
                a = self.preview(d, data)
                rule = a["view"]["rules"][0]
                self.assertEqual(rule["profile"], profile)
                self.assertEqual(rule["runs"][0]["prediction"], "INSUFFICIENT_EVIDENCE")
                self.assertEqual(rule["timeline"][0]["id"], "EV-1")
                self.assertEqual(a["view"]["metrics"]["quality"], 100)
                b = self.preview(a, receipt(profile))
                self.assertEqual(b["view"]["claims"][0]["observed"], 1)
                self.assertEqual(b["view"]["evidence"][-1]["profile"], profile)
                self.assertIn("OBSERVED", b["view"]["failed"])

    def test_partial_export_cannot_be_upgraded_to_complete(self):
        d = self.sample("03-clear")
        data = compact(dict(encoded("splunk"), messages=["truncated"]))
        pay = receipt("splunk", data)
        pay["upload"]["settings"]["status"] = "complete"
        a = self.preview(d, pay)
        self.assertEqual(a["view"]["evidence"][-1]["status"], "truncated")
        replace = dict(
            kind="events",
            rule=0,
            confirmed=True,
            source="Sample",
            profile="splunk",
            data=data,
            mapping={"outcome": "action"},
            complete=True,
        )
        view = self.preview(d, replace)["view"]
        self.assertFalse(view["rules"][0]["coverage"])
        self.preview(d, dict(replace, confirmed=False), 422)
        self.preview(d, dict(pay, confirmed=False), 422)
        self.preview(d, dict(pay, cutoff="2026-12-01T10:19:00Z"), 422)

    def test_unknown_ambiguous_and_generated_ids_never_count_as_corroboration(self):
        w = example("01-late")
        w.detection["runs"][1].pop("alerts")
        record = w.review["evidence"][-1]
        w.review["evidence"].append(
            dict(record, id="F", source="mfa", events=[dict(record["events"][0], action="timeout")])
        )
        v = analyze(w).view
        self.assertEqual(v["metrics"]["ambiguous"], 1)
        self.assertEqual(v["metrics"]["unknown_alerts"], 1)
        self.assertEqual(v["metrics"]["links"], 0)
        w.review["evidence"].pop()
        w.detection["rows"][1].pop("id")
        self.assertEqual(analyze(w).view["metrics"]["links"], 0)

    def test_failed_check_is_never_bypassed_by_high_score(self):
        d = self.sample()
        change = dict(kind="claim", id="C0", count=1, refs=["E0", "E2"])
        self.preview(d, dict(change, refs=["E1"]), 422)
        after = self.preview(d, change)
        self.assertEqual(after["view"]["metrics"]["quality"], 100)
        self.assertEqual(after["view"]["failed"], ["OBSERVED"])
        self.preview(after, decision(), 422)
        self.assertEqual(self.preview(after, decision(action="escalate"))["view"]["status"], "escalated")
        self.assertEqual(self.preview(after, decision(action="return"))["view"]["status"], "returned")

    def test_proposed_handover_is_explicit_preserves_deadlines_and_does_not_duplicate(self):
        d = self.sample()
        for bad in (
            dict(confirmed=False),
            dict(at="2026-12-01T12:00:00Z"),
            dict(due=None),
            dict(shift_id="S1"),
        ):
            self.preview(d, assignment(**bad), 422)
        proposed = self.preview(d, assignment())
        v = proposed["view"]
        self.assertEqual((len(v["tasks"]), v["pending"], v["acknowledged"]), (3, [], False))
        self.assertEqual(v["status"], "accept")
        self.assertEqual(len(v["covered"]), 3)
        self.preview(proposed, dict(kind="acknowledge", owner="Slate"), 422)
        received = self.preview(proposed, dict(kind="acknowledge", owner="gold"))
        self.assertEqual(received["view"]["status"], "assigned")
        again = self.preview(
            received, assignment(shift_id="S3", at="2026-12-01T14:00:00Z", due=None, owner="Mint")
        )
        self.assertEqual(again["view"]["tasks"], v["tasks"])
        clock = self.preview(again, dict(kind="clock", at="2026-12-01T20:00:00Z"))
        self.assertEqual(clock["view"]["metrics"]["overdue"], 3)
        self.assertEqual(self.sample(), d)

    def test_recurring_failure_gets_a_new_task_only_after_resolution(self):
        a = self.preview(self.sample(), assignment())
        first = a["view"]["covered"]["CITATIONS"]
        b = self.preview(a, dict(kind="acknowledge", owner="Gold"))
        c = self.preview(b, dict(kind="claim", id="C0", count=1, refs=["E0", "E2"]))
        d = self.preview(c, proof([first]))
        reverted = self.preview(d, dict(kind="claim", id="C0", count=0, refs=["E0"]))
        self.assertEqual(reverted["view"]["pending"], ["CITATIONS"])
        reopened = self.preview(reverted, assignment(shift_id="S4", at="2026-12-01T15:00:00Z"))
        self.assertNotEqual(reopened["view"]["covered"]["CITATIONS"], first)
        self.assertEqual(reopened["view"]["shifts"][2]["resolved"], [first])
        self.assertEqual(len(reopened["view"]["tasks"]), 3)
        self.assertEqual(reopened["view"]["covered"]["CLAIMS"], a["view"]["covered"]["CLAIMS"])

    def test_fix_claim_resolve_only_corrected_checks_with_proof(self):
        d = self.preview(self.sample(), assignment())
        item = d["view"]["covered"]["CITATIONS"]
        self.preview(d, proof([item]), 422)
        d = self.preview(d, dict(kind="acknowledge", owner="Gold"))
        self.preview(d, proof([item]), 422)
        d = self.preview(d, dict(kind="claim", id="C0", count=1, refs=["E0", "E2"]))
        for edits in [dict(received="2026-12-01T15:00:00Z"), dict(owner="Blue"), dict(items=[item, item])]:
            self.preview(d, dict(proof([item]), **edits), 422)
        done = self.preview(d, proof([item]))
        self.assertEqual(done["view"]["shifts"][-1]["resolved"], [item])
        self.assertEqual(len(done["view"]["tasks"]), 2)
        self.assertEqual(done["view"]["failed"], ["OBSERVED"])

    def test_omitted_work_returns_and_blocks_approval(self):
        d = self.sample("04-carry")
        self.assertEqual(d["view"]["metrics"]["quality"], 100)
        self.assertEqual(d["view"]["metrics"]["omitted"], 2)
        self.preview(d, decision(), 422)
        after = self.preview(d, assignment(shift_id="S5", at="2026-12-02T14:00:00Z", due=None))
        self.assertEqual(after["view"]["metrics"]["omitted"], 0)
        self.assertEqual(after["view"]["metrics"]["overdue"], 2)
        self.assertEqual(after["view"]["tasks"], d["view"]["tasks"])
        self.assertEqual(after["view"]["shifts"][-1]["severity"], "high")

    def test_close_requires_current_approval_assigned_owner_and_reopens_on_late_evidence(self):
        d = self.sample("03-clear")
        finish = dict(
            kind="close",
            confirmed=True,
            shift_id="S2",
            at=(NOW + timedelta(minutes=1)).isoformat(),
            owner="Blue",
            reason="Confirmed decision and custody",
        )
        self.preview(d, finish, 422)
        self.preview(d, decision(reviewer="analyst a"), 422)
        approved = self.preview(d, decision())
        self.assertEqual(approved["view"]["status"], "approved")
        self.preview(approved, dict(finish, confirmed=False), 422)
        self.preview(approved, dict(finish, owner="Other"), 422)
        self.preview(approved, dict(finish, at="2026-12-10T12:00:00Z"), 422)
        closed = self.preview(approved, finish)
        self.assertEqual(closed["view"]["status"], "closed")
        self.assertTrue(closed["view"]["shifts"][-1]["decision_supported"])
        self.assertEqual(len(closed["view"]["evidence"]), 2)
        self.assertTrue(
            json.loads(closed["document"])["workspace"]["shift"]["evidence"][0]["id"].startswith(
                "CL-approval-"
            )
        )
        reopened = self.preview(closed, receipt())
        self.assertEqual(reopened["view"]["status"], "recheck")
        self.assertEqual(reopened["view"]["decision"]["state"], "stale")
        self.preview(reopened, dict(finish, shift_id="S3"), 422)

    def test_post_approval_work_forces_new_review_after_resolution(self):
        d = self.preview(self.sample("03-clear"), decision())
        assigned = self.preview(
            d,
            assignment(
                at="2027-01-01T01:00:00Z", due="2027-01-01T03:00:00Z", extra_task="Verify new ticket"
            ),
        )
        received = self.preview(assigned, dict(kind="acknowledge", owner="Gold"))
        a = self.preview(
            received,
            proof(
                ["Follow-up-S2"],
                at="2027-01-01T02:00:00Z",
                event="2027-01-01T01:20:00Z",
                received="2027-01-01T01:22:00Z",
            ),
        )
        self.assertEqual(a["view"]["status"], "recheck")
        self.preview(a, decision(), 422)

    def test_stored_bilingual_workflow_briefs_match_the_current_engine(self):
        d = body(self.sample())
        for language in ("en", "zh-HK"):
            result = self.send("reports/html", dict(d, options=dict(language=language, zone="HKT")))
            artifact = ROOT / "samples" / "workflow" / f"workflow-{language}"
            self.assertEqual(result.text, artifact.with_suffix(".html").read_text(encoding="utf8"))
            pdf = artifact.with_suffix(".pdf").read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-1024:])

    def test_reports_keep_case_text_and_identifiers_out_in_both_languages(self):
        w = example("01-late")
        w.review["investigator"] = "⚠ SECRET@example.invalid"
        w.detection["source"] = "<script>LOCAL_SECRET</script>"
        w.shift["shifts"][0]["note"] = "PRIVATE_NOTE"
        data = body(self.send("start", intake(w)).json())
        with patch("app.local_answer", side_effect=AssertionError("Unexpected AI")):
            for lang in ("en", "zh-HK"):
                for audience, pages in [("full", 4), ("technical", 3), ("executive", 1)]:
                    r = self.send(
                        "reports/html",
                        dict(data, options=dict(language=lang, audience=audience, zone="HKT")),
                    )
                    self.assertIn(
                        "SOC 調查流程" if lang == "zh-HK" else "SOC investigation workflow", r.text
                    )
                    self.assertEqual(r.text.count("<article>"), pages)
                    self.assertEqual(r.headers["X-Report-AI"], "off")
                    if pages > 1:
                        self.assertIn("18:15:00", r.text)
                    for value in (
                        "SECRET",
                        "PRIVATE_NOTE",
                        "<script",
                        "blue-lab",
                        "LAB-001",
                        "EV-01",
                        "@example.invalid",
                        data["revision"],
                    ):
                        self.assertNotIn(value, r.text)
        self.send("reports/html", dict(data, options=dict(masked=False)), 422)

    def test_ai_sees_only_fixed_aggregate_fields_and_cannot_write_content(self):
        d = self.sample()
        payload = dict(body(d), options=dict(local_ai=True))
        with patch("app.local_answer", return_value="<script>PRIVATE</script>") as ai:
            r = self.send("reports/html", payload)
            self.assertEqual(r.headers["X-Report-AI"], "no-selection")
            self.assertNotIn("PRIVATE", r.text)
            prompt = ai.call_args.args[0]
            for value in ("Entra", "EV-01", "LAB-001", "blue-lab", "Analyst A", "example.invalid"):
                self.assertNotIn(value, prompt)
            self.assertEqual(json.loads(prompt[prompt.index("{") :]), d["view"]["metrics"])
        with patch("app.local_answer", return_value="visibility"):
            r = self.send("reports/html", payload)
            self.assertEqual(r.headers["X-Report-AI"], "included")
            self.assertEqual(r.text.count("Local AI selection"), 1)
        with patch.dict("os.environ", {"SOC_LOCAL_MODEL": ""}):
            r = self.send("reports/html", payload)
            self.assertEqual(r.headers["X-Report-AI"], "unavailable")
        self.assertEqual(self.sample(), d)

    def test_queue_ranks_saved_versions_and_preserves_input_order_for_aliases(self):
        docs = [self.sample(key)["document"] for key in SAMPLES]
        result = self.send("queue", dict(documents=docs)).json()
        self.assertEqual(result["rows"][0]["case_id"], "LAB-004")
        self.assertEqual(result["rows"][0]["index"], 3)
        self.assertEqual(result["rows"][0]["reason"], "overdue")
        self.assertEqual(result["rows"][-1]["case_id"], "LAB-003")
        self.assertEqual(result["profiles"]["sentinel"], 5)
        self.assertEqual(result["profiles"]["splunk"], 2)
        self.assertEqual(result["metrics"]["overdue_cases"], 1)
        self.assertEqual(result["metrics"]["failed_cases"], 3)
        self.assertEqual(result["metrics"]["unassigned_checks"], 11)
        self.assertEqual(result["metrics"]["mailbox_checks"], 1)
        self.assertEqual(result["metrics"]["connected_cases"], 1)
        self.assertEqual(result["metrics"]["open_tasks"], 3)
        self.assertNotEqual(result["first"], result["last"])
        for row in result["rows"]:
            self.assertEqual(row["revision"], json.loads(docs[row["index"]])["sha256"])

    def test_queue_rejects_mixed_tenants_duplicate_cases_bad_files_and_excess(self):
        case = self.sample()
        w = example("03-clear")
        w.tenant = w.shift["tenant"] = "tenant-b"
        other = self.send("start", intake(w)).json()["document"]
        first = case["document"]
        revision = self.preview(case, dict(kind="trial", rule=0, minutes=20))["document"]
        for docs in ([], [first, other], [first, revision], [first, "{}"], [first] * 21):
            self.send("queue", dict(documents=docs), 422)
            self.send("queue/reports/html", dict(documents=docs, options={}), 422)

    def test_queue_brief_is_masked_and_keeps_distinct_case_denominators(self):
        docs = [self.sample(key)["document"] for key in SAMPLES]
        with patch("app.local_answer", side_effect=AssertionError("Unexpected AI")):
            for lang in ("en", "zh-HK"):
                response = self.send(
                    "queue/reports/html", dict(documents=docs, options=dict(language=lang, zone="HKT"))
                )
                self.assertIn("SOC case queue" if lang == "en" else "SOC 個案佇列", response.text)
                self.assertLess(response.text.index("F04"), response.text.index("F03"))
                self.assertIn("HKT", response.text)
                self.assertNotIn("blue-lab", response.text)
                self.assertNotIn("LAB-", response.text)
                self.assertNotIn("demo@example", response.text)
                self.assertNotIn("Mint", response.text)
                self.assertIn("Sentinel</td><td>5</td>", response.text)

    def test_full_queue_reports_every_alias_once_and_does_not_leak_names(self):
        files = []
        for i in range(20):
            w = example("03-clear")
            for part in (w.detection, w.review, w.shift):
                part["case_id"] = f"PRIVATE-ID-{i}"
            files.append(self.send("start", intake(w)).json()["document"])
        rendered = self.send(
            "queue/reports/html", dict(documents=files, options=dict(audience="technical"))
        )
        self.assertEqual(rendered.text.count("<article>"), 4)
        for i in range(1, 21):
            self.assertEqual(rendered.text.count(f"<td>F{i:02d}</td>"), 1)
        self.assertNotIn("PRIVATE-ID", rendered.text)

    def test_advance_review_independently_and_preserve_shift_bound(self):
        w = example("01-late")
        w.review["evidence"][-1]["received"] = "2026-12-01T10:30:00Z"
        d = self.send("start", intake(w)).json()
        self.assertEqual(d["view"]["metrics"]["links"], 0)
        self.assertEqual(d["view"]["evidence"][-1]["rows"], [])
        self.preview(d, decision(), 422)
        self.assertEqual(d["view"]["metrics"]["deferred"], 1)
        self.assertEqual(d["view"]["status"], "evidence")
        n = self.preview(d, dict(kind="clock", at="2026-12-01T10:30:00Z", include_review=True))
        self.assertEqual(n["view"]["metrics"]["links"], 1)
        self.assertEqual(n["view"]["shift_as_of"], d["view"]["shift_as_of"])
        later = self.preview(n, dict(kind="clock", at="2026-12-01T14:30:00Z", include_review=True))
        self.assertEqual(later["view"]["as_of"], later["view"]["shift_as_of"])
        self.preview(later, dict(kind="clock", at="2026-12-01T10:30:00Z", include_review=True), 422)

    def test_guards_and_malformed_cases(self):
        self.assertEqual(
            self.client.post(
                "/workflow/start", json={}, headers={"Origin": "https://outside.invalid"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/workflow/open", content="x" * 4_000_001, headers={"Content-Type": "application/json"}
            ).status_code,
            413,
        )
        r = intake(example("01-late"))
        for raw in (
            "{}",
            '{"key":2,"key":3}',
            '{"x":1e999}',
            r'{"k":"\ud800"}',
            "[[]]",
            '{"case_id":"LAB-001","related_rules":null}',
        ):
            self.send("start", dict(r, detection=raw), 422)
        for k, v in [("tenant", " blue-lab"), ("subject", "\\t"), ("subject", "\\n")]:
            self.send("start", dict(r, **{k: v}), 422)
        self.send("preview", dict(body(self.sample()), change={"kind": "unknown"}), 422)
