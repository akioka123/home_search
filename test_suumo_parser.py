import unittest
from suumo_parser import parse_list, parse_detail, detail_url
from criteria import Criteria,evaluate
URL="https://suumo.jp/ms/chuko/osaka/sc_osakashiyodogawa/nc_12345678/"
def card(url=URL,name="架空マンション",price="3,500万円",area="70.25m<sup>2</sup>"):
    return f"""<div><a href="{url}">詳細</a><dl><dt>物件名</dt><dd>{name}</dd><dt>所在地</dt><dd>大阪市淀川区十三東1丁目</dd><dt>販売価格</dt><dd>{price}</dd><dt>専有面積</dt><dd>{area}（壁芯）</dd><dt>間取り</dt><dd>3LDK</dd><dt>所在階</dt><dd>4階</dd><dt>築年月</dt><dd>2000年1月</dd><dt>敷地の権利形態</dt><dd>所有権</dd><dt>LDK</dt><dd>14帖</dd></dl></div>"""
class TestSuumo(unittest.TestCase):
    def test_card(self):
        row=parse_list(card())[0]
        self.assertEqual(row["area_m2"],"70.25")
        self.assertEqual(row["price_man"],3500)
        self.assertEqual(evaluate(row,Criteria())["decision"],"eligible")
        self.assertEqual(row["status"],"unverified")
    def test_isolation(self):
        rows=parse_list(card()+card(URL.replace("12345678","87654321"),"別架空マンション","4,100万円"))
        self.assertEqual({r["price_man"] for r in rows},{3500,4100})
    def test_detail(self):
        row=parse_detail('<link rel="canonical" href="'+URL+'">'+card(),URL,"2026-12-14")
        self.assertEqual(row["evidence"],"individual")
        self.assertEqual(row["freshness"],"unknown")
    def test_scope(self):
        self.assertIsNone(detail_url("https://example.org/nc_12345678/"))
    def test_missing(self):
        self.assertEqual(parse_list("<div>3,000万円</div>"),[])
