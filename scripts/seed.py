import json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
societies=[
("jss","日本外科学会","https://www.jssoc.or.jp/modules/meeting/index.php?content_id=3"),
("jsgs","日本消化器外科学会","https://www.jsgs.or.jp/meeting/general/sokai-2/"),
("jscp","日本大腸肛門病学会","https://www.coloproctology.gr.jp/modules/seminar/index.php?content_id=2"),
("ringe","日本臨床外科学会","https://www.ringe.jp/meeting/"),
("jses","日本内視鏡外科学会","https://www.jses.or.jp/modules/soukai/index.php?content_id=1"),
("jhs","日本ヘルニア学会","https://www.jhs.gr.jp/sessions_info.html"),
("jrobo","日本ロボット外科学会","https://j-robo.or.jp/shukai/"),
("jsco","日本癌治療学会","https://www.jsco.or.jp/"),
("jsge","日本消化器病学会","https://www.jsge.or.jp/conference/honbu/soukai/"),
("jddw","JDDW（日本消化器関連学会週間）","https://www.jsgs.or.jp/meeting/annualmeeting/jddw/"),
("jsscr","日本ストーマ・排泄リハビリテーション学会","https://www.jsscr.jp/info/soukai.html"),
("jsaem","日本腹部救急医学会","https://www.jsaem63.org/"),
]
S=[dict(id=i,name=n,url=u) for i,n,u in societies]
D=[]
def add(s,n,year,start,end,city,venue,site=None,abstract=None,opens=None,deadline=None,time=None,planned=False,source=None,closed=False,note=None):
    org=next(x for x in S if x['id']==s)
    D.append(dict(id=f"{s}-{n}",society=s,number=n,year=year,name=org['name'],start=start,end=end,city=city,venue=venue,site=site,abstract=abstract,opens=opens,deadline=deadline,time=time,planned=planned,source=source or org['url'],closed=closed,note=note,verified="2026-12-26",provenance="公式サイト確認"))
add("jss",127,2027,"2027-04-08","2027-04-10","東京","東京国際フォーラム","https://www.jssoc.or.jp/jss127/","https://www.jssoc.or.jp/jss127/abstract_p.html",deadline="2026-09-25",time="13:00",closed=True,source="https://www.jssoc.or.jp/jss127/outline.html")
add("jsgs",82,2027,"2027-07-14","2027-07-16","長崎市","出島メッセ長崎・ヒルトン長崎","https://www.jsgs-meeting.jp/82/","https://www.jsgs-meeting.jp/82/abstract/","2026-10-30","2026-12-15","17:00",closed=True)
add("jscp",82,2027,"2027-11-26","2027-11-27","津市","三重県総合文化センター","https://www.c-linkage.co.jp/jscp82/","https://www.c-linkage.co.jp/jscp82/cfa.html","2027-03-03","2027-04-28",planned=True)
add("ringe",89,2027,"2027-11-11","2027-11-13","東京","京王プラザホテル")
add("jses",40,2027,"2027-12-09","2027-12-11","名古屋市","名古屋国際会議場・ANAクラウンプラザホテルグランコート名古屋","https://site2.convention.co.jp/jses2027/","https://site2.convention.co.jp/jses2027/endai/","2027-04-14","2027-06-02")
add("jhs",25,2027,"2027-06-25","2027-06-26","福岡市","福岡国際会議場","https://www.congre.co.jp/hernia2027/index.html")
add("jrobo",19,2027,"2027-02-19","2027-02-20","神戸市","神戸国際会議場・神戸国際展示場3号館","https://www.kwcs.jp/j-robo19/",deadline="2026-10-13",time="12:00",closed=True,note="公式大会トップページの募集延長告知")
add("jsco",65,2027,"2027-10-14","2027-10-16","福岡市","福岡コンベンションセンター",source="https://www.jsco.or.jp/news/detail.html?dispmid=767&itemid=842")
add("jsge",113,2027,"2027-05-06","2027-05-08","札幌市","京王プラザホテル札幌・グランドメルキュール札幌大通公園","https://site2.convention.co.jp/113jsge/","https://site2.convention.co.jp/113jsge/abstracts/","2026-07-22","2026-09-30",closed=True)
add("jddw",35,2027,"2027-10-28","2027-10-30","神戸市","神戸コンベンションセンター","https://www.jddw.jp/jddw2027/index.html","https://www.jddw.jp/jddw2027/endai/index.html","2027-02-01","2027-03-24","12:00")
add("jsscr",44,2027,"2027-02-05","2027-02-06","甲府市","YCC山梨県立県民文化ホール・山梨県立図書館","https://jsscr44.planningwill.com/",opens="2026-07-01",deadline="2026-10-29",closed=True,note="公式サイトの募集終了告知日（締切時刻未確認）")
add("jsaem",63,2027,"2027-03-04","2027-03-05","福岡市","福岡国際会議場・福岡サンパレス","https://www.jsaem63.org/")
add("jsgs",83,2028,"2028-07-05","2028-07-07","宜野湾市","沖縄コンベンションセンター・ラグナガーデンホテルほか")
add("jscp",83,2028,"2028-11-17","2028-11-18","金沢市","ホテル日航金沢・ANAクラウンプラザホテル金沢")
add("jscp",84,2029,"2029-10-26","2029-10-27","宇都宮市","栃木県総合文化センター・宇都宮東武ホテルグランデ")
add("jses",41,2028,"2028-11-23","2028-11-25","横浜市","パシフィコ横浜")
add("ringe",90,2028,"2028-11-10","2028-11-12","大阪市","大阪府立国際会議場")
add("jhs",26,2028,"2028-05-26","2028-05-27","長野市","ホテル国際21")
add("jsscr",45,2028,"2028-02-04","2028-02-05","宇都宮市","ライトキューブ宇都宮")
(P/"societies.json").write_text(json.dumps(S,ensure_ascii=False,indent=2))
data=dict(societies=S,meetings=D,updated="2026-12-26",lastRun=None,checks=[],candidates=[])
(P/"dist/data.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
(P/"dist/data.js").write_text("window.CONGRESS_DATA="+json.dumps(data,ensure_ascii=False)+";")
