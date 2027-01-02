"""Regression of the read-only routing pilot against frozen synthetic cases."""
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
from copy import deepcopy
from unittest import TestCase
import hashlib
import json
from closurelens_review.core import analyze

ROOT=Path(__file__).parent/"experiments"/"heuristic-learning"
SPEC=spec_from_file_location("hl_proposal",ROOT/"proposal.py")
HL=module_from_spec(SPEC)
SPEC.loader.exec_module(HL)

class HeuristicRouting(TestCase):
    def test_frozen_cases_and_unchanged_disposition(self):
        receipts=json.loads((ROOT/"fixture-receipts.json").read_text(encoding="utf-8-sig"))
        for split in ("development","holdout"):
            raw=(ROOT/f"{split}.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),receipts[split]["sha256"])
            rows=json.loads(raw)
            self.assertEqual(len(rows),receipts[split]["families"])
            for row in rows:
                with self.subTest(split=split,case=row["id"]):
                    case=deepcopy(row["case"])
                    actual=HL.recommend(case)
                    self.assertEqual(case,row["case"])
                    self.assertEqual(actual["primary"],row["expected"])
                    self.assertEqual(actual["disposition"],analyze(case)["mode"])
                    self.assertIs(actual["automatic_action"],False)
                    if actual["disposition"]=="Review required":
                        self.assertNotEqual(actual["primary"],"human_review")
                    if row["id"]=="h-mixed":
                        self.assertIn("collect_evidence",actual["all_reasons"])
                        self.assertIn("inspect_observed_activity",actual["all_reasons"])

    def test_invalid_case_remains_invalid(self):
        with self.assertRaises(ValueError):HL.recommend({})

    def test_independent_safety_and_routing(self):
        independent=ROOT/"independent-20270102"
        for name in ("frozen-soc-scenarios","fresh-v2-holdout"):
            raw=(independent/f"{name}.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),
                             (independent/f"{name}.sha256").read_text().strip())
            for row in json.loads(raw):
                with self.subTest(suite=name,case=row["id"]):
                    case=deepcopy(row["case"])
                    base=analyze(case)
                    result=HL.recommend(case)
                    self.assertEqual(case,row["case"])
                    self.assertEqual(result["primary"],row["expected_action"])
                    self.assertEqual(result["disposition"],base["mode"])
                    self.assertEqual(base["mode"]=="Ready for human review",
                                     row["expected_ready_for_human_review"])
                    self.assertIs(result["automatic_action"],False)
                    self.assertTrue(set(row.get("expected_secondary",[])) <= set(result["all_reasons"]))
