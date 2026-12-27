import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from update import parse_period,norm,candidates_from
class TestExtractor(unittest.TestCase):
    def test_period(self):
        self.assertEqual(parse_period(norm("演題募集期間：2027年2月1日（月）正午～3月24日（水）正午"),"abstract"),("2027-02-01","2027-03-24","12:00",False))
    def test_previous_year(self):
        self.assertEqual(parse_period(norm("演題登録期間\n2026年10月30日（金）～2026年12月15日（火）17時締切"),"abstract"),("2026-10-30","2026-12-15","17:00",False))
    def test_extension_safe(self):
        self.assertIsNone(parse_period(norm("演題募集期間：2027年2月1日～3月24日\n4月2日まで延長"),"abstract"))
    def test_meeting(self):
        self.assertEqual(parse_period(norm("会期\n2027年11月26日（金）～27日（土）"),"meeting")[:2],("2027-11-26","2027-11-27"))
    def test_ethics(self):
        self.assertIsNone(parse_period(norm("倫理審査承認期限2026年10月30日"),"abstract"))
if __name__=="__main__":unittest.main()
