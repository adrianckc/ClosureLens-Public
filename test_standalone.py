"""Copy this file outside the checkout to test just the installed review wheel."""

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from closurelens_review import analyze


def synthetic_case():
    start = "2026-01-01T09:00:00Z"
    end = "2026-01-01T09:10:00Z"
    reviewed = "2026-01-01T09:12:00Z"
    later = "2026-01-01T09:15:00Z"
    window = dict(start=start, end=end)
    base = dict(**window, received=reviewed, status="complete", events=[])
    event = dict(id="sign-in", time="2026-01-01T09:01:00Z", action="success")
    return dict(
        **window,
        case_id="SYNTH",
        subject="lab.invalid",
        policy="suspicious-login",
        reviewed=reviewed,
        as_of=later,
        evidence=[
            dict(base, id="a", source="authentication"),
            dict(base, id="b", source="mfa"),
            dict(
                base,
                id="q",
                source="authentication",
                status="partial",
                received=later,
                events=[event],
                profile="qradar",
            ),
            dict(
                base,
                id="e",
                source="authentication",
                status="partial",
                received=later,
                events=[event],
                profile="elastic",
            ),
        ],
        claims=[
            dict(id="login", source="authentication", action="success", refs=["a"], count=0),
            dict(id="prompt", source="mfa", action="denied", refs=["b"], count=0),
        ],
    )


class StandaloneReview(TestCase):
    def test_subject_and_extra_checks_need_visible_unpadded_identifiers(self):
        case = synthetic_case()
        case["subject"] = "測試 帳戶"
        invalid_labels = (
            " ", "\u200b", "scope\u200b", " scope", "scope\n",
            "\u2800", "\u3164", "\ufe0f", "\u115f\u1160", "\uffa0", "\u0301",
        )
        for invalid in invalid_labels:
            for field, value in (
                ("subject", invalid),
                ("additional_checks", {invalid: "viewed"}),
                ("additional_checks", {"audit log": invalid}),
            ):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    analyze({**case, field: value})
        case["additional_checks"] = {"audit log": "viewed"}
        self.assertEqual(analyze(case)["missing_checks"], [["audit log", "viewed"]])

    def test_visible_identifiers_retain_their_original_unicode(self):
        case = synthetic_case()
        for key in ("調查\U000e0100", "Cafe\u0301", "🔎", "A-01"):
            with self.subTest(key=key):
                case["case_id"] = key
                case["additional_checks"] = {key: key}
                result = analyze(case)
                self.assertEqual(result["case_id"], key)
                self.assertEqual(result["missing_checks"], [[key, key]])

    def test_late_receipts_count_once_and_never_auto_approve(self):
        case = synthetic_case()
        original = deepcopy(case)
        report = analyze(case)
        self.assertEqual(report["metrics"], dict(Claims=2, Supported=1, Changed=1, Blockers=2))
        self.assertEqual(report["previous"]["blockers"], [])
        self.assertEqual(report["review"]["state"], "pending")
        self.assertEqual(report["trace"]["duplicate_rows"], 1)
        self.assertEqual(report["claims"][0]["events"], ["sign-in"])
        self.assertEqual(original, case)

    def test_conflict_missing_and_non_chronological_evidence(self):
        case = synthetic_case()
        case["evidence"][-1]["events"] = [dict(case["evidence"][-1]["events"][0], action="failure")]
        with self.assertRaises(ValueError):
            analyze(case)
        case["evidence"] = []
        self.assertFalse(analyze(case)["gates"]["COVERAGE"])
        self.assertEqual(analyze(case)["metrics"]["Supported"], 0)
        with self.assertRaises(ValueError):
            analyze(dict(case, reviewed=case["start"]))

    def test_cli_strict_local_json(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "synthetic.json"
            command = [sys.executable, "-m", "closurelens_review", str(source)]
            source.write_text(json.dumps(synthetic_case()), encoding="utf-8")
            result = subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(json.loads(result.stdout), analyze(synthetic_case()))
            for raw in (
                '{"id":1, "id":2}',
                "[{}]",
                '{"secret":"SYNTHETIC-DO-NOT-ECHO"}',
                '{"count":NaN}',
                " " * 4_000_001,
            ):
                source.write_text(raw, encoding="utf-8")
                result = subprocess.run(command, capture_output=True, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(b"SYNTHETIC-DO-NOT-ECHO", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertFalse(result.stdout)


if __name__ == "__main__":
    import unittest

    unittest.main()
