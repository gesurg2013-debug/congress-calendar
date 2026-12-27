import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import update as u

ORG={"id":"test","name":"日本試験外科学会","url":"https://society.example/"}
ORG2={"id":"other","name":"日本別学会","url":"https://other.example/"}
YEAR=2027
def page(text,links=(),url="https://society.example/"):
    return (u.norm(text),list(links),url)
def congress(n,year=2027):
    return f"第{n}回日本試験外科学会学術集会\n会期：{year}年6月20日〜21日\n会場：試験国際会議場"

class TestV2(unittest.TestCase):
    def setUp(self):
        self.clock=patch.object(u,"NOW",dt.datetime(2026,12,27,tzinfo=dt.timezone(dt.timedelta(hours=9))))
        self.clock.start()
        self.addCleanup(self.clock.stop)
    def mock(self,pages):
        def fetch(url):
            result=pages.get(url,ValueError("robots.txt disallows or unavailable"))
            if isinstance(result,Exception):raise result
            return result
        return patch.object(u,"fetch",side_effect=fetch)

    def test_blocked_root_fallback_and_next_year(self):
        annual="https://new-organizer.example/event65/"
        abstract=annual+"abstract/"
        pages={
            u.DIRECTORY:page("一覧",[(annual,"No.65 日本試験外科学会 総会サイト"),("https://other.example/2027/","日本別学会 総会サイト")],u.DIRECTORY),
            annual:page(congress(65,2027),[(abstract,"演題募集")],annual),
            abstract:page("第65回日本試験外科学会学術集会\n演題募集期間：2026年11月1日〜2027年1月5日正午まで延長しました。",url=abstract),
        }
        d={"meetings":[]}
        with self.mock(pages):u.update_data(d,[ORG])
        self.assertEqual(len(d["meetings"]),1)
        m=d["meetings"][0]
        self.assertEqual((m["site"],m["deadline"],m["time"]),(annual,"2027-01-05","12:00"))
        # No new annual URL is registered: the source directory changes itself.
        nxt="https://different-organizer.example/brand-new/"
        pages[u.DIRECTORY]=page("一覧",[(nxt,"日本試験外科学会 総会サイト")],u.DIRECTORY)
        pages[nxt]=page(congress(66,2028),url=nxt)
        with self.mock(pages):u.update_data(d,[ORG])
        self.assertEqual({x["year"] for x in d["meetings"]},{2027,2028})
        self.assertEqual(next(x for x in d["meetings"] if x["year"]==2028)["site"],nxt)
        self.assertEqual(d["societies"],[ORG])

    def test_listing_discovery_without_venue(self):
        evt="https://event.example/2027/"
        pages={ORG["url"]:page("年間予定",[(evt,"第10回日本試験外科学会学術集会")]),evt:page("第10回日本試験外科学会学術集会\n会期：2027年2月1日〜2日",url=evt)}
        with self.mock(pages):d=u.update_data({"meetings":[]},[ORG])
        self.assertEqual(d["meetings"][0]["start"],"2027-02-01")
        self.assertIsNone(d["meetings"][0]["venue"])

    def test_no_cross_meeting_dates(self):
        t=u.norm("第10回日本試験外科学会学術集会\n第11回日本別学会学術集会\n会期：2027年2月1日〜2日")
        self.assertEqual(u.candidates_from(t,[],ORG,set()),[])

    def test_two_future_meetings_on_stable_listing(self):
        t=u.norm(congress(10,2027)+"\n"+congress(11,2028))
        self.assertEqual([x["year"] for x in u.candidates_from(t,[],ORG,set())],[2027,2028])

    def test_no_guess_on_unavailable(self):
        with self.mock({}):d=u.update_data({"meetings":[]},[ORG])
        self.assertEqual(d["meetings"],[])
        self.assertEqual(d["societies"],[ORG])
        self.assertIn("取得失敗",d["checks"][0]["status"])

    def test_preserve_existing_manual_and_idempotent(self):
        entry=dict(society="test",name=ORG["name"],number=1,year=2027,start="2027-06-01",end="2027-06-02",deadline="2027-01-01")
        existing=dict(entry,deadline="2027-01-10",id="test-1")
        d={"meetings":[existing]}
        with self.mock({}):u.update_data(d,[ORG],[entry])
        self.assertEqual(d["meetings"][0]["deadline"],"2027-01-10")
        self.assertEqual(len(d["meetings"]),1)

    def test_conflicting_dates_not_published(self):
        evt="https://event.example/2027/"
        pages={ORG["url"]:page(congress(10),[(evt,"第10回日本試験外科学会学術集会")]),
               evt:page(congress(10).replace("6月20日〜21日","6月23日〜24日"),url=evt)}
        with self.mock(pages):d=u.update_data({"meetings":[]},[ORG])
        self.assertEqual(d["meetings"],[])
        self.assertTrue(d["candidates"])

    def test_confirmed_seeds_for_registered_two(self):
        orgs=[{"id":"custom-ped","name":"日本小児外科学会","url":"https://www.jsps.or.jp/"},{"id":"jshbps","name":"日本肝胆膵外科学会","url":"https://www.jshbps.jp/"}]
        seeds=u.read_json(u.P/"scripts/confirmed_meetings.json",[])
        d={"meetings":[]}
        with self.mock({}):u.update_data(d,orgs,seeds);u.update_data(d,orgs,seeds)
        self.assertEqual(len(d["meetings"]),3)
        self.assertEqual(next(x for x in d["meetings"] if x["society"]=="custom-ped")["deadline"],"2026-12-01")

    def test_extension_for_known(self):
        site="https://event.example/2027/";abstract=site+"abstract/"
        m=dict(id="test-10",society="test",name=ORG["name"],number=10,year=2027,start="2027-06-20",end="2027-06-21",site=site,abstract=abstract,opens="2026-11-01",deadline="2027-01-01",closed=True)
        pages={site:page(congress(10),url=site),abstract:page("第10回日本試験外科学会学術集会\n演題募集期間：2026年11月1日〜2027年1月5日正午まで延長しました。",url=abstract)}
        with self.mock(pages):u.update_data({"meetings":[m]},[ORG])
        self.assertEqual(m["deadline"],"2027-01-05")
        self.assertFalse(m["closed"])

if __name__=="__main__":unittest.main()
