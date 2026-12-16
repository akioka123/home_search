import json
import tempfile
import unittest
from pathlib import Path
from juso_coverage import plan, assess, save_checkpoint, load_checkpoint


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.spec = plan("2026-12-16")

    def complete_results(self):
        return {key: dict(state="complete", evidence="fixture", **(
            {"from": task["from"], "to": task["to"]} if task["stage"] == "P3" else
            {"towns_checked": task["towns"]} if task["stage"] == "P2" else {}))
            for key, task in self.spec["tasks"].items()}

    def test_ten_groups_and_three_sources(self):
        self.assertEqual(len(self.spec["tasks"]), 16)
        self.assertEqual(self.spec["tasks"]["P2:田川"]["towns"], ["田川", "田川北"])
        self.assertEqual(self.spec["tasks"]["P3:suumo"]["from"], "2026-12-03")

    def test_weekly_and_gap(self):
        s = plan("2026-12-16", "athome", weekly=True)
        self.assertEqual(len(s["tasks"]), 18)
        self.assertEqual(s["tasks"]["P3:athome"]["from"], "2026-11-17")
        s = plan("2026-12-16", last_normal="2026-11-01")
        self.assertEqual(s["tasks"]["P3:suumo"]["from"], "2026-11-01")

    def test_empty_and_independent_failure(self):
        a = assess(self.spec, {"P1:suumo": {"state": "blocked", "evidence": "fixture 403"}})
        self.assertFalse(a["public_checks_complete"])
        self.assertEqual(a["market_coverage"], "unknown")
        self.assertEqual(a["outstanding"]["blocked"], ["P1:suumo"])
        self.assertEqual(len(a["outstanding"]["not_run"]), 15)

    def test_all_checks_do_not_claim_market_coverage(self):
        a = assess(self.spec, self.complete_results())
        self.assertTrue(a["public_checks_complete"])
        self.assertEqual(a["market_coverage"], "unknown")

    def test_partial_history_and_town(self):
        r = self.complete_results()
        r["P3:suumo"]["from"] = "2026-12-10"
        r["P2:田川"]["towns_checked"] = ["田川"]
        self.assertCountEqual(assess(self.spec, r)["outstanding"]["partial"], ["P3:suumo", "P2:田川"])

    def test_validation(self):
        for results in ({"wrong": {}}, {"P1:suumo": {"state": "complete"}},
                        {"P3:suumo": {"state": "complete", "evidence": "fixture"}}):
            with self.assertRaises(ValueError):
                assess(self.spec, results)
        with self.assertRaises(ValueError):
            plan("2026-12-16", last_normal="2026-12-17")

    def test_save_resume_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "checkpoint.json"
            data = save_checkpoint(p, self.spec, {})
            self.assertEqual(load_checkpoint(p), data)
            data = save_checkpoint(p, self.spec, self.complete_results())
            self.assertTrue(load_checkpoint(p)["assessment"]["public_checks_complete"])
            data["assessment"]["market_coverage"] = "complete"
            p.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_checkpoint(p)
