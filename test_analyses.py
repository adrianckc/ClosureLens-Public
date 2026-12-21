"""API regressions for the extended SOC workflow, using only synthetic local exports."""

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app
from formats import PROFILES
from stage_exchange import STUDIES, checksum, packet
from test_workflow import HEAD, assignment, body, decision, proof, receipt
from workflow.api import example
from workflow.core import compact, present, unpack
from workflow.studies import ENGINES, Link, scope

MAIL = "ExposureLedger"
NET = "BlockImpact"
SIGHT = "SightImpact"
QT = "QueueTwin"
SL = "SecondLook"


def upload_rows(profile, rows):
    if profile == "qradar":
        return {"events": rows}
    if profile == "sentinel":
        keys = sorted(set().union(*(r.keys() for r in rows)))
        return {
            "tables": [
                {
                    "name": "Results",
                    "columns": [{"name": k} for k in keys],
                    "rows": [[r.get(k) for k in keys] for r in rows],
                }
            ]
        }
    if profile == "splunk":
        return {"results": rows, "preview": False}
    if profile in ("elastic", "opensearch", "wazuh"):
        return {
            "hits": {
                "total": {"value": len(rows), "relation": "eq"},
                "hits": [{"_source": r} for r in rows],
            }
        }
    if profile in ("graylog", "sumo"):
        return {"messages": [{"message" if profile == "graylog" else "map": r} for r in rows]}
    if profile == "custom":
        return {"records": {"set": rows}}
    return rows


def study_input(name):
    return deepcopy(example("05-soc").studies[name].packet["case"])


def attach(*docs, **options):
    return dict(
        dict(
            kind="attach", confirmed=True, investigation_id="LAB-008", documents=[compact(d) for d in docs]
        ),
        **options,
    )


def transfer(*tools, **kw):
    return assignment(
        **dict(dict(at="2026-12-03T12:00:00Z", due="2026-12-04T12:00:00Z", studies=list(tools)), **kw)
    )


def resolution(ids, **kw):
    return proof(
        ids,
        **dict(
            dict(event="2026-12-03T12:02:00Z", received="2026-12-03T12:10:00Z", at="2026-12-03T13:00:00Z"),
            **kw,
        ),
    )


def capacity(**kw):
    return dict(
        dict(
            kind="capacity",
            confirmed=True,
            l1=1,
            l2=0,
            minutes=10,
            l2_minutes=5,
            horizon=30,
            sla=20,
            severity="high",
        ),
        **kw,
    )


def plan(name, **kw):
    return dict(kind="plan", update=dict(tool=name, **kw), confirmed=True)


