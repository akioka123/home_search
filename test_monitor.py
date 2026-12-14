import unittest
from monitor import TOWNS, plan, compare, observation

def item(**kw):
    r = dict(source="fixture",url="https://example.invalid/listing/1",observed_on="2026-12-14",town="十三東",building="架空テストマンション",unit="301",status="advertised",price_man=3000,evidence="individual",freshness="confirmed")
    r.update(kw)
    return r

class TestMonitor(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(TOWNS),23)
        self.assertEqual(sum(TOWNS.values()),88)
        self.assertEqual(len(plan()),23)
    def test_price_drop(self):
        self.assertEqual(compare([item(price_man=3200,observed_on="2026-12-13")],[item()])[0]["kind"],"price_drop")
    def test_first_observed_not_new_listing(self):
        self.assertEqual(compare([],[item()])[0]["kind"],"first_observed")
    def test_absent_not_sold(self):
        self.assertEqual(compare([item()],[]),[])
    def test_reappearance(self):
        self.assertEqual(compare([item(status="ended",observed_on="2026-12-13")],[item()])[0]["kind"],"reappeared")
    def test_conflict(self):
        self.assertEqual(compare([],[item(),item(price_man=3100)])[0]["kind"],"conflict")
    def test_old_observation(self):
        self.assertEqual(compare([item()],[item(observed_on="2026-12-13")])[0]["kind"],"stale_observation")
    def test_no_unit(self):
        self.assertEqual(compare([],[item(unit=None)])[0]["kind"],"verification_pending")
    def test_list_not_individual(self):
        self.assertFalse(observation(item(evidence="list"))["verified"])
    def test_expired(self):
        self.assertFalse(observation(item(expires_on="2026-12-13"))["verified"])
    def test_no_update_event(self):
        self.assertEqual(compare([item(observed_on="2026-12-13")],[item()]),[])
    def test_outside(self):
        with self.assertRaises(ValueError):
            observation(item(town="淡路"))

if __name__=="__main__":
    unittest.main()
