import unittest
from criteria import Criteria, evaluate
def row(**kw):
    r=dict(price_man=3800,area_m2="68",ldk_jo="14",floor=2,built_year=2000,layout="3LDK",ownership="freehold",renovation="full")
    r.update(kw)
    return r
class TestCriteria(unittest.TestCase):
    def setUp(self): self.c=Criteria.from_env({})
    def test_boundaries(self): self.assertEqual(evaluate(row(),self.c)["decision"],"eligible")
    def test_price(self): self.assertEqual(evaluate(row(price_man=4001),self.c)["failed"],["price_man"])
    def test_floor(self): self.assertIn("floor",evaluate(row(floor=1),self.c)["failed"])
    def test_area(self): self.assertIn("area_m2",evaluate(row(area_m2="67.99"),self.c)["failed"])
    def test_ldk(self): self.assertIn("ldk_jo",evaluate(row(ldk_jo="13.9"),self.c)["failed"])
    def test_unknown(self): self.assertEqual(evaluate(row(ldk_jo=None),self.c)["decision"],"pending")
    def test_layout(self): self.assertIn("layout",evaluate(row(layout="2LDK"),self.c)["failed"])
    def test_service_room(self): self.assertIn("service_room_usable",evaluate(row(layout="2SLDK"),self.c)["pending"])
    def test_older(self): self.assertEqual(evaluate(row(built_year=1994),self.c)["age_band"],"older_review")
    def test_newer(self): self.assertEqual(evaluate(row(built_year=2022),self.c)["age_band"],"newer")
    def test_override(self):
        c=Criteria.from_env({"HOUSING_MAX_PRICE_MAN":"4500","HOUSING_MIN_BUILT_YEAR":"1995","HOUSING_MAX_BUILT_YEAR":"2015","HOUSING_LAYOUTS":"3LDK,4LDK"})
        self.assertEqual(evaluate(row(price_man=4400),c)["decision"],"eligible")
        self.assertIn("built_year",evaluate(row(built_year=2022),c)["failed"])
    def test_invalid(self):
        for x in ("NaN","-1","0","1.5"):
            with self.assertRaises(ValueError): Criteria.from_env({"HOUSING_MAX_PRICE_MAN":x})
    def test_renovation(self):
        self.assertEqual(evaluate(row(renovation="none"),self.c)["price_band"],"above_target")
        self.assertEqual(evaluate(row(renovation="partial"),self.c)["price_band"],"partial_renovation")
