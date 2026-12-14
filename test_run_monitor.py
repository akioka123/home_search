import unittest
import json
import tempfile
from pathlib import Path
from test_monitor import item
from criteria import Criteria
from run_monitor import run

class TestPersistence(unittest.TestCase):
    def test_idempotence_and_drop(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            src,db,out=p/"in.json",p/"db.sqlite",p/"out.json"
            src.write_text(json.dumps([item(price_man=3200,observed_on="2026-12-13")]),encoding="utf-8")
            self.assertEqual(run(src,db,out,Criteria())["history_count"],1)
            self.assertEqual(run(src,db,out,Criteria())["new_observation_count"],0)
            src.write_text(json.dumps([item()]),encoding="utf-8")
            r=run(src,db,out,Criteria())
            self.assertEqual(r["history_count"],2)
            self.assertEqual(r["events"][0]["kind"],"price_drop")
            self.assertEqual(json.loads(out.read_text())["coverage"],"unknown")
    def test_empty_is_not_market_zero(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            src=p/"in.json"
            src.write_text("[]")
            r=run(src,p/"db",p/"report",Criteria())
            self.assertEqual(r["coverage"],"unknown")
            self.assertEqual(r["events"],[])