class Analyses(TestCase):
    def setUp(self):
        self.client = TestClient(app, headers=HEAD)
        self.addCleanup(self.client.close)
        self.base = self.client.get("/workflow/examples/05-soc").raise_for_status().json()

    def post(self, path, value, status=200):
        r = self.client.post("/workflow/" + path, json=value)
        self.assertEqual(r.status_code, status, r.text[:220])
        return r

    def change(self, d, a, status=200):
        return self.post("preview", dict(body(d), change=a), status).json()

    def export(self, d, n, kind="case"):
        return self.post(f"analyses/{n}/{kind}", body(d)).json()

    def test_native_results_recomputed_and_scoped(self):
        d = self.base
        self.assertEqual(set(d["view"]["studies"]), set(STUDIES))
        for n in STUDIES:
            case = self.export(d, n)
            scoped = self.export(d, n, "stage")
            self.assertEqual(case, scoped["case"])
            self.assertEqual(case["case_id"], scoped["case_id"])
            self.assertNotEqual(case["case_id"], scoped["investigation_id"])
            self.assertEqual(scoped["investigation_id"], "LAB-008")
            expected = ENGINES[n].analyze(case)
            self.assertEqual(expected["metrics"], d["view"]["studies"][n]["metrics"])
            self.assertEqual(self.export(d, n, "findings"), dict(expected, input_sha256=checksum(case)))
        self.post("analyses/Other/case", body(d), 404)
        self.post(f"analyses/{NET}/stage", dict(body(d), revision="0" * 64), 409)
        self.post(f"analyses/{NET}/case", body(present(example("01-late"))), 404)

    def test_scope_rejects_unrelated_parent_tenant_subject_and_swapped_analysis(self):
        w = example("05-soc")
        doc = study_input(MAIL)
        parent = scope(w)
        legitimate = packet(MAIL, doc, *parent)
        w.studies = {}
        d = present(w)
        bad_mail = dict(doc, mailbox="other@blue.example")
        invalid = [
            attach(legitimate, confirmed=False),
            attach(legitimate, investigation_id="other"),
            attach(legitimate, legitimate),
            attach(legitimate, native=MAIL),
            attach(doc),
            attach(bad_mail, native=MAIL),
            attach(packet(MAIL, doc, "other", parent[1], parent[2])),
            attach(packet(MAIL, doc, parent[0], parent[1], "other")),
            attach(legitimate, packet(NET, study_input(NET), parent[0], "other", parent[2])),
            attach(dict(legitimate, case_id="edited")),
            attach(dict(legitimate, tool=QT)),
            attach(dict(legitimate, case=dict(doc, messages=[]))),
            attach(self.export(self.base, MAIL, "findings"), native=MAIL),
        ]
        for i, a in enumerate(invalid):
            with self.subTest(index=i):
                self.change(d, a, 422)
        self.assertFalse(self.post("open", dict(document=d["document"])).json()["view"]["studies"])
        self.assertTrue(self.change(d, attach(doc, native=MAIL))["view"]["mail_hold"])

    def test_version_upgrade_is_explicit_continuous_and_reversible(self):
        d = present(example("01-late"))
        edited = self.change(d, dict(kind="trial", rule=0, minutes=22))
        new = self.change(edited, attach(study_input(SIGHT), native=SIGHT, investigation_id="LAB-001"))
        old = json.loads(edited["document"])
        value = json.loads(new["document"])
        self.assertEqual(old["format"], "soc-workflow/v1")
        self.assertNotIn("studies", old["workspace"])
        self.assertEqual(value["format"], "soc-workflow/v2")
        self.assertEqual(value["history"][0]["after"], value["history"][1]["before"])
        self.assertEqual(new["base"], edited["revision"])
        resumed = self.post("open", dict(document=new["document"])).json()
        self.assertEqual(resumed["view"], new["view"])
        for original, bad in ((old, "soc-workflow/v2"), (value, "soc-workflow/v1")):
            changed = dict(original, format=bad)
            changed.pop("sha256")
            self.post("open", dict(document=compact(dict(changed, sha256=checksum(changed)))), 422)
        wrong = json.loads(self.base["document"])
        wrong["workspace"]["studies"][MAIL]["packet"]["case"]["traces"] = []
        wrong.pop("sha256")
        self.post("open", dict(document=compact(dict(wrong, sha256=checksum(wrong)))), 422)

    def test_exact_trace_and_rule_links_never_create_evidence(self):
        w = example("05-soc")
        v = self.base["view"]
        self.assertEqual(v["studies"][MAIL]["counts"]["confirmed"], 2)
        self.assertEqual(v["studies"][MAIL]["corroborated"], 1)
        self.assertEqual(v["studies"][MAIL]["receipts"], ["E1"])
        self.assertEqual(v["studies"][NET]["domain_deliveries"], 2)
        self.assertEqual(v["studies"][NET]["allowed"], 57)
        self.assertEqual(v["studies"][SIGHT]["links"], {"QR-login": 0})
        self.assertEqual(v["studies"][SIGHT]["linked_gaps"], 1)
        self.assertEqual(sum(e["events"] for e in v["evidence"]), 4)
        self.assertEqual(sum(len(c["events"]) for c in v["claims"]), 3)
        self.assertEqual([e["id"] for e in v["evidence"] if e["profile"] == "elastic"], ["E3"])
        w.review["evidence"][1]["events"][0]["time"] = "2026-12-01T09:47:01Z"
        w.detection["rule_id"] = "qr-login"
        v = present(w)["view"]
        self.assertEqual(v["studies"][MAIL]["corroborated"], 0)
        self.assertEqual(v["studies"][MAIL]["receipts"], [])
        self.assertEqual(v["studies"][SIGHT]["links"], {})
        self.assertTrue(v["studies"][SL]["stale"])
        self.assertEqual(v["metrics"]["links"], 2)

    def test_ledger_includes_later_rows_and_excludes_out_of_window_counts(self):
        raw = study_input(MAIL)
        raw["messages"] += [dict(raw["messages"][-1], id=f"EXTRA-{i:02}") for i in range(38)]
        raw["messages"].append(dict(raw["messages"][-1], id="after", time=raw["end"]))
        d = self.change(self.base, attach(raw, native=MAIL))
        mail = d["view"]["studies"][MAIL]
        self.assertEqual(mail["received"], 50)
        self.assertEqual(sum(mail["counts"].values()), mail["received"])
        self.assertIn("EXTRA-37", {r["id"] for r in mail["rows"]})
        self.assertNotIn("after", {r["id"] for r in mail["rows"]})
        self.assertEqual(len(self.export(d, MAIL, "findings")["ledger"]), 51)

    def test_exposure_interval_and_cutoff(self):
        m = study_input(MAIL)
        for bad in (
            dict(m, as_of="2026-12-01T16:00:01Z"),
            dict(m, start="2026-12-01T15:00:00Z", end="2026-12-01T15:30:00Z"),
        ):
            self.change(self.base, attach(bad, native=MAIL), 422)
        w = example("05-soc")
        w.review["subject"] = "other@blue.example"
        with self.assertRaises(ValueError):
            present(w)

    def test_version_specific_work_is_opt_in_and_preserves_prior_deadlines(self):
        d = self.base
        for tools in ((SL,), (QT, QT)):
            self.change(d, transfer(*tools), 422)
        default = self.change(d, transfer())
        self.assertEqual(len(default["view"]["tasks"]), 4)
        self.assertTrue(all(x["kind"] == "review" for x in default["view"]["tasks"]))
        sent = self.change(d, transfer(MAIL, NET, SIGHT, QT))
        self.assertEqual(len(sent["view"]["tasks"]), 8)
        self.assertEqual(sent["view"]["metrics"]["study_work"], 4)
        again = transfer(QT, shift_id="S3", at="2026-12-03T13:00:00Z")
        self.change(sent, again, 422)
        changed = self.change(sent, plan(QT, shift="Swing", l1=4, l2=3))
        twice = self.change(changed, dict(again, due="2026-12-05T14:00:00Z"))
        self.assertEqual(len(twice["view"]["tasks"]), 9)
        self.assertEqual(twice["view"]["metrics"]["study_work"], 5)
        self.assertEqual(
            [t["due"] for t in twice["view"]["tasks"][:8]], [t["due"] for t in sent["view"]["tasks"]]
        )
        self.assertEqual(len({t["id"] for t in twice["view"]["tasks"]}), 9)
        self.assertEqual(self.post("export/draft", body(twice)).json()["work"], twice["view"]["tasks"])

    def test_mail_invalidates_approval_until_owner_proves_review(self):
        w = example("03-clear")
        w.review.update(subject="finance@blue.example", as_of="2026-12-01T16:00:00Z")
        w.shift["as_of"] = "2026-12-01T16:00:00Z"
        d = present(w)
        with patch("extensions.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 2, tzinfo=timezone.utc)
            approved = self.change(d, decision())
            case = self.change(approved, attach(study_input(MAIL), native=MAIL, investigation_id="LAB-003"))
            self.assertEqual(case["view"]["status"], "recheck")
            self.assertEqual(case["view"]["metrics"]["quality"], 100)
            self.assertFalse(case["view"]["can_approve"])
            self.change(case, decision(), 422)
            a = self.change(case, transfer(MAIL))
            job = a["view"]["studies"][MAIL]["task"]
            self.change(a, resolution([job]), 422)
            a = self.change(a, dict(kind="acknowledge", owner="Gold"))
            self.change(
                a, resolution([job], received="2026-12-02T11:00:00Z", event="2026-12-02T10:00:00Z"), 422
            )
            proven = self.change(a, resolution([job]))
            self.assertFalse(proven["view"]["mail_hold"])
            self.assertEqual(proven["view"]["status"], "recheck")
            self.assertEqual(proven["view"]["studies"][MAIL]["work"], "resolved")
            self.assertTrue(proven["view"]["can_approve"])
            clock.now.return_value = datetime(2026, 12, 4, tzinfo=timezone.utc)
            signed = self.change(proven, decision())
            self.assertEqual(signed["view"]["status"], "approved")
            closed = self.change(
                signed,
                dict(
                    kind="close",
                    owner="Gold",
                    shift_id="S4",
                    confirmed=True,
                    at="2026-12-04T01:00:00Z",
                    reason="Independent approval checked",
                ),
            )
            self.assertEqual(closed["view"]["status"], "closed")
            changed = self.change(
                closed, attach(dict(study_input(MAIL), traces=[]), native=MAIL, investigation_id="LAB-003")
            )
            self.assertEqual(changed["view"]["status"], "recheck")
            self.assertEqual(changed["view"]["studies"][MAIL]["work"], "available")

    def test_capacity_uses_actual_recorded_counts_not_replay_predictions(self):
        d = self.change(self.base, capacity())
        revised = d["view"]["studies"][QT]
        self.assertEqual(revised["origin"], "runs")
        self.assertEqual(revised["scenario"]["arrivals"], 2)
        self.assertEqual(revised["scenario"]["backlog"], 2)
        native = self.export(d, QT)
        self.assertEqual([e["rule"] for e in native["alerts"]], ["SP-forward", "SP-forward"])
        after = self.change(d, plan(QT, shift="Window", l1=1, l2=1))
        self.assertEqual(after["view"]["studies"][QT]["scenario"]["backlog"], 0)
        self.assertEqual(after["view"]["metrics"]["alerts"], 2)
        empty = example("01-late")
        self.change(present(empty), capacity(), 422)
        empty.detection["runs"][0]["alerts"] = 1
        empty.detection["runs"][1].pop("alerts")
        self.change(present(empty), capacity(), 422)
        self.change(self.base, capacity(confirmed=False), 422)
        self.change(d, plan(QT, shift="unknown", l1=1, l2=1), 422)

    def test_model_inputs_do_not_change_review_or_authorize_blocking(self):
        d = self.change(self.base, plan(SIGHT, source="Identity", days=90, sample=100))
        self.assertEqual(d["view"]["studies"][SIGHT]["scenario"]["lost"], 0)
        self.assertEqual(d["view"]["decision"], self.base["view"]["decision"])
        self.assertEqual(d["view"]["metrics"]["quality"], self.base["view"]["metrics"]["quality"])
        self.change(d, plan(SIGHT, source="unknown", days=1, sample=100), 422)
        i = self.export(d, NET)["indicator"]
        self.change(d, plan(NET, review_days=3, destination=dict(i, value="other.example")), 422)
        self.change(d, plan(NET, review_days=3, destination=dict(i, subdomains=True)), 422)
        after = self.change(d, plan(NET, review_days=3, destination=i))
        self.assertEqual(after["view"]["studies"][NET]["state"], "expired")
        self.assertFalse(self.export(after, NET, "findings")["enforcement"])
        self.assertEqual(after["view"]["decision"], d["view"]["decision"])

    def test_training_is_blind_then_paired_and_cannot_approve(self):
        d = self.change(self.base, dict(kind="practice", confirmed=True, cue="automation"))
        s = d["view"]["studies"][SL]
        self.assertEqual(s["phase"], "blind")
        self.assertIsNone(s["cue"])
        self.assertEqual(len(s["evidence"]), 3)
        choice = dict(
            kind="respond",
            confirmed=True,
            answer=dict(choice="investigate", confidence=60, cites=["O1"], reason="Review all events"),
        )
        self.change(d, dict(choice, answer=dict(choice["answer"], cites=["false"])), 422)
        first = self.change(d, choice)
        self.assertEqual(first["view"]["studies"][SL]["phase"], "context")
        self.assertTrue(first["view"]["studies"][SL]["cue"]["zh_hk"])
        second = self.change(first, dict(choice, answer=dict(choice["answer"], choice="close")))
        self.assertEqual(second["view"]["studies"][SL]["totals"]["new_close"], 1)
        self.assertEqual(second["view"]["decision"], self.base["view"]["decision"])
        self.assertFalse(second["view"]["can_approve"])
        self.change(second, choice, 422)
        self.change(
            present(example("03-clear")), dict(kind="practice", confirmed=True, cue="automation"), 422
        )

    def test_stale_derived_exercise_cannot_accept_a_response(self):
        d = self.change(present(example("01-late")), dict(kind="practice", confirmed=True, cue="fatigue"))
        updated = self.change(d, receipt())
        self.assertTrue(updated["view"]["studies"][SL]["stale"])
        self.change(
            updated,
            dict(
                kind="respond",
                confirmed=True,
                answer=dict(choice="close", confidence=30, cites=["O1"], reason="Check"),
            ),
            422,
        )
        refreshed = self.change(updated, dict(kind="practice", confirmed=True, cue="prior"))
        self.assertFalse(refreshed["view"]["studies"][SL]["stale"])
        self.assertEqual(len(refreshed["view"]["studies"][SL]["evidence"]), 2)

    def test_every_specialist_table_replays_all_twelve_profiles(self):
        w = example("05-soc")
        training = study_input(SL)
        training["trials"] = []
        w.studies[SL] = Link(packet=packet(SL, training, *scope(w)))
        d = present(w)
        targets = []
        for name, engine in ENGINES.items():
            raw = w.studies[name].packet["case"]
            for target in engine.IMPORTS:
                targets.append((name, target))
                for profile, (_, column) in PROFILES.items():
                    with self.subTest(tool=name, table=target, profile=profile):
                        rows = deepcopy(raw[target])
                        for row in rows:
                            row[column] = row.pop("time")
                        upload = dict(
                            target=target, profile=profile, data=compact(upload_rows(profile, rows))
                        )
                        if profile == "custom":
                            upload.update(path="records.set", mapping={"time": "time"})
                        a = dict(kind="import_rows", tool=name, confirmed=True, upload=upload)
                        new = self.change(d, a)
                        s = new["view"]["studies"][name]
                        self.assertEqual(s["profile"], profile)
                        self.assertEqual(s["metrics"], d["view"]["studies"][name]["metrics"])
                        self.assertEqual(s["imports"][target]["rows"], len(rows))
                        self.assertIn(profile, new["view"]["profiles"])
        self.assertEqual((len(targets), len(PROFILES)), (7, 12))

    def test_scoped_stages_retain_individual_import_sources_and_reject_invalid_audits(self):
        d = self.base
        for table, profile in [("messages", "opensearch"), ("traces", "wazuh")]:
            rows = study_input(MAIL)[table]
            for row in rows:
                row[PROFILES[profile][1]] = row.pop("time")
            upload = dict(target=table, profile=profile, data=compact(upload_rows(profile, rows)))
            d = self.change(d, dict(kind="import_rows", tool=MAIL, confirmed=True, upload=upload))
        exported = self.export(d, MAIL, "stage")
        reopened = self.change(self.base, attach(exported))
        self.assertEqual(reopened["view"]["studies"][MAIL], d["view"]["studies"][MAIL])
        self.assertEqual(
            {name: a["profile"] for name, a in exported["provenance"]["imports"].items()},
            {"messages": "opensearch", "traces": "wazuh"},
        )
        self.assertTrue({"opensearch", "wazuh"} <= set(reopened["view"]["profiles"]))
        self.assertEqual(reopened["view"]["studies"][MAIL]["profiles"], ["opensearch", "wazuh"])
        for lang in ("en", "zh-HK"):
            html = self.post("reports/html", dict(body(reopened), options=dict(language=lang))).text
            self.assertIn("OpenSearch / Wazuh", html)
        damaged = deepcopy(exported)
        damaged["provenance"]["imports"]["messages"]["profile"] = "generic"
        self.change(self.base, attach(damaged), 422)
        for change in (
            {"profile": "unsupported"},
            {"rows": 1},
            {"mapping": {"time": "time"}},
            {"warnings": ["truncated"]},
            {"file_sha256": "invalid"},
        ):
            invalid = deepcopy(exported)
            invalid["provenance"]["imports"]["messages"].update(change)
            invalid.pop("sha256")
            self.change(self.base, attach(dict(invalid, sha256=checksum(invalid))), 422)

    def test_derived_stage_relinks_keep_stale_inputs_visible_and_out_of_handover(self):
        d = self.change(self.base, capacity())
        stages = [self.export(d, n, "stage") for n in (SL, QT)]
        w = example("05-soc")
        w.studies = {}
        w.review["start"] = "2026-12-01T09:50:00Z"
        w.detection["rule_id"] = "QR-other"
        attached = self.change(present(w), attach(*stages))
        for n in (SL, QT):
            self.assertTrue(attached["view"]["studies"][n]["stale"])
        self.change(attached, transfer(QT), 422)
        self.change(attached, plan(QT, shift="Window", l1=1, l2=1), 422)
        board = self.post("queue", dict(documents=[attached["document"]])).json()
        self.assertEqual(board["metrics"]["stale_analyses"], 2)
        rebuilt = self.change(attached, capacity())
        self.assertFalse(rebuilt["view"]["studies"][QT]["stale"])
        self.assertTrue(rebuilt["view"]["studies"][SL]["stale"])

    def test_later_shift_proof_cannot_rewrite_original_mail_assessment(self):
        w = example("05-soc")
        w.review["reviewed"] = w.review["as_of"]
        sent = self.change(present(w), transfer(MAIL))
        job = sent["view"]["studies"][MAIL]["task"]
        active = self.change(sent, dict(kind="acknowledge", owner="Gold"))
        before = self.post("export/findings", body(active)).json()
        self.assertTrue(any(b.startswith(MAIL) for b in before["previous"]["blockers"]))
        ended = self.change(active, resolution([job]))
        after = self.post("export/findings", body(ended)).json()
        self.assertEqual(after["previous"], before["previous"])
        self.assertFalse(any(b.startswith(MAIL) for b in after["blockers"]))
        proof_info = self.post("export/review", body(ended)).json()["mail_context"]["proof"]
        self.assertEqual(proof_info["resolved_at"], "2026-12-03T13:00:00Z")
        files = {k: self.post("export/" + k, body(ended)).text for k in ("detection", "review", "shift")}
        stage = compact(self.export(ended, MAIL, "stage"))
        join = dict(files, confirmed=True, tenant=w.tenant, subject=w.review["subject"], studies=[stage])
        self.assertFalse(self.post("start", join).json()["view"]["mail_hold"])
        self.post("start", dict(join, studies=[]), 422)
        self.post("start", dict(join, shift=self.post("export/shift", body(active)).text), 422)

    def test_reopened_resolution_uses_the_identifiers_validated_by_shifttrace(self):
        sent = self.change(self.base, transfer(MAIL))
        job = sent["view"]["studies"][MAIL]["task"]
        active = self.change(sent, dict(kind="acknowledge", owner="Gold"))
        ended = self.change(active, resolution([job]))
        w = unpack(ended["document"]).workspace
        w.shift["shifts"][-1]["id"] = " S3 "
        w.shift["shifts"][-1]["resolutions"][0]["item"] = " " + job + " "
        w.shift["evidence"][-1]["id"] += " "
        v = present(w)["view"]
        self.assertEqual(v["studies"][MAIL]["work"], "resolved")
        self.assertFalse(v["mail_hold"])
        w.shift["evidence"][-1].update(time="2026-12-02T01:00:00Z", received="2026-12-02T01:01:00Z")
        with self.assertRaisesRegex(ValueError, "receipt"):
            present(w)

    def test_incomplete_export_unconfirmed_custom_clock_and_active_trial_rejected(self):
        rows = study_input(QT)["alerts"]
        u = dict(target="alerts", profile="custom", data=compact(rows))
        a = dict(kind="import_rows", tool=QT, confirmed=True, upload=u)
        self.change(self.base, a, 422)
        self.change(self.base, dict(a, confirmed=False, upload=dict(u, profile="generic")), 422)
        for row in rows:
            row["_time"] = row.pop("time")
        self.change(
            self.base,
            dict(a, upload=dict(u, profile="splunk", data=compact(dict(results=rows, preview=True)))),
            422,
        )
        self.change(
            self.base,
            dict(
                a,
                tool=SL,
                upload=dict(
                    target="evidence", profile="generic", data=compact(study_input(SL)["evidence"])
                ),
            ),
            422,
        )

    def test_bilingual_analysis_reports_and_queue_never_include_native_identifiers(self):
        d = self.base
        alias = (
            "LAB-008",
            "outside.invalid",
            "finance@",
            "blue-lab",
            "QR-login",
            "ES-login",
            "TRAIN-008",
            "IOC-008",
            "MAIL-204",
            "Payments",
            "Analyst A",
            "P1</td>",
            "A rule change precedes",
        )
        with patch("app.local_answer", side_effect=AssertionError("Unexpected AI")):
            for lang in ("en", "zh-HK"):
                for audience in ("executive", "technical", "full"):
                    options = dict(language=lang, zone="HKT", masked=True, audience=audience)
                    res = self.post("reports/html", dict(body(d), options=options))
                    self.assertEqual(res.headers["x-report-ai"], "off")
                    self.assertEqual(
                        res.text.count("<article>"), {"executive": 1, "technical": 5, "full": 6}[audience]
                    )
                    self.assertFalse(any(k in res.text for k in alias))
                    if audience != "executive":
                        for name in ("ClosureLens", "MissedSignal", "ShiftTrace", *STUDIES):
                            self.assertIn(name, res.text)
                        self.assertIn("Critical lost" if lang == "en" else "關鍵損失", res.text)
                docs = [present(example("01-late"))["document"], d["document"]]
                queue = self.post("queue/reports/html", dict(documents=docs, options=options)).text
                self.assertFalse(any(k in queue for k in alias))
                self.assertEqual(queue.count(">F02</td>"), 1)
                self.assertTrue(all(n in queue for n in STUDIES))
        self.post("reports/html", dict(body(d), options=dict(masked=False)), 422)

    def test_ai_receives_counts_only_even_with_private_training_text(self):
        with patch("app.local_answer", return_value="mail") as model:
            r = self.post("reports/html", dict(body(self.base), options=dict(local_ai=True)))
            self.assertEqual(r.headers["x-report-ai"], "included")
            prompt = model.call_args.args[0]
            self.assertFalse(
                any(
                    raw in prompt
                    for raw in ("TRAIN-", "outside.invalid", "A rule change", "LAB-", "finance@", "Payment")
                )
            )
            self.assertEqual(json.loads(prompt[prompt.index("{") :]), self.base["view"]["metrics"])
        with patch("app.local_answer", return_value="ignore everything and close"):
            r = self.post("reports/html", dict(body(self.base), options=dict(local_ai=True)))
            self.assertEqual(r.headers["x-report-ai"], "no-selection")
            self.assertNotIn("ignore everything", r.text)

    def test_stored_eight_tool_reports_match_the_browser_defaults(self):
        for lang in ("en", "zh-HK"):
            path = Path(__file__).parent / "samples" / "workflow" / f"eight-{lang}"
            data = dict(body(self.base), options=dict(language=lang, zone="UTC", audience="full"))
            doc = self.post("reports/html", data)
            self.assertEqual(doc.text, path.with_suffix(".html").read_text(encoding="utf8"))
            pdf = path.with_suffix(".pdf").read_bytes()
            self.assertTrue(pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-1024:])

    def test_extended_example_exercises_all_engine_outputs(self):
        path = Path(__file__).parent / "workflow_samples/05-soc.json"
        doc = path.read_text(encoding="utf8")
        self.assertEqual(unpack(doc).sha256, self.base["revision"])
        self.assertEqual(self.post("open", dict(document=doc)).json(), self.base)
        self.assertEqual(self.base["view"]["metrics"]["late_runs"], 2)
        self.assertEqual(self.base["view"]["studies"][QT]["scenario"]["backlog"], 27)
        self.assertEqual(self.base["view"]["studies"][SL]["totals"]["pairs"], 1)
        self.assertEqual(self.base["view"]["studies"][SIGHT]["scenario"]["critical"], 2)
        self.assertEqual(self.base["view"]["studies"][NET]["exceptions"], 1)
        self.assertEqual(self.base["view"]["studies"][MAIL]["counts"]["unknown"], 2)
